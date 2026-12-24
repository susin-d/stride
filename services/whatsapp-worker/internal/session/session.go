package session

import (
	"context"
	"errors"
	"fmt"
	"log"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"time"

	"stride-whatsapp-worker/internal/events"
	"stride-whatsapp-worker/internal/models"

	"go.mau.fi/whatsmeow"
	"go.mau.fi/whatsmeow/store/sqlstore"
	waLog "go.mau.fi/whatsmeow/util/log"
)

const (
	databasePrefix = "wa_"
	databaseSuffix = ".db"
	// Every message updates encryption keys. A write-ahead log makes those writes cheap and lets reads
	// go on meanwhile; taking the write lock at the start of a transaction avoids "database is locked".
	// The driver would relax syncing with this log, and a power cut could then undo the newest keys.
	databaseOptions = "_foreign_keys=on&_journal_mode=WAL&_synchronous=FULL&_txlock=immediate&_busy_timeout=5000"
	logoutTimeout   = 8 * time.Second
)

// SessionManager manages WhatsApp client sessions across multiple users.
type SessionManager struct {
	dataDir  string
	sessions map[string]*models.SessionState
	// busy has a channel for every user whose session is being opened or deleted, closed when that is
	// done. The lock is never held during such slow work, so it does not hold up other users.
	busy map[string]chan struct{}
	lock sync.RWMutex
}

// NewSessionManager creates and initializes a new SessionManager instance.
func NewSessionManager(dataDir string) *SessionManager {
	_ = os.MkdirAll(dataDir, 0755)
	return &SessionManager{
		dataDir:  dataDir,
		sessions: make(map[string]*models.SessionState),
		busy:     make(map[string]chan struct{}),
	}
}

// reserve waits until nobody else opens or deletes the user's session. Call the returned function when done.
func (sm *SessionManager) reserve(userID string) (release func()) {
	for {
		sm.lock.Lock()
		done, taken := sm.busy[userID]
		if !taken {
			done = make(chan struct{})
			sm.busy[userID] = done
			sm.lock.Unlock()
			return func() {
				sm.lock.Lock()
				delete(sm.busy, userID)
				sm.lock.Unlock()
				close(done)
			}
		}
		sm.lock.Unlock()
		<-done
	}
}

// GetDataDir returns the active data directory path.
func (sm *SessionManager) GetDataDir() string {
	return sm.dataDir
}

// Get retrieves an existing session if present.
func (sm *SessionManager) Get(userID string) (*models.SessionState, bool) {
	sm.lock.RLock()
	defer sm.lock.RUnlock()
	sess, ok := sm.sessions[userID]
	return sess, ok
}

// Count returns the number of active sessions.
func (sm *SessionManager) Count() int {
	sm.lock.RLock()
	defer sm.lock.RUnlock()
	return len(sm.sessions)
}

// Delete removes and cleans up a session and its sqlite database.
func (sm *SessionManager) Delete(userID string) {
	defer sm.reserve(userID)()
	sm.lock.Lock()
	sess, ok := sm.sessions[userID]
	delete(sm.sessions, userID)
	sm.lock.Unlock()

	if ok && sess != nil {
		sess.RLock()
		pairing := sess.Pairing
		sess.RUnlock()
		if pairing != nil {
			pairing.Cancel()
		}
		if sess.Client != nil {
			ctx, cancel := context.WithTimeout(context.Background(), logoutTimeout)
			defer cancel()
			if err := sess.Client.Logout(ctx); err != nil && !errors.Is(err, whatsmeow.ErrNotLoggedIn) {
				log.Printf("[User %s] Phone may still list this device, logout failed: %v", userID, err)
			}
			sess.Client.Disconnect()
		}
		if sess.Container != nil {
			// An open database file cannot be removed on Windows.
			if err := sess.Container.Close(); err != nil {
				log.Printf("[User %s] Could not close the session database: %v", userID, err)
			}
		}
		for _, file := range []string{"", "-wal", "-shm"} {
			if err := os.Remove(sm.databasePath(userID) + file); err != nil && !os.IsNotExist(err) {
				log.Printf("[User %s] Could not remove the session database: %v", userID, err)
			}
		}
	}
}

