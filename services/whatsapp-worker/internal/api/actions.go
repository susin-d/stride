package api

import (
	"context"
	"fmt"
	"net/http"
	"strings"
	"time"

	"github.com/gin-gonic/gin"
	"go.mau.fi/whatsmeow"
	"go.mau.fi/whatsmeow/proto/waE2E"
	"go.mau.fi/whatsmeow/types"
	"google.golang.org/protobuf/proto"
)

const actionTimeout = 15 * time.Second

func (h *Handler) requireConnectedSession(c *gin.Context, userID string) (*whatsmeow.Client, bool) {
	sess, err := h.sessions.Existing(userID)
	if err != nil || sess == nil || sess.Client == nil || !(sess.Linked() || (sess.Device != nil && sess.Device.ID != nil)) {
		c.JSON(http.StatusServiceUnavailable, gin.H{"error": "WhatsApp session is not connected"})
		return nil, false
	}
	return sess.Client, true
}

func parseTargetJID(raw string) (types.JID, error) {
	raw = strings.TrimSpace(raw)
	if raw == "" {
		return types.EmptyJID, fmt.Errorf("chatId is required")
	}
	if !strings.Contains(raw, "@") {
		digits := digitsOnly(raw)
		if digits == "" {
			return types.EmptyJID, fmt.Errorf("invalid chatId")
		}
		raw = digits + "@s.whatsapp.net"
	}
	return types.ParseJID(raw)
}

// CheckNumber checks whether a phone number is registered on WhatsApp.
func (h *Handler) CheckNumber(c *gin.Context) {
	var req struct {
		UserID      string `json:"userId" binding:"required"`
		PhoneNumber string `json:"phoneNumber" binding:"required"`
	}
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	client, ok := h.requireConnectedSession(c, req.UserID)
	if !ok {
		return
	}
	phone := digitsOnly(req.PhoneNumber)
	if phone == "" {
		c.JSON(http.StatusBadRequest, gin.H{"error": "phoneNumber must contain digits"})
		return
	}
	ctx, cancel := context.WithTimeout(c.Request.Context(), actionTimeout)
	defer cancel()
	results, err := client.IsOnWhatsApp(ctx, []string{"+" + phone})
	if err != nil {
		c.JSON(http.StatusBadGateway, gin.H{"error": err.Error()})
		return
	}
	if len(results) == 0 || !results[0].IsIn {
		c.JSON(http.StatusOK, gin.H{"exists": false, "phoneNumber": phone})
		return
	}
	c.JSON(http.StatusOK, gin.H{
		"exists":      true,
		"jid":         results[0].JID.String(),
		"phoneNumber": phone,
	})
}

// Edit edits a previously sent text message.
func (h *Handler) Edit(c *gin.Context) {
	var req struct {
		UserID    string `json:"userId" binding:"required"`
		ChatID    string `json:"chatId" binding:"required"`
		MessageID string `json:"messageId" binding:"required"`
		Content   string `json:"content" binding:"required"`
	}
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	client, ok := h.requireConnectedSession(c, req.UserID)
	if !ok {
		return
	}
	jid, err := parseTargetJID(req.ChatID)
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	ctx, cancel := context.WithTimeout(c.Request.Context(), actionTimeout)
	defer cancel()
	edited := client.BuildEdit(jid, types.MessageID(req.MessageID), &waE2E.Message{
		Conversation: proto.String(req.Content),
	})
	if _, err := client.SendMessage(ctx, jid, edited); err != nil {
		c.JSON(http.StatusBadGateway, gin.H{"error": err.Error()})
		return
	}
	c.JSON(http.StatusOK, gin.H{"success": true})
}

// Forward forwards text content to a target chat marked with IsForwarded.
func (h *Handler) Forward(c *gin.Context) {
	var req struct {
		UserID       string `json:"userId" binding:"required"`
		TargetChatID string `json:"targetChatId" binding:"required"`
		MessageID    string `json:"messageId"`
		Content      string `json:"content" binding:"required"`
	}
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	client, ok := h.requireConnectedSession(c, req.UserID)
	if !ok {
		return
	}
	jid, err := parseTargetJID(req.TargetChatID)
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	msg := &waE2E.Message{
		ExtendedTextMessage: &waE2E.ExtendedTextMessage{
			Text: proto.String(req.Content),
			ContextInfo: &waE2E.ContextInfo{
				IsForwarded:     proto.Bool(true),
				ForwardingScore: proto.Uint32(1),
			},
		},
	}
	ctx, cancel := context.WithTimeout(c.Request.Context(), actionTimeout)
	defer cancel()
	var extra whatsmeow.SendRequestExtra
	if req.MessageID != "" {
		extra.ID = types.MessageID(req.MessageID)
	}
	if _, err := client.SendMessage(ctx, jid, msg, extra); err != nil {
		c.JSON(http.StatusBadGateway, gin.H{"error": err.Error()})
		return
	}
	c.JSON(http.StatusOK, gin.H{"success": true})
}

