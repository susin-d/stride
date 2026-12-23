package events

import (
	"encoding/json"
	"fmt"
	"net/http"
	"net/http/httptest"
	"sync"
	"testing"

	"stride-whatsapp-worker/internal/models"

	"go.mau.fi/whatsmeow/types"
	waEvents "go.mau.fi/whatsmeow/types/events"
)

func TestReceiptPayload(t *testing.T) {
	cases := []struct {
		name            string
		kind            types.ReceiptType
		isGroup, fromMe bool
		wantType, want  string
	}{
		{"delivered", types.ReceiptTypeDelivered, false, false, "receipt_update", "delivered"},
		{"read", types.ReceiptTypeRead, false, false, "receipt_update", "read"},
		{"one group member read it", types.ReceiptTypeRead, true, false, "receipt_update", "delivered"},
		{"read on the user's phone", types.ReceiptTypeRead, false, true, "chat_read", ""},
		{"read on the phone, receipts off", types.ReceiptTypeReadSelf, false, true, "chat_read", ""},
		{"retry", types.ReceiptTypeRetry, false, false, "", ""},
		{"delivered to the user's phone", types.ReceiptTypeSender, false, true, "", ""},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			got := receiptPayload(&waEvents.Receipt{
				MessageSource: types.MessageSource{Chat: types.NewJID("1", types.DefaultUserServer), IsGroup: tc.isGroup, IsFromMe: tc.fromMe},
				MessageIDs:    []string{"A"},
				Type:          tc.kind,
			})
			if tc.wantType == "" {
				if got != nil {
					t.Fatalf("got %v, want nothing", got)
				}
				return
			}
			if got["type"] != tc.wantType || (tc.want != "" && got["status"] != tc.want) {
				t.Fatalf("got %v", got)
			}
		})
	}
}

func TestHistoryIsSentInBatchesWithFiles(t *testing.T) {
	var lock sync.Mutex
	var sizes []int
	files := 0
	server := httptest.NewServer(http.HandlerFunc(func(_ http.ResponseWriter, r *http.Request) {
		var event struct {
			DetailsOnly bool                    `json:"detailsOnly"`
			Messages    []models.SessionMessage `json:"messages"`
		}
		_ = json.NewDecoder(r.Body).Decode(&event)
		lock.Lock()
		defer lock.Unlock()
		sizes = append(sizes, len(event.Messages))
		for _, m := range event.Messages {
			if m.Media != nil && m.Media.URL == "file" {
				files++
			}
		}
		if !event.DetailsOnly {
			t.Error("a message batch must not reset unread counts")
		}
	}))
	defer server.Close()
	t.Setenv("BACKEND_WEBHOOK_URL", server.URL)

	messages := make([]*models.SessionMessage, 45)
	for i := range messages {
		messages[i] = &models.SessionMessage{ID: fmt.Sprint(i)}
		if i%2 == 0 {
			messages[i].Media = &models.SessionMedia{Type: "image"}
		}
	}
	sendHistory(t.Name(), messages, func(m *models.SessionMessage) { m.Media.URL = "file" })

	if fmt.Sprint(sizes) != "[20 20 5]" || files != 23 {
		t.Fatalf("batches %v with %d files", sizes, files)
	}
}

func TestLogoutForgetsTheAccountAndReportsIt(t *testing.T) {
	received := make(chan map[string]interface{}, 1)
	server := httptest.NewServer(http.HandlerFunc(func(_ http.ResponseWriter, r *http.Request) {
		var event map[string]interface{}
		_ = json.NewDecoder(r.Body).Decode(&event)
		received <- event
	}))
	defer server.Close()
	t.Setenv("BACKEND_WEBHOOK_URL", server.URL)

	s := &models.SessionState{Connected: true, PhoneNumber: "1", Chats: map[string]*models.SessionChat{"a": {}}}
	handleLoggedOut(s, t.Name())
	event := <-received
	if event["type"] != "status_update" || event["connected"] != false {
		t.Fatalf("got %v", event)
	}
	if s.Connected || s.PhoneNumber != "" || len(s.Chats) != 0 {
		t.Fatal("account data was kept")
	}
}

func TestReactionsReachMessagesInAnyOrder(t *testing.T) {
	first := &models.SessionMessage{ID: "1", ChatID: "a"}
	sameIDElsewhere := &models.SessionMessage{ID: "1", ChatID: "b"}
	addReactions([]*models.SessionMessage{first, sameIDElsewhere}, []historyReaction{
		{historyKey{"a", "1"}, &models.SessionReaction{Emoji: "x"}},
		{historyKey{"a", "missing"}, &models.SessionReaction{Emoji: "y"}},
		{historyKey{"a", "1"}, &models.SessionReaction{Emoji: "z"}},
	})
	if len(first.Reactions) != 2 || first.Reactions[0].Emoji != "x" || first.Reactions[1].Emoji != "z" {
		t.Fatalf("got %v", first.Reactions)
	}
	if len(sameIDElsewhere.Reactions) != 0 {
		t.Fatal("reaction reached a message of another chat")
	}
}