// DisconnectAll closes every connection to WhatsApp and keeps the accounts linked. WhatsApp holds
// messages back from then on and delivers them after the restart.
func (sm *SessionManager) DisconnectAll() {
	sm.lock.RLock()
	defer sm.lock.RUnlock()
	for _, sess := range sm.sessions {
		if sess.Client != nil {
			sess.Client.Disconnect()
		}
	}
}

func (sm *SessionManager) databasePath(userID string) string {
	return filepath.Join(sm.dataDir, databasePrefix+userID+databaseSuffix)
}

// savedUserIDs lists the users that have a session on disk.
func (sm *SessionManager) savedUserIDs() []string {
	paths, _ := filepath.Glob(sm.databasePath("*"))
	userIDs := make([]string, 0, len(paths))
	for _, path := range paths {
		name := strings.TrimSuffix(filepath.Base(path), databaseSuffix)
		userIDs = append(userIDs, strings.TrimPrefix(name, databasePrefix))
	}
	return userIDs
}

// Restore reconnects every saved session, so messages arrive after a restart even before a user opens Stride.
func (sm *SessionManager) Restore() {
	for _, userID := range sm.savedUserIDs() {
		if _, err := sm.GetOrCreate(userID); err != nil {
			log.Printf("[User %s] Could not restore the session: %v", userID, err)
		}
	}
}

// Existing returns the user's session, or nil when they never started linking an account. Unlike
// GetOrCreate it does not create a database for everyone who only asks for their status.
func (sm *SessionManager) Existing(userID string) (*models.SessionState, error) {
	if sess, ok := sm.Get(userID); ok {
		return sess, nil
	}
	if _, err := os.Stat(sm.databasePath(userID)); err != nil {
		if os.IsNotExist(err) {
			return nil, nil
		}
		return nil, err
	}
	return sm.GetOrCreate(userID)
}

// GetOrCreate retrieves an existing session or initializes a new whatsmeow client session.
func (sm *SessionManager) GetOrCreate(userID string) (*models.SessionState, error) {
	if sess, ok := sm.Get(userID); ok {
		return sess, nil
	}
	defer sm.reserve(userID)()
	if sess, ok := sm.Get(userID); ok {
		return sess, nil
	}
	sess, err := sm.open(userID)
	if err != nil {
		return nil, err
	}
	sm.lock.Lock()
	sm.sessions[userID] = sess
	sm.lock.Unlock()

	// If device is already logged in, connect automatically in background
	if client := sess.Client; client.Store.ID != nil {
		go func() {
			if !client.IsConnected() {
				if err := client.Connect(); err != nil {
					log.Printf("[User %s] Auto-connect error: %v", userID, err)
				}
			}
		}()
	}
	return sess, nil
}

// open loads or creates the user's database and a client for it, without connecting.
func (sm *SessionManager) open(userID string) (*models.SessionState, error) {
	userDbPath := sm.databasePath(userID)
	dbLog := waLog.Stdout("Database", "WARN", true)
	container, err := sqlstore.New(context.Background(), "sqlite3", fmt.Sprintf("file:%s?%s", userDbPath, databaseOptions), dbLog)
	if err != nil {
		return nil, fmt.Errorf("failed to init sqlstore: %w", err)
	}

	deviceStore, err := container.GetFirstDevice(context.Background())
	if err != nil {
		_ = container.Close()
		return nil, fmt.Errorf("failed to get first device: %w", err)
	}

	clientLog := waLog.Stdout("Client", "INFO", true)
	client := whatsmeow.NewClient(deviceStore, clientLog)

	sess := &models.SessionState{
		Client:    client,
		Device:    deviceStore,
		Container: container,
		Chats:     make(map[string]*models.SessionChat),
		Messages:  make(map[string][]*models.SessionMessage),
	}

	if deviceStore != nil && deviceStore.ID != nil {
		sess.Connected = true
		sess.PhoneNumber = deviceStore.ID.User
		sess.PushName = deviceStore.PushName
	}

	client.AddEventHandler(func(evt interface{}) {
		events.HandleEvent(sess, userID, evt)
	})

	return sess, nil
}