// SendPoll creates and sends a WhatsApp poll message.
func (h *Handler) SendPoll(c *gin.Context) {
	var req struct {
		UserID          string   `json:"userId" binding:"required"`
		ChatID          string   `json:"chatId" binding:"required"`
		MessageID       string   `json:"messageId"`
		Question        string   `json:"question" binding:"required"`
		Options         []string `json:"options" binding:"required,min=2,max=12"`
		SelectableCount int      `json:"selectableCount"`
	}
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	client, ok := h.requireConnectedSession(c, req.UserID)
	if !ok {
		return
	}
	jid, err := parseTargetJID(req.ChatID)
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	selectable := req.SelectableCount
	if selectable < 1 {
		selectable = 1
	}
	if selectable > len(req.Options) {
		selectable = len(req.Options)
	}
	msg := client.BuildPollCreation(req.Question, req.Options, selectable)
	ctx, cancel := context.WithTimeout(c.Request.Context(), actionTimeout)
	defer cancel()
	var extra whatsmeow.SendRequestExtra
	if req.MessageID != "" {
		extra.ID = types.MessageID(req.MessageID)
	}
	if _, err := client.SendMessage(ctx, jid, msg, extra); err != nil {
		c.JSON(http.StatusBadGateway, gin.H{"error": err.Error()})
		return
	}
	c.JSON(http.StatusOK, gin.H{"success": true})
}

// SendLocation sends a WhatsApp location message.
func (h *Handler) SendLocation(c *gin.Context) {
	var req struct {
		UserID    string  `json:"userId" binding:"required"`
		ChatID    string  `json:"chatId" binding:"required"`
		MessageID string  `json:"messageId"`
		Latitude  float64 `json:"latitude" binding:"required"`
		Longitude float64 `json:"longitude" binding:"required"`
		Name      string  `json:"name"`
		Address   string  `json:"address"`
	}
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	client, ok := h.requireConnectedSession(c, req.UserID)
	if !ok {
		return
	}
	jid, err := parseTargetJID(req.ChatID)
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	msg := &waE2E.Message{
		LocationMessage: &waE2E.LocationMessage{
			DegreesLatitude:  proto.Float64(req.Latitude),
			DegreesLongitude: proto.Float64(req.Longitude),
			Name:             proto.String(req.Name),
			Address:          proto.String(req.Address),
		},
	}
	ctx, cancel := context.WithTimeout(c.Request.Context(), actionTimeout)
	defer cancel()
	var extra whatsmeow.SendRequestExtra
	if req.MessageID != "" {
		extra.ID = types.MessageID(req.MessageID)
	}
	if _, err := client.SendMessage(ctx, jid, msg, extra); err != nil {
		c.JSON(http.StatusBadGateway, gin.H{"error": err.Error()})
		return
	}
	c.JSON(http.StatusOK, gin.H{"success": true})
}

// SendContact sends a vCard contact message.
func (h *Handler) SendContact(c *gin.Context) {
	var req struct {
		UserID      string `json:"userId" binding:"required"`
		ChatID      string `json:"chatId" binding:"required"`
		MessageID   string `json:"messageId"`
		DisplayName string `json:"displayName" binding:"required"`
		PhoneNumber string `json:"phoneNumber" binding:"required"`
	}
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	client, ok := h.requireConnectedSession(c, req.UserID)
	if !ok {
		return
	}
	jid, err := parseTargetJID(req.ChatID)
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	digits := digitsOnly(req.PhoneNumber)
	vcard := fmt.Sprintf("BEGIN:VCARD\nVERSION:3.0\nFN:%s\nTEL;type=CELL;waid=%s:+%s\nEND:VCARD", req.DisplayName, digits, digits)
	msg := &waE2E.Message{
		ContactMessage: &waE2E.ContactMessage{
			DisplayName: proto.String(req.DisplayName),
			Vcard:       proto.String(vcard),
		},
	}
	ctx, cancel := context.WithTimeout(c.Request.Context(), actionTimeout)
	defer cancel()
	var extra whatsmeow.SendRequestExtra
	if req.MessageID != "" {
		extra.ID = types.MessageID(req.MessageID)
	}
	if _, err := client.SendMessage(ctx, jid, msg, extra); err != nil {
		c.JSON(http.StatusBadGateway, gin.H{"error": err.Error()})
		return
	}
	c.JSON(http.StatusOK, gin.H{"success": true})
}

// SendSticker uploads a WebP image and sends it as a WhatsApp sticker.
func (h *Handler) SendSticker(c *gin.Context) {
	var req struct {
		UserID    string `json:"userId" binding:"required"`
		ChatID    string `json:"chatId" binding:"required"`
		MessageID string `json:"messageId"`
		DataURI   string `json:"dataUri" binding:"required"`
		MimeType  string `json:"mimeType"`
	}
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	client, ok := h.requireConnectedSession(c, req.UserID)
	if !ok {
		return
	}
	jid, err := parseTargetJID(req.ChatID)
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	file, mimeType, err := decodeDataURI(req.DataURI)
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	if req.MimeType != "" {
		mimeType = req.MimeType
	}
	if mimeType == "" {
		mimeType = "image/webp"
	}
	ctx, cancel := context.WithTimeout(c.Request.Context(), 30*time.Second)
	defer cancel()
	up, err := client.Upload(ctx, file, whatsmeow.MediaImage)
	if err != nil {
		c.JSON(http.StatusBadGateway, gin.H{"error": fmt.Sprintf("sticker upload failed: %v", err)})
		return
	}
	msg := &waE2E.Message{
		StickerMessage: &waE2E.StickerMessage{
			URL:           &up.URL,
			DirectPath:    &up.DirectPath,
			MediaKey:      up.MediaKey,
			FileEncSHA256: up.FileEncSHA256,
			FileSHA256:    up.FileSHA256,
			FileLength:    &up.FileLength,
			Mimetype:      proto.String(mimeType),
		},
	}
	var extra whatsmeow.SendRequestExtra
	if req.MessageID != "" {
		extra.ID = types.MessageID(req.MessageID)
	}
	if _, err := client.SendMessage(ctx, jid, msg, extra); err != nil {
		c.JSON(http.StatusBadGateway, gin.H{"error": err.Error()})
		return
	}
	c.JSON(http.StatusOK, gin.H{"success": true})
}
