package session

import (
	"database/sql"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"testing"

	"stride-whatsapp-worker/internal/models"

	_ "github.com/mattn/go-sqlite3"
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

func TestAskingForAMissingSessionCreatesNothing(t *testing.T) {
	dir := t.TempDir()
	sm := NewSessionManager(dir)
	sess, err := sm.Existing("user-1")
	if sess != nil || err != nil {
		t.Fatalf("got %v, %v", sess, err)
	}
	if files, _ := os.ReadDir(dir); len(files) != 0 || sm.Count() != 0 {
		t.Fatalf("created %v", files)
	}
}

func openOrSkip(t *testing.T, sm *SessionManager, userID string) *models.SessionState {
	t.Helper()
	sess, err := sm.GetOrCreate(userID)
	if err != nil {
		if strings.Contains(err.Error(), "requires cgo") {
			t.Skip("SQLite needs cgo")
		}
		t.Fatal(err)
	}
	return sess
}

func TestSessionLifecycle(t *testing.T) {
	dir := t.TempDir()
	sm := NewSessionManager(dir)
	openOrSkip(t, sm, "other")

	found := make([]*models.SessionState, 20)
	var wait sync.WaitGroup
	for i := range found {
		wait.Add(1)
		go func() {
			defer wait.Done()
			found[i], _ = sm.GetOrCreate("user-1")
		}()
	}
	wait.Wait()
	for _, sess := range found {
		if sess == nil || sess != found[0] {
			t.Fatal("the same user got different sessions")
		}
	}
	if sess, _ := sm.Existing("user-1"); sess != found[0] {
		t.Fatal("existing session was not found")
	}

	sm.Delete("user-1")
	if left, _ := filepath.Glob(filepath.Join(dir, "wa_user-1*")); len(left) != 0 || sm.Count() != 1 {
		t.Fatalf("left behind %v", left)
	}
}

func TestOpeningOneSessionDoesNotBlockOthers(t *testing.T) {
	sm := NewSessionManager(t.TempDir())
	sm.sessions["ready"] = &models.SessionState{}
	release := sm.reserve("slow")
	defer release()
	if sess, err := sm.GetOrCreate("ready"); sess == nil || err != nil {
		t.Fatalf("got %v, %v", sess, err)
	}
}

func BenchmarkKeyWrites(b *testing.B) {
	for name, options := range map[string]string{"before": "_foreign_keys=on", "after": databaseOptions} {
		b.Run(name, func(b *testing.B) {
			db, err := sql.Open("sqlite3", "file:"+filepath.Join(b.TempDir(), "keys.db")+"?"+options)
			if err != nil {
				b.Fatal(err)
			}
			defer db.Close()
			if _, err := db.Exec("CREATE TABLE keys (id INTEGER PRIMARY KEY, data BLOB)"); err != nil {
				b.Skip(err)
			}
			key := make([]byte, 1024)
			for i := 0; b.Loop(); i++ {
				if _, err := db.Exec("INSERT OR REPLACE INTO keys VALUES (?, ?)", i%100, key); err != nil {
					b.Fatal(err)
				}
			}
		})
	}
}
