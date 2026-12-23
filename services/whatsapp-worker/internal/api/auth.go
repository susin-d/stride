package api

import (
	"crypto/subtle"
	"log"
	"net/http"
	"os"

	"github.com/gin-gonic/gin"
)

// requireSecret lets only the backend use the session routes. They can read and send messages for
// every linked account, so an open port must not be enough to reach them.
func requireSecret() gin.HandlerFunc {
	secret := os.Getenv("WHATSAPP_WORKER_SECRET")
	if secret == "" {
		log.Println("WARNING: WHATSAPP_WORKER_SECRET is not set, anyone who can reach this port can use linked WhatsApp accounts")
		return func(c *gin.Context) { c.Next() }
	}
	expected := []byte("Bearer " + secret)
	return func(c *gin.Context) {
		if subtle.ConstantTimeCompare([]byte(c.GetHeader("Authorization")), expected) != 1 {
			c.AbortWithStatusJSON(http.StatusUnauthorized, gin.H{"error": "invalid worker secret"})
			return
		}
		c.Next()
	}
}
