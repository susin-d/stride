package api

import (
	"context"
	"fmt"
	"net/http"
	"sort"
	"strings"
	"time"

	"stride-whatsapp-worker/internal/models"

	"github.com/gin-gonic/gin"
	"go.mau.fi/whatsmeow"
	"go.mau.fi/whatsmeow/types"
)

// The backend waits 70 seconds for a message and 12 for a reaction. Giving up before it does keeps
// a message from going out after the user was told that it failed.
const (
	connectTimeout = 5 * time.Second
	sendTimeout    = 60 * time.Second
	reactTimeout   = 6 * time.Second
)

// Messages returns chronological message history for a specific chat.
func (h *Handler) Messages(c *gin.Context) {
	userID := c.Param("userId")
	chatID := c.Param("chatId")

	sess, err := h.sessions.GetOrCreate(userID)
	if err != nil || sess == nil {
		c.JSON(http.StatusOK, gin.H{"messages": []interface{}{}})
		return
	}

	sess.RLock()
	msgs := sess.Messages[chatID]
	if len(msgs) == 0 {
		cleanID := strings.Split(chatID, "@")[0]
		for k, v := range sess.Messages {
			if strings.Split(k, "@")[0] == cleanID {
				msgs = v
				break
			}
		}
	}
	sortedMsgs := make([]models.SessionMessage, len(msgs))
	for i, m := range msgs {
		sortedMsgs[i] = *m
	}
	sort.Slice(sortedMsgs, func(i, j int) bool {
		return sortedMsgs[i].Timestamp.Before(sortedMsgs[j].Timestamp)
	})
	sess.RUnlock()

	c.JSON(http.StatusOK, gin.H{"messages": sortedMsgs})
}

// React sends an emoji reaction to a message.
func (h *Handler) React(c *gin.Context) {
	var req struct {
		UserID    string `json:"userId" binding:"required"`
		ChatID    string `json:"chatId" binding:"required"`
		MessageID string `json:"messageId" binding:"required"`
		// SenderID wrote the message; empty for the user's own.
		SenderID string `json:"senderId"`
		Reaction string `json:"reaction"`
	}
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}

	sess := h.connectedSession(c, req.UserID)
	if sess == nil {
		return
	}
	targetJID, err := parseChatJID(req.ChatID)
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	senderJID := types.EmptyJID
	if req.SenderID != "" {
		if senderJID, err = types.ParseJID(req.SenderID); err != nil {
			c.JSON(http.StatusBadRequest, gin.H{"error": fmt.Sprintf("invalid sender: %v", err)})
			return
		}
	}

	ctx, cancel := context.WithTimeout(context.Background(), reactTimeout)
	defer cancel()
	msg := sess.Client.BuildReaction(targetJID, senderJID, req.MessageID, req.Reaction)
	resp, err := sess.Client.SendMessage(ctx, targetJID, msg)
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("react error: %v", err)})
		return
	}

	c.JSON(http.StatusOK, gin.H{"success": true, "messageId": resp.ID})
}

// Send sends a message, with an optional attachment and quoted message, to a chat or phone number.
func (h *Handler) Send(c *gin.Context) {
	var req struct {
		UserID string `json:"userId" binding:"required"`
		ChatID string `json:"chatId" binding:"required"`
		// MessageID lets the backend recognise receipts, and makes sending again after a timeout harmless.
		MessageID string `json:"messageId"`
		outgoingMessage
	}
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	sess := h.connectedSession(c, req.UserID)
	if sess == nil {
		return
	}
	targetJID, err := parseChatJID(req.ChatID)
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}

	ctx, cancel := context.WithTimeout(context.Background(), sendTimeout)
	defer cancel()
	msg, err := buildMessage(ctx, req.outgoingMessage, sess.Client.Store.GetJID().ToNonAD().String(), sess.Client.Upload)
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	resp, err := sess.Client.SendMessage(ctx, targetJID, msg, whatsmeow.SendRequestExtra{ID: req.MessageID})
	if err != nil {
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("send error: %v", err)})
		return
	}

	c.JSON(http.StatusOK, gin.H{
		"success":   true,
		"messageId": resp.ID,
		"timestamp": resp.Timestamp.Format(time.RFC3339),
	})
}

// connectedSession returns the user's session once it is online, or answers with an error and returns nil.
func (h *Handler) connectedSession(c *gin.Context, userID string) *models.SessionState {
	sess, err := h.sessions.GetOrCreate(userID)
	if err == nil {
		sess.RLock()
		linked := sess.Linked()
		sess.RUnlock()
		// Right after a restart the account is linked, but still connecting.
		if linked && sess.Client.WaitForConnection(connectTimeout) {
			return sess
		}
	}
	c.JSON(http.StatusBadRequest, gin.H{"error": "WhatsApp is not connected for this user"})
	return nil
}

func parseChatJID(chatID string) (types.JID, error) {
	if !strings.Contains(chatID, "@") {
		chatID = digitsOnly(chatID) + "@" + types.DefaultUserServer
	}
	jid, err := types.ParseJID(chatID)
	if err != nil {
		return types.EmptyJID, fmt.Errorf("invalid JID: %w", err)
	}
	return jid, nil
}
