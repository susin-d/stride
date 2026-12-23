package models

// maxRecentMessages is how many messages per chat are kept to fill gaps in the backend's history.
const maxRecentMessages = 100

// Remember keeps a copy of a message without its attached file, which the backend stores.
// It returns that copy. The caller holds the lock.
func (s *SessionState) Remember(message *SessionMessage) *SessionMessage {
	kept := *message
	if message.Media != nil {
		media := *message.Media
		media.URL = ""
		kept.Media = &media
	}
	recent := append(s.Messages[message.ChatID], &kept)
	if extra := len(recent) - maxRecentMessages; extra > 0 {
		recent = append([]*SessionMessage(nil), recent[extra:]...)
	}
	s.Messages[message.ChatID] = recent
	return &kept
}

// Linked tells whether a WhatsApp account belongs to this session. An open connection is not
// enough: it is also open while the QR code is shown.
func (s *SessionState) Linked() bool {
	return s.Connected || s.Client.IsLoggedIn()
}

// Forget drops everything that belongs to the linked account. The caller holds the lock.
func (s *SessionState) Forget() {
	s.Connected = false
	s.QRCode = ""
	s.PairingCode = ""
	s.PhoneNumber = ""
	s.PushName = ""
	s.Chats = make(map[string]*SessionChat)
	s.Messages = make(map[string][]*SessionMessage)
	s.AvatarCache = nil
	s.AvatarFailedAt = nil
	s.EnrichedAt = nil
}
