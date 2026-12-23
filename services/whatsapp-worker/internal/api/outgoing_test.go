package api

import (
	"context"
	"errors"
	"testing"
	"time"

	"stride-whatsapp-worker/internal/models"

	"go.mau.fi/whatsmeow"
)

const ownID = "999@s.whatsapp.net"

func fakeUpload(_ context.Context, file []byte, _ whatsmeow.MediaType) (whatsmeow.UploadResponse, error) {
	return whatsmeow.UploadResponse{URL: "https://example.com/file", FileLength: uint64(len(file))}, nil
}

func TestPlainTextAndReply(t *testing.T) {
	plain, err := buildMessage(context.Background(), outgoingMessage{Content: "hi"}, ownID, fakeUpload)
	if err != nil || plain.GetConversation() != "hi" {
		t.Fatalf("got %v, %v", plain, err)
	}
	reply, err := buildMessage(context.Background(), outgoingMessage{Content: "hi", Quoted: &quotedMessage{MessageID: "A", Content: "before"}}, ownID, fakeUpload)
	if err != nil {
		t.Fatal(err)
	}
	quote := reply.GetExtendedTextMessage().GetContextInfo()
	if quote.GetStanzaID() != "A" || quote.GetParticipant() != ownID || quote.GetQuotedMessage().GetConversation() != "before" {
		t.Fatalf("got %v", quote)
	}
}

func TestAttachments(t *testing.T) {
	build := func(kind, content string) *outgoingMessage {
		return &outgoingMessage{Content: content, Media: &outgoingMedia{Type: kind, DataURI: "data:application/pdf;base64,aGVsbG8=", Filename: "a.pdf"}}
	}
	document, err := buildMessage(context.Background(), *build("document", "a.pdf"), ownID, fakeUpload)
	if err != nil {
		t.Fatal(err)
	}
	got := document.GetDocumentMessage()
	if got.GetFileName() != "a.pdf" || got.GetMimetype() != "application/pdf" || got.GetFileLength() != 5 || got.Caption != nil {
		t.Fatalf("got %v", got)
	}
	image, err := buildMessage(context.Background(), *build("image", "look"), ownID, fakeUpload)
	if err != nil || image.GetImageMessage().GetCaption() != "look" {
		t.Fatalf("got %v, %v", image, err)
	}
}

func TestBadMessagesAreRefused(t *testing.T) {
	failing := func(context.Context, []byte, whatsmeow.MediaType) (whatsmeow.UploadResponse, error) {
		return whatsmeow.UploadResponse{}, errors.New("offline")
	}
	bad := []outgoingMessage{
		{},
		{Media: &outgoingMedia{Type: "image", DataURI: "https://example.com/x.png"}},
		{Media: &outgoingMedia{Type: "image", DataURI: "data:image/png;base64,%%%"}},
		{Media: &outgoingMedia{Type: "image", DataURI: "data:image/png;base64,aGVsbG8="}},
	}
	for _, message := range bad {
		if _, err := buildMessage(context.Background(), message, ownID, failing); err == nil {
			t.Errorf("%+v was accepted", message)
		}
	}
}

func TestChatsAreEnrichedOncePerInterval(t *testing.T) {
	s := &models.SessionState{}
	now := time.Now()
	list := []models.SessionChat{{ID: "done", AvatarURL: "x"}, {ID: "group", AvatarURL: "x", IsGroup: true}, {ID: "person"}}

	first := takeChatsToEnrich(s, list, now)
	if len(first) != 2 || first[0].ID != "group" || first[1].ID != "person" {
		t.Fatalf("got %v", first)
	}
	if busy := takeChatsToEnrich(s, []models.SessionChat{{ID: "new"}}, now); busy != nil {
		t.Fatal("two runs at the same time")
	}
	s.Enriching = false
	if again := takeChatsToEnrich(s, list, now.Add(time.Hour)); again != nil {
		t.Fatalf("asked again too soon: %v", again)
	}
	if later := takeChatsToEnrich(s, list, now.Add(enrichInterval)); len(later) != 2 {
		t.Fatalf("got %v", later)
	}
}
