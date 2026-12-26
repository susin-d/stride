from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from app.services import notifications


def _reset_fcm_state():
    notifications._fcm_init_attempted = False


def test_init_fcm_returns_existing_app():
    _reset_fcm_state()
    existing = MagicMock()
    with patch("app.services.notifications.firebase_admin.get_app", return_value=existing):
        assert notifications.init_fcm() is existing


def test_init_fcm_initializes_from_settings_env():
    _reset_fcm_state()
    fake_settings = SimpleNamespace(
        firebase_type="service_account",
        firebase_project_id="demo-proj",
        firebase_private_key_id="kid-1",
        firebase_private_key="-----BEGIN PRIVATE KEY-----\\nABC\\n-----END PRIVATE KEY-----\\n",
        firebase_client_email="bot@demo-proj.iam.gserviceaccount.com",
        firebase_client_id="12345",
        firebase_auth_uri="https://accounts.google.com/o/oauth2/auth",
        firebase_token_uri="https://oauth2.googleapis.com/token",
        firebase_auth_provider_cert_url="https://www.googleapis.com/oauth2/v1/certs",
        firebase_client_cert_url="https://example.com/cert",
        google_application_credentials=None,
    )
    fake_cred = MagicMock()
    fake_app = MagicMock(project_id="demo-proj")

    with (
        patch("app.services.notifications.settings", fake_settings),
        patch("app.services.notifications.firebase_admin.get_app", side_effect=ValueError("no app")),
        patch("app.services.notifications.credentials.Certificate", return_value=fake_cred) as cert_cls,
        patch("app.services.notifications.firebase_admin.initialize_app", return_value=fake_app) as init_app,
    ):
        result = notifications.init_fcm()

    assert result is fake_app
    init_app.assert_called_once_with(fake_cred)
    passed_info = cert_cls.call_args[0][0]
    assert passed_info["project_id"] == "demo-proj"
    assert "\nABC\n" in passed_info["private_key"]


def test_init_fcm_falls_back_to_credentials_file(tmp_path):
    _reset_fcm_state()
    cred_file = tmp_path / "sa.json"
    cred_file.write_text("{}", encoding="utf-8")
    fake_settings = SimpleNamespace(
        firebase_project_id=None,
        firebase_client_email=None,
        firebase_private_key=None,
        google_application_credentials=str(cred_file),
    )
    fake_cred = MagicMock()
    fake_app = MagicMock(project_id="file-proj")

    with (
        patch("app.services.notifications.settings", fake_settings),
        patch("app.services.notifications.firebase_admin.get_app", side_effect=ValueError("no app")),
        patch("app.services.notifications.credentials.Certificate", return_value=fake_cred) as cert_cls,
        patch("app.services.notifications.firebase_admin.initialize_app", return_value=fake_app),
    ):
        result = notifications.init_fcm()

    assert result is fake_app
    cert_cls.assert_called_once_with(str(cred_file))


def test_init_fcm_returns_none_when_unconfigured():
    _reset_fcm_state()
    fake_settings = SimpleNamespace(
        firebase_project_id=None,
        firebase_client_email=None,
        firebase_private_key=None,
        google_application_credentials=None,
    )

    with (
        patch("app.services.notifications.settings", fake_settings),
        patch("app.services.notifications.firebase_admin.get_app", side_effect=ValueError("no app")),
    ):
        assert notifications.init_fcm() is None
        assert notifications.send_push_notification("tok", "Hi", "Body") == ""
        assert notifications.send_multicast_notification(["tok"], "Hi", "Body") == {
            "success_count": 0,
            "failure_count": 0,
            "invalid_tokens": [],
        }
