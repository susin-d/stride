package api

import (
	"context"
	"encoding/base64"
	"fmt"
	"log"

	"stride-whatsapp-worker/internal/models"
	"stride-whatsapp-worker/internal/webhook"

	qrcode "github.com/skip2/go-qrcode"
	"go.mau.fi/whatsmeow"
)

// startPairing asks WhatsApp for QR codes, or joins the attempt that is already running.
func startPairing(s *models.SessionState, userID string) (*models.Pairing, error) {
	s.Lock()
	if s.Pairing != nil {
		defer s.Unlock()
		return s.Pairing, nil
	}
	ctx, cancel := context.WithCancel(context.Background())
	pairing := &models.Pairing{Ready: make(chan struct{}), Cancel: cancel}
	s.Pairing = pairing
	s.Unlock()

	// The library only hands out QR codes when it is asked before connecting.
	if s.Client.IsConnected() {
		s.Client.Disconnect()
	}
	codes, err := s.Client.GetQRChannel(ctx)
	if err != nil {
		endPairing(s, pairing)
		return nil, fmt.Errorf("GetQRChannel error: %w", err)
	}
	if err := s.Client.Connect(); err != nil {
		endPairing(s, pairing)
		return nil, fmt.Errorf("connect error: %w", err)
	}
	go func() {
		defer endPairing(s, pairing)
		showCodes(ctx, s, userID, pairing, codes)
	}()
	return pairing, nil
}

// showCodes publishes each QR code until the account is linked or the codes run out.
func showCodes(ctx context.Context, s *models.SessionState, userID string, pairing *models.Pairing, codes <-chan whatsmeow.QRChannelItem) {
	first := true
	for {
		select {
		case <-ctx.Done():
			return
		case item, open := <-codes:
			if !open {
				return
			}
			if item.Event != whatsmeow.QRChannelEventCode {
				log.Printf("[User %s] WhatsApp pairing: %s", userID, item.Event)
				continue
			}
			png, err := qrcode.Encode(item.Code, qrcode.Medium, 256)
			if err != nil {
				log.Printf("[User %s] Could not draw the QR code: %v", userID, err)
				continue
			}
			image := "data:image/png;base64," + base64.StdEncoding.EncodeToString(png)
			s.Lock()
			s.QRCode = image
			s.Unlock()
			if first {
				close(pairing.Ready)
				first = false
			}
			webhook.Send(userID, map[string]interface{}{"type": "qr_update", "qrCode": image})
		}
	}
}

// endPairing removes the codes, which no longer work, so that the next request starts over.
func endPairing(s *models.SessionState, pairing *models.Pairing) {
	pairing.Cancel()
	s.Lock()
	defer s.Unlock()
	select {
	case <-pairing.Ready:
	default:
		close(pairing.Ready)
	}
	if s.Pairing == pairing {
		s.Pairing = nil
		s.QRCode = ""
		s.PairingCode = ""
	}
}
