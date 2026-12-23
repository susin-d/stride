package contacts

import (
	"context"
	"errors"
	"strings"
	"time"

	"stride-whatsapp-worker/internal/models"

	"go.mau.fi/whatsmeow"
	"go.mau.fi/whatsmeow/types"
)

// ResolveContactName resolves a human-readable display name for a contact JID.
func ResolveContactName(s *models.SessionState, jid types.JID, pushName string) string {
	if pushName != "" {
		return pushName
	}
	if s != nil && s.Client != nil && s.Client.Store != nil && s.Client.Store.Contacts != nil {
		if contact, err := s.Client.Store.Contacts.GetContact(context.Background(), jid); err == nil && contact.Found {
			if contact.FullName != "" {
				return contact.FullName
			}
			if contact.PushName != "" {
				return contact.PushName
			}
			if contact.BusinessName != "" {
				return contact.BusinessName
			}
		}
	}
	if jid.User != "" {
		return "+" + jid.User
	}
	return "Contact"
}

// ResolveChatName resolves the accurate display name for a chat (1-on-1 contact, self-chat, or group).
func ResolveChatName(s *models.SessionState, chatJID types.JID, isGroup bool, rawName string) string {
	if isGroup {
		if rawName != "" && rawName != "Contact" && rawName != chatJID.String() {
			return rawName
		}
		return "Group conversation"
	}

	// Check if this is a self-chat (chat with user's own phone number)
	if s != nil && s.Device != nil && s.Device.ID != nil && s.Device.ID.User != "" {
		if chatJID.User == s.Device.ID.User {
			if s.PushName != "" {
				return s.PushName + " (You)"
			}
			return "You"
		}
	}

	// Look up contact in WhatsMeow contact store (populated from phone address book)
	if s != nil && s.Client != nil && s.Client.Store != nil && s.Client.Store.Contacts != nil {
		if contact, err := s.Client.Store.Contacts.GetContact(context.Background(), chatJID); err == nil && contact.Found {
			if contact.FullName != "" {
				return contact.FullName
			}
			if contact.PushName != "" {
				return contact.PushName
			}
			if contact.BusinessName != "" {
				return contact.BusinessName
			}
		}
	}

	if rawName != "" && rawName != "Contact" && rawName != chatJID.String() && !strings.HasSuffix(rawName, "@s.whatsapp.net") {
		return rawName
	}

	if chatJID.User != "" {
		return "+" + chatJID.User
	}
	return "Contact"
}

const (
	avatarTimeout = 2 * time.Second
	// A failed lookup is not repeated for every message of a busy chat.
	avatarRetryInterval = time.Minute
)

// hasNoPicture tells a final answer apart from a failed request.
func hasNoPicture(err error) bool {
	return errors.Is(err, whatsmeow.ErrProfilePictureNotSet) || errors.Is(err, whatsmeow.ErrProfilePictureUnauthorized)
}

// knownAvatar returns the cached picture, and whether asking WhatsApp can be skipped.
func knownAvatar(s *models.SessionState, key string, now time.Time) (string, bool) {
	s.RLock()
	defer s.RUnlock()
	if url, ok := s.AvatarCache[key]; ok {
		return url, true
	}
	failedAt, failed := s.AvatarFailedAt[key]
	return "", failed && now.Sub(failedAt) < avatarRetryInterval
}

// ResolveAvatarURL fetches and caches a preview avatar URL for a given contact JID.
func ResolveAvatarURL(s *models.SessionState, jid types.JID) string {
	if s == nil || s.Client == nil || !s.Client.IsConnected() {
		return ""
	}
	key := jid.String()
	if url, known := knownAvatar(s, key, time.Now()); known {
		return url
	}
	s.AvatarLookup.Lock()
	defer s.AvatarLookup.Unlock()
	// Another message may have found it in the meantime.
	if url, known := knownAvatar(s, key, time.Now()); known {
		return url
	}

	ctx, cancel := context.WithTimeout(context.Background(), avatarTimeout)
	defer cancel()
	picInfo, err := s.Client.GetProfilePictureInfo(ctx, jid, &whatsmeow.GetProfilePictureParams{
		Preview: true,
	})
	url := ""
	if err == nil && picInfo != nil {
		url = picInfo.URL
	} else if !hasNoPicture(err) {
		s.Lock()
		if s.AvatarFailedAt == nil {
			s.AvatarFailedAt = make(map[string]time.Time)
		}
		s.AvatarFailedAt[key] = time.Now()
		s.Unlock()
		return ""
	}
	// Remember that there is no picture too, or every message would ask for it again.
	s.Lock()
	if s.AvatarCache == nil {
		s.AvatarCache = make(map[string]string)
	}
	s.AvatarCache[key] = url
	delete(s.AvatarFailedAt, key)
	s.Unlock()
	return url
}
