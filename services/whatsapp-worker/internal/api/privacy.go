package api

import (
	"context"
	"net/http"
	"time"

	"github.com/gin-gonic/gin"
	"go.mau.fi/whatsmeow/types"
	"go.mau.fi/whatsmeow/types/events"
)

// SetDisappearing updates the disappearing messages timer (in seconds; 0 disables).
func (h *Handler) SetDisappearing(c *gin.Context) {
	var req struct {
		UserID       string `json:"userId" binding:"required"`
		ChatID       string `json:"chatId" binding:"required"`
		TimerSeconds int64  `json:"timerSeconds"`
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
	timer := time.Duration(req.TimerSeconds) * time.Second
	if err := client.SetDisappearingTimer(ctx, jid, timer, time.Now()); err != nil {
		c.JSON(http.StatusBadGateway, gin.H{"error": err.Error()})
		return
	}
	c.JSON(http.StatusOK, gin.H{"success": true, "timerSeconds": req.TimerSeconds})
}

// GetBlocklist lists blocked WhatsApp contacts.
func (h *Handler) GetBlocklist(c *gin.Context) {
	userID := c.Param("userId")
	client, ok := h.requireConnectedSession(c, userID)
	if !ok {
		return
	}
	ctx, cancel := context.WithTimeout(c.Request.Context(), actionTimeout)
	defer cancel()
	bl, err := client.GetBlocklist(ctx)
	if err != nil {
		c.JSON(http.StatusBadGateway, gin.H{"error": err.Error()})
		return
	}
	jids := make([]string, 0, len(bl.JIDs))
	for _, j := range bl.JIDs {
		jids = append(jids, j.String())
	}
	c.JSON(http.StatusOK, gin.H{"jids": jids, "dhash": bl.DHash})
}

// UpdateBlocklist blocks or unblocks a contact JID.
func (h *Handler) UpdateBlocklist(c *gin.Context) {
	var req struct {
		UserID string `json:"userId" binding:"required"`
		ChatID string `json:"chatId" binding:"required"`
		Action string `json:"action" binding:"required"`
	}
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	var action events.BlocklistChangeAction
	switch req.Action {
	case "block":
		action = events.BlocklistChangeActionBlock
	case "unblock":
		action = events.BlocklistChangeActionUnblock
	default:
		c.JSON(http.StatusBadRequest, gin.H{"error": "action must be block or unblock"})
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
	bl, err := client.UpdateBlocklist(ctx, jid, action)
	if err != nil {
		c.JSON(http.StatusBadGateway, gin.H{"error": err.Error()})
		return
	}
	jids := make([]string, 0, len(bl.JIDs))
	for _, j := range bl.JIDs {
		jids = append(jids, j.String())
	}
	c.JSON(http.StatusOK, gin.H{"jids": jids})
}

// GetPrivacySettings returns the user's current WhatsApp privacy settings.
func (h *Handler) GetPrivacySettings(c *gin.Context) {
	userID := c.Param("userId")
	client, ok := h.requireConnectedSession(c, userID)
	if !ok {
		return
	}
	ctx, cancel := context.WithTimeout(c.Request.Context(), actionTimeout)
	defer cancel()
	settings, err := client.TryFetchPrivacySettings(ctx, false)
	if err != nil {
		c.JSON(http.StatusBadGateway, gin.H{"error": err.Error()})
		return
	}
	c.JSON(http.StatusOK, gin.H{
		"last":         string(settings.LastSeen),
		"profile":      string(settings.Profile),
		"status":       string(settings.Status),
		"readreceipts": string(settings.ReadReceipts),
		"online":       string(settings.Online),
		"groupadd":     string(settings.GroupAdd),
		"calladd":      string(settings.CallAdd),
	})
}

// SetPrivacySetting updates one WhatsApp privacy setting.
func (h *Handler) SetPrivacySetting(c *gin.Context) {
	var req struct {
		UserID  string `json:"userId" binding:"required"`
		Setting string `json:"setting" binding:"required"`
		Value   string `json:"value" binding:"required"`
	}
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	client, ok := h.requireConnectedSession(c, req.UserID)
	if !ok {
		return
	}
	ctx, cancel := context.WithTimeout(c.Request.Context(), actionTimeout)
	defer cancel()
	updated, err := client.SetPrivacySetting(ctx, types.PrivacySettingType(req.Setting), types.PrivacySetting(req.Value))
	if err != nil {
		c.JSON(http.StatusBadGateway, gin.H{"error": err.Error()})
		return
	}
	c.JSON(http.StatusOK, gin.H{
		"last":         string(updated.LastSeen),
		"profile":      string(updated.Profile),
		"status":       string(updated.Status),
		"readreceipts": string(updated.ReadReceipts),
		"online":       string(updated.Online),
		"groupadd":     string(updated.GroupAdd),
		"calladd":      string(updated.CallAdd),
	})
}

// GetNewsletters lists subscribed WhatsApp Channels / Newsletters.
func (h *Handler) GetNewsletters(c *gin.Context) {
	userID := c.Param("userId")
	client, ok := h.requireConnectedSession(c, userID)
	if !ok {
		return
	}
	ctx, cancel := context.WithTimeout(c.Request.Context(), actionTimeout)
	defer cancel()
	list, err := client.GetSubscribedNewsletters(ctx)
	if err != nil {
		c.JSON(http.StatusBadGateway, gin.H{"error": err.Error()})
		return
	}
	items := make([]gin.H, 0, len(list))
	for _, nl := range list {
		items = append(items, gin.H{
			"id":          nl.ID.String(),
			"name":        nl.ThreadMeta.Name.Text,
			"description": nl.ThreadMeta.Description.Text,
			"subscribers": nl.ThreadMeta.SubscriberCount,
		})
	}
	c.JSON(http.StatusOK, gin.H{"newsletters": items})
}

// GetSubGroups returns the subgroups belonging to a community.
func (h *Handler) GetSubGroups(c *gin.Context) {
	userID := c.Param("userId")
	communityID := c.Param("communityId")
	client, ok := h.requireConnectedSession(c, userID)
	if !ok {
		return
	}
	jid, err := parseTargetJID(communityID)
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	ctx, cancel := context.WithTimeout(c.Request.Context(), actionTimeout)
	defer cancel()
	groups, err := client.GetSubGroups(ctx, jid)
	if err != nil {
		c.JSON(http.StatusBadGateway, gin.H{"error": err.Error()})
		return
	}
	items := make([]gin.H, 0, len(groups))
	for _, g := range groups {
		items = append(items, gin.H{"id": g.JID.String(), "name": g.Name})
	}
	c.JSON(http.StatusOK, gin.H{"groups": items})
}

// LinkGroup links a child group to a community.
func (h *Handler) LinkGroup(c *gin.Context) {
	var req struct {
		UserID      string `json:"userId" binding:"required"`
		CommunityID string `json:"communityId" binding:"required"`
		GroupID     string `json:"groupId" binding:"required"`
	}
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	client, ok := h.requireConnectedSession(c, req.UserID)
	if !ok {
		return
	}
	parent, err := parseTargetJID(req.CommunityID)
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	child, err := parseTargetJID(req.GroupID)
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	ctx, cancel := context.WithTimeout(c.Request.Context(), actionTimeout)
	defer cancel()
	if err := client.LinkGroup(ctx, parent, child); err != nil {
		c.JSON(http.StatusBadGateway, gin.H{"error": err.Error()})
		return
	}
	c.JSON(http.StatusOK, gin.H{"success": true})
}
