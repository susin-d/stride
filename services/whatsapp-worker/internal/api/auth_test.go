package api

import (
	"net/http"
	"net/http/httptest"
	"testing"

	"stride-whatsapp-worker/internal/session"

	"github.com/gin-gonic/gin"
)

func statusOf(t *testing.T, r *gin.Engine, method, path, authorization string) int {
	t.Helper()
	req := httptest.NewRequest(method, path, nil)
	if authorization != "" {
		req.Header.Set("Authorization", authorization)
	}
	w := httptest.NewRecorder()
	r.ServeHTTP(w, req)
	return w.Code
}

func routerWithSecret(t *testing.T, secret string) *gin.Engine {
	t.Helper()
	t.Setenv("WHATSAPP_WORKER_SECRET", secret)
	gin.SetMode(gin.TestMode)
	r := gin.New()
	NewHandler(session.NewSessionManager(t.TempDir())).RegisterRoutes(r)
	return r
}

func TestEverySessionRouteNeedsTheSecret(t *testing.T) {
	r := routerWithSecret(t, "s3cret")
	for _, route := range r.Routes() {
		if route.Path == "/health" {
			continue
		}
		for _, authorization := range []string{"", "Bearer wrong", "s3cret"} {
			if code := statusOf(t, r, route.Method, route.Path, authorization); code != http.StatusUnauthorized {
				t.Errorf("%s %s with %q: got %d", route.Method, route.Path, authorization, code)
			}
		}
	}
	if code := statusOf(t, r, "GET", "/session/status/user-1", "Bearer s3cret"); code != http.StatusOK {
		t.Errorf("with the secret: got %d", code)
	}
	if code := statusOf(t, r, "GET", "/health", ""); code != http.StatusOK {
		t.Errorf("health check: got %d", code)
	}
}

func TestWithoutASecretTheWorkerIsOpenForDevelopment(t *testing.T) {
	r := routerWithSecret(t, "")
	if code := statusOf(t, r, "GET", "/session/status/user-1", ""); code != http.StatusOK {
		t.Errorf("got %d", code)
	}
}
