package api

import (
	"context"
	"fmt"
	"log"
	"net/http"
	"time"

	"stride-whatsapp-worker/internal/models"

	"github.com/gin-gonic/gin"
	"go.mau.fi/whatsmeow"
)

// Together these stay below the backend's 12 second limit.
const (
	firstCodeTimeout = 5 * time.Second
	pairPhoneTimeout = 6 * time.Second
)

// Pair initiates WhatsApp QR code or phone number pairing code flow.
func (h *Handler) Pair(c *gin.Context) {
	var req struct {
		UserID      string `json:"userId" binding:"required"`
		PhoneNumber string `json:"phoneNumber"`
	}
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": "userId is required"})
		return
	}

	sess, err := h.sessions.GetOrCreate(req.UserID)
	if err != nil {
		log.Printf("[Pair] GetOrCreate failed for %s: %v", req.UserID, err)
		c.JSON(http.StatusInternalServerError, gin.H{"error": err.Error()})
		return
	}

	sess.RLock()
	linked := sess.Linked() || (sess.Device != nil && sess.Device.ID != nil)
	phoneNumber, pushName := sess.PhoneNumber, sess.PushName
	sess.RUnlock()
	if linked {
		c.JSON(http.StatusOK, gin.H{"connected": true, "phoneNumber": phoneNumber, "pushName": pushName})
		return
	}

	pairing, err := startPairing(sess, req.UserID)
	if err != nil {
		log.Printf("[Pair] failed for %s: %v", req.UserID, err)
		c.JSON(http.StatusInternalServerError, gin.H{"error": err.Error()})
		return
	}
	select {
	case <-pairing.Ready:
	case <-time.After(firstCodeTimeout):
	}

	if req.PhoneNumber != "" {
		h.pairPhone(c, sess, req.UserID, digitsOnly(req.PhoneNumber))
		return
	}
	sess.RLock()
	defer sess.RUnlock()
	c.JSON(http.StatusOK, gin.H{"connected": sess.Connected, "qrCode": sess.QRCode})
}

// pairPhone answers with a code to type on the phone. It needs the connection that the QR codes opened.
func (h *Handler) pairPhone(c *gin.Context, sess *models.SessionState, userID, phone string) {
	ctx, cancel := context.WithTimeout(c.Request.Context(), pairPhoneTimeout)
	defer cancel()
	code, err := sess.Client.PairPhone(ctx, phone, true, whatsmeow.PairClientChrome, "Chrome (Linux)")
	if err != nil {
		log.Printf("[Pair] pairing code failed for %s: %v", userID, err)
		c.JSON(http.StatusInternalServerError, gin.H{"error": fmt.Sprintf("pairing code failed: %v", err)})
		return
	}
	sess.Lock()
	sess.PairingCode = code
	sess.Unlock()
	c.JSON(http.StatusOK, gin.H{"connected": false, "pairingCode": code})
}

// Status returns connection status and session information for a given user.
func (h *Handler) Status(c *gin.Context) {
	userID := c.Param("userId")
	sess, err := h.sessions.Existing(userID)
	if err != nil || sess == nil {
		c.JSON(http.StatusOK, gin.H{"connected": false, "qrCode": ""})
		return
	}

	sess.RLock()
	defer sess.RUnlock()

	phoneNumber := sess.PhoneNumber
	pushName := sess.PushName
	if phoneNumber == "" && sess.Device != nil && sess.Device.ID != nil {
		phoneNumber = sess.Device.ID.User
		pushName = sess.Device.PushName
	}

	connected := sess.Linked() || (sess.Device != nil && sess.Device.ID != nil)
	c.JSON(http.StatusOK, gin.H{
		"connected":   connected,
		"qrCode":      sess.QRCode,
		"pairingCode": sess.PairingCode,
		"phoneNumber": phoneNumber,
		"pushName":    pushName,
	})
}

// Disconnect logs out and removes the WhatsApp session for the user.
func (h *Handler) Disconnect(c *gin.Context) {
	var req struct {
		UserID string `json:"userId" binding:"required"`
	}
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}

	h.sessions.Delete(req.UserID)
	c.JSON(http.StatusOK, gin.H{"success": true, "message": "logged out"})
}
