package events

import (
	"log"
	"slices"
	"strings"
	"sync"
	"time"

	"stride-whatsapp-worker/internal/contacts"
	"stride-whatsapp-worker/internal/models"
	"stride-whatsapp-worker/internal/parser"
	"stride-whatsapp-worker/internal/webhook"

	"go.mau.fi/whatsmeow"
	"go.mau.fi/whatsmeow/proto/waE2E"
	"go.mau.fi/whatsmeow/types"
	waEvents "go.mau.fi/whatsmeow/types/events"
)

const (
	historyBatch       = 20
	historyFileTimeout = 10 * time.Second
)

// historyDownloads is shared by all users and chunks: many arrive at once after an account is linked.
var historyDownloads = make(chan struct{}, 4)

type historyKey struct{ chatID, messageID string }

type historyReaction struct {
	target   historyKey
	reaction *models.SessionReaction
}

func handleHistorySync(s *models.SessionState, userID string, v *waEvents.HistorySync) {
	log.Printf("[User %s] Received HistorySync chunk (%s): %d conversations", userID, v.Data.GetSyncType().String(), len(v.Data.GetConversations()))

	var syncedChats []models.SessionChat
	var syncedMessages []*models.SessionMessage
	files := make(map[*models.SessionMessage]*waE2E.Message)
	var reactions []historyReaction

	s.Lock()
	for _, conv := range v.Data.GetConversations() {
		chatJIDStr := conv.GetID()
		parsedJID, _ := types.ParseJID(chatJIDStr)
		isGroup := strings.HasSuffix(chatJIDStr, "@g.us")
		unread := int(conv.GetUnreadCount())
		rawName := conv.GetName()

		chatName := contacts.ResolveChatName(s, parsedJID, isGroup, rawName)

		lastText := ""
		var lastTime time.Time

		for _, hMsg := range conv.GetMessages() {
			webMsg := hMsg.GetMessage()
			if webMsg == nil {
				continue
			}
			rawM := webMsg.GetMessage()
			if rawM == nil {
				continue
			}

			msgID := ""
			fromMe := false
			senderJID := chatJIDStr
			if key := webMsg.GetKey(); key != nil {
				msgID = key.GetID()
				fromMe = key.GetFromMe()
				if key.GetParticipant() != "" {
					senderJID = key.GetParticipant()
				}
			}

			if rxTarget, rxEmoji := parser.ExtractReactionInfo(rawM); rxTarget != "" {
				if rxEmoji == "" {
					continue
				}
				rxSenderName := ""
				if pJID, err := types.ParseJID(senderJID); err == nil {
					rxSenderName = contacts.ResolveContactName(s, pJID, "")
				}
				reactions = append(reactions, historyReaction{
					target:   historyKey{chatJIDStr, rxTarget},
					reaction: &models.SessionReaction{Emoji: rxEmoji, Sender: senderJID, SenderName: rxSenderName, Count: 1},
				})
				continue
			}

			text, isFwd, media, replyToID := parser.ExtractMessageInfo(rawM)
			if text == "" && media == nil {
				continue
			}

			ts := time.Unix(int64(webMsg.GetMessageTimestamp()), 0)
			if text != "" {
				lastText = text
				lastTime = ts
			}

			senderName := ""
			if fromMe {
				senderName = "You"
			} else if isGroup {
				senderName = webMsg.GetPushName()
				if senderName == "" {
					if pJID, err := types.ParseJID(senderJID); err == nil {
						senderName = contacts.ResolveContactName(s, pJID, "")
					} else {
						senderName = senderJID
					}
				}
			} else {
				if push := webMsg.GetPushName(); push != "" {
					senderName = push
					if chatName == "Contact" || strings.HasPrefix(chatName, "+") {
						chatName = push
					}
				} else {
					senderName = chatName
				}
			}

			m := &models.SessionMessage{
				ID:               msgID,
				ChatID:           chatJIDStr,
				SenderID:         senderJID,
				SenderName:       senderName,
				IsFromMe:         fromMe,
				IsForwarded:      isFwd,
				Content:          text,
				Media:            media,
				ReplyToMessageID: replyToID,
				Timestamp:        ts,
				Status:           "delivered",
			}
			if media != nil {
				files[m] = rawM
			}
			syncedMessages = append(syncedMessages, m)
		}

		chat := &models.SessionChat{
			ID:          chatJIDStr,
			Name:        chatName,
			PhoneNumber: parsedJID.User,
			IsGroup:     isGroup,
			UnreadCount: unread,
			LastMessage: lastText,
			UpdatedAt:   lastTime,
		}
		s.Chats[chatJIDStr] = chat
		syncedChats = append(syncedChats, *chat)
	}
	addReactions(syncedMessages, reactions)
	for _, m := range syncedMessages {
		s.Remember(m)
	}
	s.Unlock()

	webhook.Send(userID, map[string]interface{}{"type": "history_sync", "chats": syncedChats})
	// Downloading can take minutes, and other events must not wait for it.
	go sendHistory(userID, syncedMessages, func(m *models.SessionMessage) {
		if raw := files[m]; raw != nil {
			downloadHistoryFile(s.Client, m, raw)
		}
	})
}

// addReactions attaches reactions to their messages, whichever of the two came first in the history.
func addReactions(messages []*models.SessionMessage, reactions []historyReaction) {
	if len(reactions) == 0 {
		return
	}
	byKey := make(map[historyKey]*models.SessionMessage, len(messages))
	for _, m := range messages {
		byKey[historyKey{m.ChatID, m.ID}] = m
	}
	for _, r := range reactions {
		if m := byKey[r.target]; m != nil {
			m.Reactions = append(m.Reactions, r.reaction)
		}
	}
}

func downloadHistoryFile(client *whatsmeow.Client, m *models.SessionMessage, raw *waE2E.Message) {
	dataURI, _, err := downloadMediaDataURI(client, raw, historyFileTimeout)
	if err != nil {
		log.Printf("Could not download the file of history message %s: %v", m.ID, err)
	}
	if dataURI != "" {
		m.Media.URL = dataURI
	}
}

// sendHistory reports messages in batches, so no request becomes too large or slow. load fetches a
// message's file; only the files of one batch are in memory at a time.
func sendHistory(userID string, messages []*models.SessionMessage, load func(*models.SessionMessage)) {
	for batch := range slices.Chunk(messages, historyBatch) {
		var downloads sync.WaitGroup
		for _, m := range batch {
			if m.Media == nil {
				continue
			}
			downloads.Add(1)
			historyDownloads <- struct{}{}
			go func() {
				defer func() { <-historyDownloads; downloads.Done() }()
				load(m)
			}()
		}
		downloads.Wait()
		// These chats were reported before, together with their unread counts.
		webhook.SendAndWait(userID, map[string]interface{}{"type": "history_sync", "detailsOnly": true, "messages": batch})
		for _, m := range batch {
			m.Media = nil
		}
	}
}
