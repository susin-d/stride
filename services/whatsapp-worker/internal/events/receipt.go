package events

import (
	"time"

	"stride-whatsapp-worker/internal/webhook"

	"go.mau.fi/whatsmeow/types"
	waEvents "go.mau.fi/whatsmeow/types/events"
)

// receiptPayload describes a receipt for the backend, or returns nil when it says nothing new.
func receiptPayload(v *waEvents.Receipt) map[string]interface{} {
	chatID := v.Chat.String()
	seen := v.Type == types.ReceiptTypeRead || v.Type == types.ReceiptTypePlayed

	if v.Type == types.ReceiptTypeReadSelf || (v.IsFromMe && v.Type == types.ReceiptTypeRead) {
		return map[string]interface{}{"type": "chat_read", "chatId": chatID}
	}
	if v.IsFromMe || (!seen && v.Type != types.ReceiptTypeDelivered) {
		return nil
	}
	status := "delivered"
	// One member reading a group message does not mean that everybody has.
	if seen && !v.IsGroup {
		status = "read"
	}
	return map[string]interface{}{
		"type":       "receipt_update",
		"chatId":     chatID,
		"messageIds": v.MessageIDs,
		"status":     status,
		"timestamp":  v.Timestamp.Format(time.RFC3339),
	}
}

func handleReceipt(userID string, v *waEvents.Receipt) {
	if payload := receiptPayload(v); payload != nil {
		webhook.Send(userID, payload)
	}
}
