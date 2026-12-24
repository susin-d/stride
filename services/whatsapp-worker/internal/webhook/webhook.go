// Package webhook reports events to the Stride backend.
package webhook

import (
	"bytes"
	"context"
	"crypto/hmac"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log"
	"net/http"
	"os"
	"time"
)

const (
	requestTimeout = 30 * time.Second
	// A backend that is restarting is waited for; an event it keeps refusing is not.
	maxOutage   = 5 * time.Minute
	maxRefusals = 3
	// All requests go to one host, and every user's queue can hold a connection.
	maxIdleConnections = 32
	// Must stay below uvicorn's --timeout-keep-alive (75 seconds, see server/Dockerfile). Reusing a
	// connection the backend is just closing fails and costs a retry.
	idleTimeout = 60 * time.Second
	// How often Drain looks whether everything is delivered.
	drainInterval = 20 * time.Millisecond
)

var (
	client     = newClient()
	firstDelay = time.Second
	maxDelay   = 30 * time.Second
)

func newClient() *http.Client {
	transport := http.DefaultTransport.(*http.Transport).Clone()
	transport.MaxIdleConnsPerHost = maxIdleConnections
	transport.IdleConnTimeout = idleTimeout
	return &http.Client{Timeout: requestTimeout, Transport: transport}
}

// errRejected means that sending the same event again cannot help.
var errRejected = errors.New("rejected")

// errRefused means that the backend is up, but failed to handle the event.
var errRefused = errors.New("refused")

// GetBackendWebhookURL returns the configured backend webhook URL.
func GetBackendWebhookURL() string {
	url := os.Getenv("BACKEND_WEBHOOK_URL")
	if url == "" {
		return "http://127.0.0.1:8000/api/v1/whatsapp/webhook"
	}
	return url
}

// Send queues an event for the backend. Events of one user arrive in the order they were sent.
// The payload is encoded before Send returns, so the caller may change it afterwards.
func Send(userID string, payload map[string]interface{}) {
	send(userID, payload)
}

// SendAndWait is Send for large events: it returns once the event is out of memory.
func SendAndWait(userID string, payload map[string]interface{}) {
	if done := send(userID, payload); done != nil {
		<-done
	}
}

// SendWhenReady is Send for events that take a while to build. The event keeps its place in the
// order, and build runs in the background without holding up the caller.
func SendWhenReady(userID string, build func() map[string]interface{}) {
	events.add(userID, func() []byte { return encode(userID, build()) })
}

// Drain waits until every queued event is delivered or ctx ends, and returns how many users still
// have events waiting. Call it on shutdown, once nothing adds events anymore.
func Drain(ctx context.Context) int {
	ticker := time.NewTicker(drainInterval)
	defer ticker.Stop()
	for {
		left := events.busyUsers()
		if left == 0 {
			return 0
		}
		select {
		case <-ctx.Done():
			return left
		case <-ticker.C:
		}
	}
}

func send(userID string, payload map[string]interface{}) <-chan struct{} {
	body := encode(userID, payload)
	if body == nil {
		return nil
	}
	return events.add(userID, func() []byte { return body })
}

// encode returns nil when the payload cannot be sent.
func encode(userID string, payload map[string]interface{}) []byte {
	payload["userId"] = userID
	body, err := json.Marshal(payload)
	if err != nil {
		log.Printf("[User %s] Could not encode webhook event: %v", userID, err)
		return nil
	}
	return body
}

// deliver sends one event, trying again while that can help.
func deliver(userID string, body []byte) {
	started := time.Now()
	refusals := 0
	for delay := firstDelay; ; delay = min(delay*2, maxDelay) {
		err := post(body)
		if err == nil {
			return
		}
		if errors.Is(err, errRefused) {
			refusals++
		}
		if errors.Is(err, errRejected) || refusals >= maxRefusals || time.Since(started)+delay > maxOutage {
			log.Printf("[User %s] Webhook event lost: %v", userID, err)
			return
		}
		time.Sleep(delay)
	}
}

func post(body []byte) error {
	req, err := http.NewRequest(http.MethodPost, GetBackendWebhookURL(), bytes.NewReader(body))
	if err != nil {
		return fmt.Errorf("%w: %v", errRejected, err)
	}
	req.Header.Set("Content-Type", "application/json")
	if secret := os.Getenv("WHATSAPP_WORKER_SECRET"); secret != "" {
		mac := hmac.New(sha256.New, []byte(secret))
		mac.Write(body)
		req.Header.Set("X-Worker-Signature", hex.EncodeToString(mac.Sum(nil)))
	}
	resp, err := client.Do(req)
	if err != nil {
		return err
	}
	defer resp.Body.Close()
	// Reading the whole answer lets the connection be used again.
	_, _ = io.Copy(io.Discard, resp.Body)

	switch {
	case resp.StatusCode < 300:
		return nil
	case resp.StatusCode == http.StatusBadGateway, resp.StatusCode == http.StatusServiceUnavailable,
		resp.StatusCode == http.StatusGatewayTimeout, resp.StatusCode == http.StatusTooManyRequests:
		return fmt.Errorf("backend is unavailable: %s", resp.Status)
	case resp.StatusCode >= 500:
		return fmt.Errorf("%w: %s", errRefused, resp.Status)
	default:
		return fmt.Errorf("%w: %s", errRejected, resp.Status)
	}
}
