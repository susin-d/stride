package api

import (
	"context"
	"strings"
	"time"

	"stride-whatsapp-worker/internal/contacts"
	"stride-whatsapp-worker/internal/events"
	"stride-whatsapp-worker/internal/models"

	"go.mau.fi/whatsmeow/types"
)

const (
	// Looking up every contact at once would look like abuse to WhatsApp.
	maxEnrichedPerRun = 100
	// A chat without a picture is asked about again after this time.
	enrichInterval = 12 * time.Hour
	enrichBatch    = 25
	lookupTimeout  = 2 * time.Second
)

// takeChatsToEnrich returns the first chats that lack a picture or members and were not looked up
// recently. It returns nothing while another run is busy.
func takeChatsToEnrich(s *models.SessionState, list []models.SessionChat, now time.Time) []models.SessionChat {
	s.Lock()
	defer s.Unlock()
	if s.Enriching {
		return nil
	}
	if s.EnrichedAt == nil {
		s.EnrichedAt = make(map[string]time.Time)
	}
	var chosen []models.SessionChat
	for _, chat := range list {
		complete := chat.AvatarURL != "" && (!chat.IsGroup || len(chat.Participants) > 0)
		if complete || now.Sub(s.EnrichedAt[chat.ID]) < enrichInterval {
			continue
		}
		s.EnrichedAt[chat.ID] = now
		chosen = append(chosen, chat)
		if len(chosen) == maxEnrichedPerRun {
			break
		}
	}
	s.Enriching = len(chosen) > 0
	return chosen
}

// enrichChats looks up group members and pictures, and reports the chats where it found any.
func enrichChats(s *models.SessionState, userID string, list []models.SessionChat) {
	if s.Client == nil || !s.Client.IsConnected() {
		return
	}
	chosen := takeChatsToEnrich(s, list, time.Now())
	if len(chosen) == 0 {
		return
	}
	defer func() {
		s.Lock()
		s.Enriching = false
		s.Unlock()
	}()

	var found []models.SessionChat
	for _, chat := range chosen {
		if details, ok := lookUpChat(s, chat); ok {
			found = append(found, details)
		}
		if len(found) == enrichBatch {
			events.SendChatDetails(userID, found)
			found = nil
		}
	}
	if len(found) > 0 {
		events.SendChatDetails(userID, found)
	}
}

// lookUpChat returns the chat with what WhatsApp knows about it, and whether that is anything new.
func lookUpChat(s *models.SessionState, chat models.SessionChat) (models.SessionChat, bool) {
	jid, err := types.ParseJID(chat.ID)
	if err != nil {
		return chat, false
	}
	var group *types.GroupInfo
	if chat.IsGroup || jid.Server == types.GroupServer {
		ctx, cancel := context.WithTimeout(context.Background(), lookupTimeout)
		group, _ = s.Client.GetGroupInfo(ctx, jid)
		cancel()
	}
	avatarURL := contacts.ResolveAvatarURL(s, jid)
	if group == nil && avatarURL == "" {
		return chat, false
	}

	s.Lock()
	defer s.Unlock()
	stored, ok := s.Chats[chat.ID]
	if !ok {
		return chat, false
	}
	if avatarURL != "" {
		stored.AvatarURL = avatarURL
	}
	if group != nil {
		if group.GroupName.Name != "" {
			stored.Name = group.GroupName.Name
		}
		names := make([]string, 0, len(group.Participants))
		for _, participant := range group.Participants {
			names = append(names, participantName(s, chat.ID, participant.JID))
		}
		stored.Participants = names
	}
	return *stored, true
}

// participantName falls back to the name the member used in the chat. The caller holds the lock.
func participantName(s *models.SessionState, chatID string, jid types.JID) string {
	name := contacts.ResolveContactName(s, jid, "")
	if name != "Contact" && name != "+"+jid.User {
		return name
	}
	for _, m := range s.Messages[chatID] {
		if strings.HasPrefix(m.SenderID, jid.User+"@") && m.SenderName != "" && m.SenderName != "Contact" && !strings.HasPrefix(m.SenderName, "+") {
			return m.SenderName
		}
	}
	return name
}
