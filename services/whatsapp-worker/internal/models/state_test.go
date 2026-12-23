package models

import (
	"fmt"
	"testing"
)

func TestRememberKeepsRecentMessagesWithoutFiles(t *testing.T) {
	s := &SessionState{Messages: make(map[string][]*SessionMessage)}
	message := &SessionMessage{ChatID: "c", Media: &SessionMedia{URL: "data:x"}}
	for i := range maxRecentMessages + 5 {
		message.ID = fmt.Sprint(i)
		s.Remember(message)
	}
	kept := s.Messages["c"]
	if len(kept) != maxRecentMessages || kept[0].ID != "5" {
		t.Fatalf("kept %d messages from %s", len(kept), kept[0].ID)
	}
	if kept[0].Media.URL != "" || message.Media.URL != "data:x" {
		t.Fatal("only the kept copy may lose its file")
	}
}
