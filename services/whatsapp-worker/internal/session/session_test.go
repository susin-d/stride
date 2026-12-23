package session

import (
	"os"
	"path/filepath"
	"testing"
)

func TestSavedUserIDs(t *testing.T) {
	dir := t.TempDir()
	for _, name := range []string{"wa_user-1.db", "wa_a_b.db", "wa_user-1.db-journal", "other.db"} {
		if err := os.WriteFile(filepath.Join(dir, name), nil, 0o600); err != nil {
			t.Fatal(err)
		}
	}
	got := NewSessionManager(dir).savedUserIDs()
	if len(got) != 2 || got[0] != "a_b" || got[1] != "user-1" {
		t.Fatalf("got %v", got)
	}
}
