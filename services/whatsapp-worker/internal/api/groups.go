package api

import (
	"context"
	"net/http"

	"github.com/gin-gonic/gin"
	"go.mau.fi/whatsmeow"
	"go.mau.fi/whatsmeow/types"
)

// CreateGroup creates a new WhatsApp group.
func (h *Handler) CreateGroup(c *gin.Context) {
	var req struct {
		UserID       string   `json:"userId" binding:"required"`
		Name         string   `json:"name" binding:"required"`
		Participants []string `json:"participants"`
	}
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	client, ok := h.requireConnectedSession(c, req.UserID)
	if !ok {
		return
	}
	jids := make([]types.JID, 0, len(req.Participants))
	for _, raw := range req.Participants {
		jid, err := parseTargetJID(raw)
		if err != nil {
			c.JSON(http.StatusBadRequest, gin.H{"error": "invalid participant: " + raw})
			return
		}
		jids = append(jids, jid)
	}
	ctx, cancel := context.WithTimeout(c.Request.Context(), actionTimeout)
	defer cancel()
	info, err := client.CreateGroup(ctx, whatsmeow.ReqCreateGroup{
		Name:         req.Name,
		Participants: jids,
	})
	if err != nil {
		c.JSON(http.StatusBadGateway, gin.H{"error": err.Error()})
		return
	}
	pList := make([]string, 0, len(info.Participants))
	for _, p := range info.Participants {
		pList = append(pList, p.JID.User)
	}
	c.JSON(http.StatusOK, gin.H{
		"id":           info.JID.String(),
		"name":         info.Name,
		"participants": pList,
	})
}

// UpdateGroupName changes a group's name/subject.
func (h *Handler) UpdateGroupName(c *gin.Context) {
	var req struct {
		UserID  string `json:"userId" binding:"required"`
		GroupID string `json:"groupId" binding:"required"`
		Name    string `json:"name" binding:"required"`
	}
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	client, ok := h.requireConnectedSession(c, req.UserID)
	if !ok {
		return
	}
	jid, err := parseTargetJID(req.GroupID)
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	ctx, cancel := context.WithTimeout(c.Request.Context(), actionTimeout)
	defer cancel()
	if err := client.SetGroupName(ctx, jid, req.Name); err != nil {
		c.JSON(http.StatusBadGateway, gin.H{"error": err.Error()})
		return
	}
	c.JSON(http.StatusOK, gin.H{"success": true})
}

// UpdateGroupTopic changes a group's description/topic.
func (h *Handler) UpdateGroupTopic(c *gin.Context) {
	var req struct {
		UserID  string `json:"userId" binding:"required"`
		GroupID string `json:"groupId" binding:"required"`
		Topic   string `json:"topic"`
	}
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	client, ok := h.requireConnectedSession(c, req.UserID)
	if !ok {
		return
	}
	jid, err := parseTargetJID(req.GroupID)
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	ctx, cancel := context.WithTimeout(c.Request.Context(), actionTimeout)
	defer cancel()
	if err := client.SetGroupTopic(ctx, jid, "", "", req.Topic); err != nil {
		c.JSON(http.StatusBadGateway, gin.H{"error": err.Error()})
		return
	}
	c.JSON(http.StatusOK, gin.H{"success": true})
}

// UpdateGroupPhoto sets a group's avatar from a base64 data URI.
func (h *Handler) UpdateGroupPhoto(c *gin.Context) {
	var req struct {
		UserID  string `json:"userId" binding:"required"`
		GroupID string `json:"groupId" binding:"required"`
		DataURI string `json:"dataUri" binding:"required"`
	}
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	client, ok := h.requireConnectedSession(c, req.UserID)
	if !ok {
		return
	}
	jid, err := parseTargetJID(req.GroupID)
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	avatar, _, err := decodeDataURI(req.DataURI)
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	ctx, cancel := context.WithTimeout(c.Request.Context(), actionTimeout)
	defer cancel()
	picID, err := client.SetGroupPhoto(ctx, jid, avatar)
	if err != nil {
		c.JSON(http.StatusBadGateway, gin.H{"error": err.Error()})
		return
	}
	c.JSON(http.StatusOK, gin.H{"success": true, "pictureId": picID})
}

// UpdateGroupParticipants adds, removes, promotes, or demotes group members.
func (h *Handler) UpdateGroupParticipants(c *gin.Context) {
	var req struct {
		UserID       string   `json:"userId" binding:"required"`
		GroupID      string   `json:"groupId" binding:"required"`
		Participants []string `json:"participants" binding:"required,min=1"`
		Action       string   `json:"action" binding:"required"`
	}
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	actions := map[string]whatsmeow.ParticipantChange{
		"add":     whatsmeow.ParticipantChangeAdd,
		"remove":  whatsmeow.ParticipantChangeRemove,
		"promote": whatsmeow.ParticipantChangePromote,
		"demote":  whatsmeow.ParticipantChangeDemote,
	}
	action, valid := actions[req.Action]
	if !valid {
		c.JSON(http.StatusBadRequest, gin.H{"error": "action must be add, remove, promote, or demote"})
		return
	}
	client, ok := h.requireConnectedSession(c, req.UserID)
	if !ok {
		return
	}
	jid, err := parseTargetJID(req.GroupID)
	if err != nil {
		c.JSON(http.StatusBadRequest, gin.H{"error": err.Error()})
		return
	}
	members := make([]types.JID, 0, len(req.Participants))
	for _, raw := range req.Participants {
		m, err := parseTargetJID(raw)
		if err != nil {
			c.JSON(http.StatusBadRequest, gin.H{"error": "invalid participant: " + raw})
			return
		}
		members = append(members, m)
	}
	ctx, cancel := context.WithTimeout(c.Request.Context(), actionTimeout)
	defer cancel()
	if _, err := client.UpdateGroupParticipants(ctx, jid, members, action); err != nil {
		c.JSON(http.StatusBadGateway, gin.H{"error": err.Error()})
		return
	}
	c.JSON(http.StatusOK, gin.H{"success": true})
}
