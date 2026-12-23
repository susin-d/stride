package api

import (
	"context"
	"encoding/base64"
	"errors"
	"fmt"
	"strings"

	"go.mau.fi/whatsmeow"
	"go.mau.fi/whatsmeow/proto/waE2E"
	"google.golang.org/protobuf/proto"
)

type outgoingMedia struct {
	Type     string `json:"type"`
	DataURI  string `json:"dataUri"`
	MimeType string `json:"mimeType"`
	Filename string `json:"filename"`
}

type quotedMessage struct {
	MessageID string `json:"messageId"`
	// SenderID is empty for the user's own messages.
	SenderID string `json:"senderId"`
	Content  string `json:"content"`
}

type outgoingMessage struct {
	Content string         `json:"content"`
	Media   *outgoingMedia `json:"media"`
	Quoted  *quotedMessage `json:"quoted"`
}

type uploadFunc func(ctx context.Context, file []byte, kind whatsmeow.MediaType) (whatsmeow.UploadResponse, error)

// decodeDataURI returns the file and its type.
func decodeDataURI(uri string) ([]byte, string, error) {
	header, encoded, found := strings.Cut(strings.TrimPrefix(uri, "data:"), ",")
	mimeType, isBase64 := strings.CutSuffix(header, ";base64")
	if !strings.HasPrefix(uri, "data:") || !found || !isBase64 {
		return nil, "", errors.New("attachment is not a base64 data URI")
	}
	file, err := base64.StdEncoding.DecodeString(encoded)
	if err != nil {
		return nil, "", fmt.Errorf("attachment is damaged: %w", err)
	}
	return file, mimeType, nil
}

// quoteContext makes a message a reply. ownID stands in for the sender of the user's own messages.
func quoteContext(quoted *quotedMessage, ownID string) *waE2E.ContextInfo {
	if quoted == nil || quoted.MessageID == "" {
		return nil
	}
	sender := quoted.SenderID
	if sender == "" {
		sender = ownID
	}
	return &waE2E.ContextInfo{
		StanzaID:      proto.String(quoted.MessageID),
		Participant:   proto.String(sender),
		QuotedMessage: &waE2E.Message{Conversation: proto.String(quoted.Content)},
	}
}

// buildMessage turns a request into a WhatsApp message, uploading its attachment first.
func buildMessage(ctx context.Context, out outgoingMessage, ownID string, upload uploadFunc) (*waE2E.Message, error) {
	quote := quoteContext(out.Quoted, ownID)
	if out.Media != nil {
		return buildMediaMessage(ctx, out, quote, upload)
	}
	if out.Content == "" {
		return nil, errors.New("message is empty")
	}
	if quote == nil {
		return &waE2E.Message{Conversation: proto.String(out.Content)}, nil
	}
	text := &waE2E.ExtendedTextMessage{Text: proto.String(out.Content), ContextInfo: quote}
	return &waE2E.Message{ExtendedTextMessage: text}, nil
}

func buildMediaMessage(ctx context.Context, out outgoingMessage, quote *waE2E.ContextInfo, upload uploadFunc) (*waE2E.Message, error) {
	media := out.Media
	file, mimeType, err := decodeDataURI(media.DataURI)
	if err != nil {
		return nil, err
	}
	if media.MimeType != "" {
		mimeType = media.MimeType
	}
	kinds := map[string]whatsmeow.MediaType{
		"image": whatsmeow.MediaImage, "video": whatsmeow.MediaVideo, "audio": whatsmeow.MediaAudio,
	}
	kind, known := kinds[media.Type]
	if !known {
		kind = whatsmeow.MediaDocument
	}
	up, err := upload(ctx, file, kind)
	if err != nil {
		return nil, fmt.Errorf("upload failed: %w", err)
	}

	// Stride shows the file name as text when there is no caption.
	var caption *string
	if out.Content != "" && out.Content != media.Filename {
		caption = proto.String(out.Content)
	}
	switch kind {
	case whatsmeow.MediaImage:
		return &waE2E.Message{ImageMessage: &waE2E.ImageMessage{
			Caption: caption, Mimetype: &mimeType, ContextInfo: quote,
			URL: &up.URL, DirectPath: &up.DirectPath, MediaKey: up.MediaKey,
			FileEncSHA256: up.FileEncSHA256, FileSHA256: up.FileSHA256, FileLength: &up.FileLength,
		}}, nil
	case whatsmeow.MediaVideo:
		return &waE2E.Message{VideoMessage: &waE2E.VideoMessage{
			Caption: caption, Mimetype: &mimeType, ContextInfo: quote,
			URL: &up.URL, DirectPath: &up.DirectPath, MediaKey: up.MediaKey,
			FileEncSHA256: up.FileEncSHA256, FileSHA256: up.FileSHA256, FileLength: &up.FileLength,
		}}, nil
	case whatsmeow.MediaAudio:
		return &waE2E.Message{AudioMessage: &waE2E.AudioMessage{
			Mimetype: &mimeType, ContextInfo: quote,
			URL: &up.URL, DirectPath: &up.DirectPath, MediaKey: up.MediaKey,
			FileEncSHA256: up.FileEncSHA256, FileSHA256: up.FileSHA256, FileLength: &up.FileLength,
		}}, nil
	default:
		return &waE2E.Message{DocumentMessage: &waE2E.DocumentMessage{
			Caption: caption, Mimetype: &mimeType, ContextInfo: quote, FileName: &media.Filename, Title: &media.Filename,
			URL: &up.URL, DirectPath: &up.DirectPath, MediaKey: up.MediaKey,
			FileEncSHA256: up.FileEncSHA256, FileSHA256: up.FileSHA256, FileLength: &up.FileLength,
		}}, nil
	}
}
