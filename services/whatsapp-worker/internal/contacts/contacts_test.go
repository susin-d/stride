package contacts

import (
	"testing"
	"time"

	"stride-whatsapp-worker/internal/models"
)

func TestKnownAvatar(t *testing.T) {
	now := time.Now()
	s := &models.SessionState{
		AvatarCache:    map[string]string{"with": "url", "without": ""},
		AvatarFailedAt: map[string]time.Time{"recent": now.Add(-time.Second), "old": now.Add(-time.Hour)},
	}
	for key, want := range map[string]struct {
		url   string
		known bool
	}{
		"with": {"url", true}, "without": {"", true}, "recent": {"", true}, "old": {"", false}, "new": {"", false},
	} {
		if url, known := knownAvatar(s, key, now); url != want.url || known != want.known {
			t.Errorf("%s: got %q, %v", key, url, known)
		}
	}
}
