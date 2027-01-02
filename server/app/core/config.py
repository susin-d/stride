import os
from dataclasses import dataclass

from dotenv import load_dotenv


def _app_env() -> str:
    return os.getenv("APP_ENV", "development").strip().lower()


if _app_env() == "production" and os.path.exists(".env.prod"):
    load_dotenv(".env.prod", override=True)
elif os.path.exists(".env"):
    load_dotenv(".env", override=True)
else:
    load_dotenv()

# Read again: the file may be what says that this is production, where the development secrets below are refused
app_env = _app_env()


@dataclass(frozen=True)
class Settings:
    app_name: str = os.getenv("APP_NAME", "Stride API")
    tmdb_read_access_token: str = os.getenv("TMDB_READ_ACCESS_TOKEN", "").strip()
    app_env: str = app_env
    api_v1_prefix: str = os.getenv("API_V1_PREFIX", "/api/v1")
    cors_origins_raw: str = os.getenv(
        "CORS_ORIGINS",
        "https://stride.susindran.in,http://localhost:5173,http://127.0.0.1:5173",
    )
    firebase_project_id: str | None = os.getenv("FIREBASE_PROJECT_ID")
    firebase_private_key: str | None = os.getenv("FIREBASE_PRIVATE_KEY")
    firebase_client_email: str | None = os.getenv("FIREBASE_CLIENT_EMAIL")
    firebase_private_key_id: str | None = os.getenv("FIREBASE_PRIVATE_KEY_ID")
    firebase_client_id: str | None = os.getenv("FIREBASE_CLIENT_ID")
    firebase_auth_uri: str = os.getenv(
        "FIREBASE_AUTH_URI",
        "https://accounts.google.com/o/oauth2/auth",
    )
    firebase_token_uri: str = os.getenv(
        "FIREBASE_TOKEN_URI",
        "https://oauth2.googleapis.com/token",
    )
    firebase_auth_provider_cert_url: str = os.getenv(
        "FIREBASE_AUTH_PROVIDER_X509_CERT_URL",
        "https://www.googleapis.com/oauth2/v1/certs",
    )
    firebase_client_cert_url: str | None = os.getenv(
        "FIREBASE_CLIENT_X509_CERT_URL",
    )
    firebase_type: str = os.getenv("FIREBASE_TYPE", "service_account")
    google_application_credentials: str | None = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
    github_oauth_client_id: str | None = os.getenv("GITHUB_OAUTH_CLIENT_ID")
    github_oauth_client_secret: str | None = os.getenv("GITHUB_OAUTH_CLIENT_SECRET")
    github_oauth_state_secret: str | None = os.getenv("GITHUB_OAUTH_STATE_SECRET")
    github_oauth_callback_url: str = os.getenv(
        "GITHUB_OAUTH_CALLBACK_URL",
        "http://127.0.0.1:8000/api/v1/integrations/github/callback",
    )
    google_oauth_client_id: str | None = os.getenv("GOOGLE_OAUTH_CLIENT_ID")
    google_oauth_client_secret: str | None = os.getenv("GOOGLE_OAUTH_CLIENT_SECRET")
    google_oauth_state_secret: str | None = os.getenv("GOOGLE_OAUTH_STATE_SECRET")
    google_oauth_callback_url: str = os.getenv(
        "GOOGLE_OAUTH_CALLBACK_URL",
        "http://127.0.0.1:8000/api/v1/integrations/google-calendar/callback",
    )
    google_drive_oauth_callback_url: str = os.getenv(
        "GOOGLE_DRIVE_OAUTH_CALLBACK_URL",
        "http://127.0.0.1:8000/api/v1/integrations/google-drive/callback",
    )
    google_chat_oauth_callback_url: str = os.getenv(
        "GOOGLE_CHAT_OAUTH_CALLBACK_URL",
        "http://127.0.0.1:8000/api/v1/integrations/google-chat/callback",
    )
    google_contacts_oauth_callback_url: str = os.getenv(
        "GOOGLE_CONTACTS_OAUTH_CALLBACK_URL",
        "http://127.0.0.1:8000/api/v1/integrations/google-contacts/callback",
    )
    google_gmail_oauth_callback_url: str = os.getenv(
        "GOOGLE_GMAIL_OAUTH_CALLBACK_URL",
        "http://127.0.0.1:8000/api/v1/integrations/gmail/callback",
    )
    frontend_url: str = os.getenv("FRONTEND_URL", "http://localhost:5173")
    auth_google_callback_url: str = os.getenv(
        "AUTH_GOOGLE_CALLBACK_URL",
        "http://127.0.0.1:8000/api/v1/auth/google/callback",
    )
    native_app_scheme_android: str = os.getenv("NATIVE_APP_SCHEME_ANDROID", "com.stride.app")
    native_app_scheme_tauri: str = os.getenv("NATIVE_APP_SCHEME_TAURI", "app.stride.workspace")
    auth_secret_key: str = os.getenv("AUTH_SECRET_KEY") or (
        "stride-super-secret-auth-key-change-in-prod" if app_env != "production" else ""
    )
    default_ai_provider: str = os.getenv("DEFAULT_AI_PROVIDER", "openrouter")
    openai_api_key: str | None = os.getenv("OPENAI_API_KEY")
    openai_url: str | None = os.getenv("OPENAI_URL") or None
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    anthropic_api_key: str | None = os.getenv("ANTHROPIC_API_KEY")
    anthropic_url: str | None = os.getenv("ANTHROPIC_URL") or None
    anthropic_model: str = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-5")
    gemini_api_key: str | None = os.getenv("GEMINI_API_KEY")
    gemini_url: str | None = os.getenv("GEMINI_URL") or None
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    groq_api_key: str | None = os.getenv("GROQ_API_KEY")
    groq_url: str | None = os.getenv("GROQ_URL") or None
    groq_model: str = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    groq_voice_model: str = os.getenv("GROQ_VOICE_MODEL", "llama-3.1-8b-instant")
    groq_stt_model: str = os.getenv("GROQ_STT_MODEL", "whisper-large-v3-turbo")
    deepgram_api_key: str | None = os.getenv("DEEPGRAM_API_KEY")
    deepgram_stt_url: str = os.getenv("DEEPGRAM_STT_URL", "https://api.deepgram.com/v1/listen")
    deepgram_stt_model: str = os.getenv("DEEPGRAM_STT_MODEL", "nova-3")
    openrouter_api_key: str | None = os.getenv("OPENROUTER_API_KEY")
    openrouter_url: str | None = os.getenv("OPENROUTER_URL") or None
    openrouter_model: str = os.getenv("OPENROUTER_MODEL", "openrouter/free")
    ollama_url: str | None = os.getenv("OLLAMA_URL") or None
    ollama_model: str = os.getenv("OLLAMA_MODEL", "llama3.1")
    ollama_api_key: str | None = os.getenv("OLLAMA_API_KEY")
    opencode_api_key: str | None = os.getenv("OPENCODE_API_KEY")
    opencode_url: str | None = os.getenv("OPENCODE_URL") or None
    opencode_model: str = os.getenv("OPENCODE_MODEL", "gpt-5.4-mini")
    google_cloud_tts_api_key: str | None = os.getenv("GOOGLE_CLOUD_TTS_API_KEY")
    google_cloud_tts_url: str | None = os.getenv(
        "GOOGLE_CLOUD_TTS_URL",
        "https://texttospeech.googleapis.com/v1",
    )
    google_cloud_tts_voice: str = os.getenv("GOOGLE_CLOUD_TTS_VOICE", "en-US-Standard-C")
    openrouter_tts_model: str = os.getenv("OPENROUTER_TTS_MODEL", "fish-audio/s2.1-pro-free:free")
    openrouter_tts_voice: str = os.getenv("OPENROUTER_TTS_VOICE", "alloy")
    openrouter_tts_url: str | None = os.getenv("OPENROUTER_TTS_URL") or None
    database_url: str = os.getenv(
        "DATABASE_URL",
        "sqlite+aiosqlite:///stride.db",
    )
    # Database connections kept open and allowed on top during a burst. Postgres allows 50 in total.
    db_pool_size: int = int(os.getenv("DB_POOL_SIZE", "10"))
    db_max_overflow: int = int(os.getenv("DB_MAX_OVERFLOW", "5"))
    # Threads for short blocking work, and for slow outside work such as AI replies (core/threads.py)
    io_threads: int = int(os.getenv("IO_THREADS", "32"))
    slow_threads: int = int(os.getenv("SLOW_THREADS", "16"))
    # Optional table-owner URL for startup migrations when DATABASE_URL uses a restricted role
    migration_database_url: str | None = os.getenv("MIGRATION_DATABASE_URL") or None
    smtp_host: str = os.getenv("SMTP_HOST", "")
    smtp_port: int = int(os.getenv("SMTP_PORT", "587"))
    smtp_user: str | None = os.getenv("SMTP_USER")
    smtp_password: str | None = os.getenv("SMTP_PASSWORD")
    smtp_from_email: str = os.getenv("SMTP_FROM_EMAIL", "noreply@stride.susindran.in")
    smtp_use_tls: bool = os.getenv("SMTP_USE_TLS", "true").lower() == "true"
    smtp_use_ssl: bool = os.getenv("SMTP_USE_SSL", "false").lower() == "true"
    cron_secret: str | None = os.getenv("CRON_SECRET") or (
        "stride-cron-secret" if app_env != "production" else None
    )
    # Unified serverless flag: VERCEL/Lambda auto-detect + explicit IS_SERVERLESS override (canonical — main.py uses this, ADR 0045)
    is_serverless: bool = bool(
        os.getenv("VERCEL") or os.getenv("AWS_LAMBDA_FUNCTION_NAME") or os.getenv("IS_SERVERLESS", "false").lower() == "true"
    )
    workspace_storage_path: str = os.getenv("WORKSPACE_STORAGE_PATH", "workspaces")
    redis_url: str | None = os.getenv("REDIS_URL") or None
    studio_preview_domain: str = os.getenv(
        "STUDIO_PREVIEW_DOMAIN",
        "",
    )
    studio_publish_domain: str = os.getenv(
        "STUDIO_PUBLISH_DOMAIN",
        "",
    )
    studio_command_timeout: int = int(os.getenv("STUDIO_COMMAND_TIMEOUT", "300"))
    # Commands run as the server's own system user unless STUDIO_SANDBOX_MODE=docker
    studio_commands_enabled: bool = os.getenv("STUDIO_COMMANDS_ENABLED", "true").strip().lower() == "true"
    studio_sandbox_mode: str = os.getenv("STUDIO_SANDBOX_MODE", "host").strip().lower()
    studio_sandbox_image: str = os.getenv("STUDIO_SANDBOX_IMAGE", "node:20-alpine").strip()
    studio_sandbox_memory: str = os.getenv("STUDIO_SANDBOX_MEMORY", "512m").strip()
    studio_sandbox_cpus: str = os.getenv("STUDIO_SANDBOX_CPUS", "1.0").strip()
    studio_sandbox_network: str = os.getenv("STUDIO_SANDBOX_NETWORK", "none").strip()

    # WebRTC TURN relay configuration (static credentials or coturn HMAC secret)
    turn_urls_raw: str = os.getenv("TURN_URLS", "")
    turn_username: str | None = os.getenv("TURN_USERNAME") or None
    turn_credential: str | None = os.getenv("TURN_CREDENTIAL") or None
    turn_secret: str | None = os.getenv("TURN_SECRET") or None
    turn_ttl_seconds: int = int(os.getenv("TURN_TTL_SECONDS", "3600"))
    whatsapp_gateway_url: str = os.getenv(
        "WHATSAPP_GATEWAY_URL",
        "http://whatsapp-worker:3001" if os.path.exists("/.dockerenv") else "http://127.0.0.1:3001",
    )
    whatsapp_eve_tag: str = os.getenv("WHATSAPP_EVE_TAG", "@eve")
    whatsapp_owner_name: str = os.getenv("WHATSAPP_OWNER_NAME", "Susindran")
    whatsapp_owner_aliases_raw: str = os.getenv("WHATSAPP_OWNER_ALIASES", "@susindran,@susin,@susindran_d")
    whatsapp_my_number: str = os.getenv("WHATSAPP_MY_NUMBER", "")
    whatsapp_my_jid: str = os.getenv("WHATSAPP_MY_JID", "")
    whatsapp_worker_secret: str | None = os.getenv("WHATSAPP_WORKER_SECRET")
    webhook_secret: str | None = os.getenv("WEBHOOK_SECRET")
    default_webhook_user_id: str | None = os.getenv("DEFAULT_WEBHOOK_USER_ID")
    updates_dir: str | None = os.getenv("UPDATES_DIR") or os.getenv("STATIC_UPDATES_DIR")
    updater_secret: str | None = os.getenv("UPDATER_SECRET") or os.getenv("OTA_SECRET")
    tauri_signing_public_key: str | None = os.getenv("TAURI_SIGNING_PUBLIC_KEY")

    # File logging (canonical — app.core.app_logging reads these, ADR 0050).
    # LOG_DIR may be absolute (/app/logs in Docker) or relative to server/.
    log_dir: str = os.getenv("LOG_DIR", "logs")
    log_level: str = os.getenv("LOG_LEVEL", "INFO")
    log_retention_days: int = int(os.getenv("LOG_RETENTION_DAYS", "7"))

    # Twilio PSTN provider (dual call option: in-app WebRTC vs PSTN)
    twilio_account_sid: str | None = os.getenv("TWILIO_ACCOUNT_SID")
    twilio_auth_token: str | None = os.getenv("TWILIO_AUTH_TOKEN")
    twilio_phone_number: str | None = os.getenv("TWILIO_PHONE_NUMBER")
    twilio_callback_base_url: str = os.getenv(
        "TWILIO_CALLBACK_BASE_URL",
        os.getenv("API_BASE_URL", "http://127.0.0.1:8000"),
    )
    twilio_enabled: bool = bool(os.getenv("TWILIO_ACCOUNT_SID") and os.getenv("TWILIO_AUTH_TOKEN") and os.getenv("TWILIO_PHONE_NUMBER"))

    @property
    def whatsapp_owner_aliases(self) -> list[str]:
        raw = self.whatsapp_owner_aliases_raw or ""
        return [a.strip() for a in raw.split(",") if a.strip()]

    @property
    def cors_origins(self) -> list[str]:
        raw = os.getenv("CORS_ORIGINS") or self.cors_origins_raw or ""
        return [
            origin.strip()
            for origin in raw.split(",")
            if origin.strip()
        ]


settings = Settings()
