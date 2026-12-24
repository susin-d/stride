package webhook

import (
	"context"
	"crypto/hmac"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"io"
	"net/http"
	"net/http/httptest"
	"sync"
	"testing"
	"time"
)

type backend struct {
	lock     sync.Mutex
	answers  []int
	received []int
	badSign  bool
}

func (b *backend) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	body, _ := io.ReadAll(r.Body)
	mac := hmac.New(sha256.New, []byte("test-secret"))
	mac.Write(body)
	var event struct {
		Number int `json:"number"`
	}
	_ = json.Unmarshal(body, &event)

	b.lock.Lock()
	defer b.lock.Unlock()
	b.badSign = b.badSign || r.Header.Get("X-Worker-Signature") != hex.EncodeToString(mac.Sum(nil))
	b.received = append(b.received, event.Number)
	status := http.StatusOK
	if len(b.answers) > 0 {
		status, b.answers = b.answers[0], b.answers[1:]
	}
	w.WriteHeader(status)
}

func (b *backend) waitFor(t *testing.T, want []int) {
	t.Helper()
	deadline := time.Now().Add(5 * time.Second)
	var got []int
	for time.Now().Before(deadline) {
		b.lock.Lock()
		got = append([]int(nil), b.received...)
		b.lock.Unlock()
		if len(got) >= len(want) {
			break
		}
		time.Sleep(5 * time.Millisecond)
	}
	if len(got) != len(want) {
		t.Fatalf("received %v, want %v", got, want)
	}
	for i := range want {
		if got[i] != want[i] {
			t.Fatalf("received %v, want %v", got, want)
		}
	}
	if b.badSign {
		t.Fatal("signature does not match the body")
	}
}

func startBackend(t *testing.T, answers ...int) *backend {
	b := &backend{answers: answers}
	server := httptest.NewServer(b)
	t.Cleanup(server.Close)
	t.Setenv("BACKEND_WEBHOOK_URL", server.URL)
	t.Setenv("WHATSAPP_WORKER_SECRET", "test-secret")
	oldFirst, oldMax := firstDelay, maxDelay
	firstDelay, maxDelay = time.Millisecond, 2*time.Millisecond
	t.Cleanup(func() { firstDelay, maxDelay = oldFirst, oldMax })
	return b
}

func TestEventsArriveInOrder(t *testing.T) {
	b := startBackend(t)
	want := make([]int, 50)
	for i := range want {
		want[i] = i
		Send(t.Name(), map[string]interface{}{"number": i})
	}
	b.waitFor(t, want)
}

func TestUnavailableBackendIsWaitedFor(t *testing.T) {
	b := startBackend(t, 503, 502, 503, 503, 200)
	Send(t.Name(), map[string]interface{}{"number": 1})
	Send(t.Name(), map[string]interface{}{"number": 2})
	b.waitFor(t, []int{1, 1, 1, 1, 1, 2})
}

func TestEventThatKeepsFailingDoesNotBlockTheNext(t *testing.T) {
	b := startBackend(t, 500, 500, 500, 200)
	Send(t.Name(), map[string]interface{}{"number": 1})
	Send(t.Name(), map[string]interface{}{"number": 2})
	b.waitFor(t, []int{1, 1, 1, 2})
}

func TestRejectedEventIsNotRepeated(t *testing.T) {
	b := startBackend(t, 401, 200)
	Send(t.Name(), map[string]interface{}{"number": 1})
	Send(t.Name(), map[string]interface{}{"number": 2})
	b.waitFor(t, []int{1, 2})
}

func TestSlowEventKeepsItsPlaceWithoutBlockingTheSender(t *testing.T) {
	b := startBackend(t)
	release := make(chan struct{})
	started := make(chan struct{}, 2)
	slow := func(number int) func() map[string]interface{} {
		return func() map[string]interface{} {
			started <- struct{}{}
			<-release
			return map[string]interface{}{"number": number}
		}
	}
	SendWhenReady(t.Name(), slow(1))
	SendWhenReady(t.Name(), slow(2))
	Send(t.Name(), map[string]interface{}{"number": 3})
	// Both are being built at the same time.
	<-started
	<-started
	b.lock.Lock()
	early := len(b.received)
	b.lock.Unlock()
	if early != 0 {
		t.Fatal("a later event overtook one that is still being built")
	}
	close(release)
	b.waitFor(t, []int{1, 2, 3})
}

func TestEventThatPanicsIsSkipped(t *testing.T) {
	b := startBackend(t)
	SendWhenReady(t.Name(), func() map[string]interface{} { panic("broken message") })
	Send(t.Name(), map[string]interface{}{"number": 2})
	b.waitFor(t, []int{2})
}

func TestDrainDeliversQueuedEvents(t *testing.T) {
	b := startBackend(t, 503, 200)
	for i := range 20 {
		Send(t.Name(), map[string]interface{}{"number": i})
	}
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()
	if left := Drain(ctx); left != 0 {
		t.Fatalf("%d users still have events waiting", left)
	}
	b.lock.Lock()
	defer b.lock.Unlock()
	if len(b.received) != 21 { // 20 events, the first one sent twice
		t.Fatalf("received %d requests, want 21", len(b.received))
	}
}

func TestDrainGivesUpWhenTimeIsOver(t *testing.T) {
	b := startBackend(t)
	release := make(chan struct{})
	SendWhenReady(t.Name(), func() map[string]interface{} {
		<-release
		return map[string]interface{}{"number": 1}
	})
	ctx, cancel := context.WithTimeout(context.Background(), 50*time.Millisecond)
	defer cancel()
	if left := Drain(ctx); left != 1 {
		t.Fatalf("got %d users with events waiting, want 1", left)
	}
	close(release)
	b.waitFor(t, []int{1})
}
