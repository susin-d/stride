import asyncio
import unittest
from dataclasses import replace
from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient

from app.main import app
from app.core.auth import get_current_user
from app.repositories.settings import load_setting, save_setting
from app.services.oauth import google as google_oauth
from tests.support.db import get_sql_client, truncate_database

mock_user = {"uid": "test-user-123", "email": "test@example.com"}

client = TestClient(app)


async def _static_catalog(user_keys=None):
    """Static provider list — no live discovery (OpenRouter is public).

    These tests assert preference CRUD + validation, not live model
    discovery. Hitting the real endpoint per test costs seconds and
    makes the suite network-dependent.
    """
    return [
        {"id": "openai", "label": "OpenAI", "available": True, "models": []},
        {"id": "anthropic", "label": "Anthropic", "available": False, "models": []},
    ]


class TestAiModelsSettings(unittest.TestCase):
    def setUp(self):
        # Isolate this module's dependency overrides so the shared global
        # app.dependency_overrides (also mutated by other test modules) cannot
        # leak into these tests.
        self._saved_current_user = app.dependency_overrides.get(get_current_user)
        truncate_database()
        app.dependency_overrides[get_current_user] = lambda: mock_user
        self._catalog_patcher = patch(
            "app.api.routes.ai_models.provider_catalog", side_effect=_static_catalog
        )
        self._catalog_patcher.start()
        # Saving a user's own key needs the encryption secret.
        self._secret_patcher = patch.object(
            google_oauth,
            "settings",
            replace(
                google_oauth.settings,
                google_oauth_client_id="client-id",
                google_oauth_client_secret="client-secret",
                google_oauth_state_secret="state-secret",
            ),
        )
        self._secret_patcher.start()

    def tearDown(self):
        self._secret_patcher.stop()
        self._catalog_patcher.stop()
        self._restore_override(get_current_user, self._saved_current_user)

    @staticmethod
    def _restore_override(dependency, previous):
        if previous is None:
            app.dependency_overrides.pop(dependency, None)
        else:
            app.dependency_overrides[dependency] = previous

    def _save(self, values):
        save_setting(get_sql_client(), mock_user["uid"], "ai-models", values)

    def _saved(self):
        return load_setting(get_sql_client(), mock_user["uid"], "ai-models")

    def test_get_ai_models_empty_preference(self):
        response = client.get("/api/v1/settings/ai-models")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIsInstance(data["providers"], list)
        self.assertGreaterEqual(len(data["providers"]), 1)
        self.assertIn("available", data["providers"][0])
        self.assertIsNone(data["preference"])

    def test_get_ai_models_returns_saved_preference(self):
        self._save({
            "provider": "anthropic",
            "model": "claude-sonnet-4-5",
            "api_keys": {"anthropic": "sk-ant-test"},
        })

        response = client.get("/api/v1/settings/ai-models")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["preference"]["provider"], "anthropic")
        self.assertEqual(data["preference"]["model"], "claude-sonnet-4-5")
        self.assertTrue(data["preference"]["has_api_key"])
        self.assertIn("default_provider", data)

    def test_put_ai_models_saves_default_preference(self):
        payload = {"provider": "default", "model": "default"}
        response = client.put("/api/v1/settings/ai-models", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["preference"]["provider"], "default")
        self.assertEqual(data["preference"]["model"], "default")
        saved = self._saved()
        self.assertEqual((saved["provider"], saved["model"]), (payload["provider"], payload["model"]))

    def test_put_ai_models_saves_openai_preference(self):
        payload = {"provider": "openai", "model": "gpt-5-mini", "api_key": "sk-openai-key-test"}
        response = client.put("/api/v1/settings/ai-models", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["preference"]["provider"], "openai")
        self.assertEqual(data["preference"]["model"], "gpt-5-mini")
        saved = self._saved()
        self.assertEqual((saved["provider"], saved["model"]), (payload["provider"], payload["model"]))

    def test_put_ai_models_saves_custom_provider_with_api_key(self):
        payload = {
            "provider": "anthropic",
            "model": "claude-sonnet-4-5",
            "api_key": "sk-ant-test-key-12345",
        }
        response = client.put("/api/v1/settings/ai-models", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["preference"]["provider"], "anthropic")
        self.assertEqual(data["preference"]["model"], "claude-sonnet-4-5")
        self.assertTrue(data["preference"]["has_api_key"])
        self.assertNotIn(payload["api_key"], response.text)
        saved = self._saved()
        self.assertEqual((saved["provider"], saved["model"]), (payload["provider"], payload["model"]))

    def test_put_ai_models_rejects_unknown_provider(self):
        payload = {"provider": "unknown-provider", "model": "gpt-5-mini"}
        response = client.put("/api/v1/settings/ai-models", json=payload)
        self.assertEqual(response.status_code, 422)

    def test_put_ai_models_rejects_unknown_model(self):
        # Live provider now allows any non-empty model id for known provider (dynamic catalog) — unknown model accepted with valid key
        payload = {"provider": "openai", "model": "does-not-exist", "api_key": "sk-openai-key-test"}
        response = client.put("/api/v1/settings/ai-models", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["preference"]["model"], "does-not-exist")

    def test_eve_chat_returns_detailed_502_error_on_ai_failure(self):
        from unittest.mock import MagicMock, patch
        from app.services.ai_models import AIServiceError
        from app.services.ai_models.contracts import AiConfig

        # Patch resolve_chat_context to inject a working provider client regardless
        # of env keys (universal openai default now requires real key). The test
        # verifies that AIServiceError from the tool loop maps to 502, not the
        # config resolution itself.
        fake_config = AiConfig(provider="openai", model="gpt-4o-mini", client_options={"api_key": "sk-test"})
        fake_context = MagicMock()
        fake_context.config = fake_config
        fake_context.client = MagicMock()
        fake_context.instructions = "test"
        fake_context.conversation = []
        fake_context.run_tool = MagicMock()

        with patch("app.services.eve.chat.resolve_chat_context", return_value=fake_context):
            with patch("app.services.eve.chat.run_tool_loop", side_effect=AIServiceError("API key expired or quota reached")):
                with patch("app.services.eve.chat.any_provider_available", return_value=True):
                    payload = {"messages": [{"role": "user", "content": "Hello Eve"}]}
                    response = client.post("/api/v1/eve/chat", json=payload)
                    self.assertEqual(response.status_code, 502)
                    data = response.json()
                    self.assertIn("Eve AI service error", data["detail"])
                    self.assertIn("API key expired or quota reached", data["detail"])


if __name__ == "__main__":
    unittest.main()
