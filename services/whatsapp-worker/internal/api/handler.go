package api

import (
	"net/http"
	"strings"

	"stride-whatsapp-worker/internal/session"

	"github.com/gin-gonic/gin"
)

// Handler holds API route handlers and dependencies.
type Handler struct {
	sessions *session.SessionManager
}

// NewHandler creates a new API Handler instance.
func NewHandler(sm *session.SessionManager) *Handler {
	return &Handler{sessions: sm}
}

// RegisterRoutes attaches all HTTP endpoints to the Gin router.
func (h *Handler) RegisterRoutes(r *gin.Engine) {
	r.GET("/health", h.Health)
	s := r.Group("/session", requireSecret())
	s.POST("/pair", h.Pair)
	s.GET("/status/:userId", h.Status)
	s.GET("/chats/:userId", h.Chats)
	s.GET("/messages/:userId/:chatId", h.Messages)
	s.POST("/react", h.React)
	s.POST("/send", h.Send)
	s.POST("/disconnect", h.Disconnect)
	s.POST("/check-number", h.CheckNumber)
	s.POST("/edit", h.Edit)
	s.POST("/forward", h.Forward)
	s.POST("/poll", h.SendPoll)
	s.POST("/location", h.SendLocation)
	s.POST("/contact", h.SendContact)
	s.POST("/sticker", h.SendSticker)
	s.POST("/groups", h.CreateGroup)
	s.POST("/groups/name", h.UpdateGroupName)
	s.POST("/groups/topic", h.UpdateGroupTopic)
	s.POST("/groups/photo", h.UpdateGroupPhoto)
	s.POST("/groups/participants", h.UpdateGroupParticipants)
	s.POST("/disappearing", h.SetDisappearing)
	s.GET("/blocklist/:userId", h.GetBlocklist)
	s.POST("/blocklist", h.UpdateBlocklist)
	s.GET("/privacy/:userId", h.GetPrivacySettings)
	s.POST("/privacy", h.SetPrivacySetting)
	s.GET("/newsletters/:userId", h.GetNewsletters)
	s.GET("/communities/:userId/:communityId/subgroups", h.GetSubGroups)
	s.POST("/communities/link", h.LinkGroup)
}

// Health returns worker health status and active session count.
func (h *Handler) Health(c *gin.Context) {
	c.JSON(http.StatusOK, gin.H{
		"status":   "ok",
		"worker":   "whatsmeow",
		"sessions": h.sessions.Count(),
	})
}

func digitsOnly(raw string) string {
	return strings.Map(func(r rune) rune {
		if r >= '0' && r <= '9' {
			return r
		}
		return -1
	}, raw)
}
