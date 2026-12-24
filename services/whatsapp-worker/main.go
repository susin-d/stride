package main

import (
	"context"
	"log"
	"net/http"
	"os"
	"os/signal"
	"strings"
	"syscall"
	"time"

	"stride-whatsapp-worker/internal/api"
	"stride-whatsapp-worker/internal/session"
	"stride-whatsapp-worker/internal/webhook"

	"github.com/gin-contrib/cors"
	"github.com/gin-gonic/gin"
	"github.com/joho/godotenv"
	_ "github.com/mattn/go-sqlite3"
)

const (
	// A client that opens a connection and sends nothing must not hold it forever.
	readHeaderTimeout = 10 * time.Second
	idleTimeout       = 2 * time.Minute
	// Docker kills the process 10 seconds after asking it to stop; both steps must fit in that.
	requestsTimeout = 3 * time.Second
	eventsTimeout   = 5 * time.Second
)

func splitCSV(s string) []string {
	parts := strings.Split(s, ",")
	for i, p := range parts {
		parts[i] = strings.TrimSpace(p)
	}
	return parts
}

func main() {
	_ = godotenv.Load()
	dataDir := os.Getenv("DATA_DIR")
	if dataDir == "" {
		dataDir = "data"
	}

	sessionManager := session.NewSessionManager(dataDir)
	go sessionManager.Restore()
	apiHandler := api.NewHandler(sessionManager)

	gin.SetMode(gin.ReleaseMode)
	r := gin.New()
	// The container's health check would fill the log.
	r.Use(gin.LoggerWithConfig(gin.LoggerConfig{SkipPaths: []string{"/health"}}), gin.Recovery())
	allowedOrigins := os.Getenv("CORS_ORIGINS")
	if allowedOrigins == "" {
		allowedOrigins = "https://stride.susindran.in,http://localhost:5173,http://127.0.0.1:5173"
	}
	origins := []string{}
	for _, o := range splitCSV(allowedOrigins) {
		if o != "" {
			origins = append(origins, o)
		}
	}
	r.Use(cors.New(cors.Config{
		AllowOrigins:     origins,
		AllowMethods:     []string{"GET", "POST", "PUT", "DELETE", "OPTIONS"},
		AllowHeaders:     []string{"Origin", "Content-Type", "Authorization", "X-Worker-Signature"},
		ExposeHeaders:    []string{"Content-Length"},
		AllowCredentials: true,
	}))

	apiHandler.RegisterRoutes(r)

	port := os.Getenv("PORT")
	if port == "" {
		port = "3001"
	}

	srv := &http.Server{
		Addr:              ":" + port,
		Handler:           r,
		ReadHeaderTimeout: readHeaderTimeout,
		IdleTimeout:       idleTimeout,
	}

	go func() {
		log.Printf("Stride Go Whatsmeow Worker running on :%s\n", port)
		if err := srv.ListenAndServe(); err != nil && err != http.ErrServerClosed {
			log.Fatalf("Server error: %v\n", err)
		}
	}()

	quit := make(chan os.Signal, 1)
	signal.Notify(quit, syscall.SIGINT, syscall.SIGTERM)
	<-quit

	log.Println("Shutting down whatsmeow worker...")
	shutdown(srv, sessionManager)
}

// shutdown stops the sources of events first and then delivers those that are still queued, because
// WhatsApp does not send an event again that the worker has already received.
func shutdown(srv *http.Server, sessions *session.SessionManager) {
	requests, cancelRequests := context.WithTimeout(context.Background(), requestsTimeout)
	defer cancelRequests()
	if err := srv.Shutdown(requests); err != nil {
		log.Printf("Some requests were cut off: %v", err)
	}
	sessions.DisconnectAll()

	queued, cancelQueued := context.WithTimeout(context.Background(), eventsTimeout)
	defer cancelQueued()
	if left := webhook.Drain(queued); left > 0 {
		log.Printf("Webhook events of %d users were not delivered before the shutdown", left)
	}
}
