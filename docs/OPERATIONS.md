# Stride Operations Guide (Build, Deploy, Security & Speech)

Consolidated operational reference covering native builds, Docker/VM/Vercel deployments, security hardening, and EVE speech provider configuration.

---

## 1. Native & OTA Builds

**Prerequisites**: Node.js 20+, Java 17/21 (Android), Android SDK 36 (`ANDROID_HOME`), Rust 1.77+ (`x86_64-pc-windows-msvc` for Windows desktop).

**Env files**: `website/.env` (local `http://127.0.0.1:8000/api/v1`), `website/.env.android` & `website/.env.prod` (`https://api.stride.susindran.in/api/v1`). Build scripts temporarily shadow `website/.env` at `vite build` time and restore it.

### Android (Capacitor)
```powershell
# Debug APK
.\scripts\build-android.ps1 -BuildType debug

# Signed release + publish manifest (set ANDROID_KEYSTORE_PATH/PASSWORD/ALIAS/KEY_PASSWORD)
.\scripts\build-android.ps1 -BuildType release -Bundle apk -Publish -RemoteHost api.stride.susindran.in
# Bash: PUBLISH=1 REMOTE_HOST=api.stride.susindran.in ./scripts/build-android.sh release
```
- `Bundle`: `apk|aab|both`. Generates `server/static/updates/android.json` + `.apk` and `scp`s when `-Publish` is passed.

### Desktop (Tauri v2)
```powershell
# One-time signing key (paste pubkey into website/src-tauri/tauri.conf.json plugins.updater.pubkey)
npx --prefix website tauri signer generate -w $HOME/.tauri/stride.key
$env:TAURI_SIGNING_PRIVATE_KEY = Get-Content $HOME/.tauri/stride.key -Raw

# Debug / Release (MSI + NSIS + latest.json)
.\scripts\build-desktop.ps1 -BuildType debug
.\scripts\build-desktop.ps1 -BuildType release -Publish -RemoteHost api.stride.susindran.in
```
- Icons regenerate from `website/assets/icon.png` (`npx tauri icon` / `npx capacitor-assets generate --android`).

### OTA Web Bundle & All-in-One
```powershell
.\scripts\build-ota.ps1 -Publish -RemoteHost api.stride.susindran.in
.\scripts\build-all.ps1 -BuildType release -WithOTA -Publish -RemoteHost api.stride.susindran.in
```
- **Auto-update endpoints**: Desktop `GET /api/v1/updates/latest.json`, Android `GET /api/v1/updates/check?platform=android&currentVersion=…`, OTA `GET /api/v1/updates/ota/latest.json`. Artifacts served from `server/static/updates` at `/updates`.

---

## 2. Deployment

Two supported topologies:
1. **Full Docker Compose stack** on a VM (website + API + Postgres + Redis + worker + nginx).
2. **Split**: Vercel hosts `website/`, GCP e2-micro VM hosts the backend stack.

### Services & Ports
| Service | Container | Internal / Host Port | Notes |
|---|---|---|---|
| `nginx` | `stride-nginx` | 80, 443 | Edge proxy, 10r/s burst 60, Gzip, 20MB cap |
| `website` | `stride-website` | 80 / 3000 | Vite SPA (usually Vercel on VM deploys) |
| `server` | `stride-server` | 8000 / 127.0.0.1:8000 | FastAPI/Uvicorn, 512M limit, DB pool 10+5 |
| `postgres` | `stride-postgres` | 5432 / 127.0.0.1:5432 | `pgvector/pgvector:0.8.0-pg16` |
| `redis` | `stride-redis` | 6379 / — | 96M, `allkeys-lru` |
| `whatsapp-worker` | `stride-whatsapp-worker` | 3001 / 127.0.0.1:3001 | Go WhatsMeow bridge; `/session/*` needs `WHATSAPP_WORKER_SECRET` |

> **Warning**: `docker compose down -v` wipes persistent volumes (`postgres-data`, `workspace-data`, `whatsapp-data`, `redis-data`). Always omit `-v`.

### Prebuilt GHCR Images & VM Updates
Published on push to `main` by `.github/workflows/cd-vm.yml` and `docker-ghcr.yml`:
- `ghcr.io/susin-d/stride-{server,whatsapp-worker,website}:latest` (also `main`, `main-<sha>`, `v*.*.*`).

```bash
# Login once (PAT with read:packages)
echo $GITHUB_TOKEN | docker login ghcr.io -u susin-d --password-stdin

# Backend-only VM stack
docker compose -f docker-compose.yml -f docker-compose.backend.yml -f docker-compose.ghcr.backend.yml pull
docker compose -f docker-compose.yml -f docker-compose.backend.yml -f docker-compose.ghcr.backend.yml up -d

# Update running VM
cd ~/stride && TAG=latest bash scripts/vm-deploy.sh
```

### Capacity Settings (optional, `server/.env`)
| Variable | Default | Meaning |
|---|---|---|
| `DB_POOL_SIZE` / `DB_MAX_OVERFLOW` | 10 / 5 | Database connections kept open / extra ones at peaks. Keep the sum below Postgres' `max_connections`. |
| `IO_THREADS` | 32 | Threads for database and other short work |
| `SLOW_THREADS` | 16 | Threads for calls that take seconds (AI, speech, Twilio, git, mail) |

- Run one Uvicorn worker only: WebSocket connections and live Eve replies are kept in the process.
- `FORWARDED_ALLOW_IPS` (set in `docker-compose.yml`) makes the server trust the visitor's address from nginx. Keep port 8000 closed to the internet, or visitors could fake it.
- Keep-alive times must stay in this order, or connections break while being reused: nginx and the WhatsApp worker 60 s, Uvicorn 75 s.

### GCP e2-micro One-Time Setup & TLS
- Provision Debian 12 e2-micro (30GB, HTTP/HTTPS allowed), install Docker + Compose plugin, and add **1GB swap** (`/swapfile`).
- Copy `.env.docker.example` to `server/.env` and set `AUTH_SECRET_KEY`, `CRON_SECRET`, `WHATSAPP_WORKER_SECRET`, `SMTP_*` (without a mail server nobody can sign up with a password), `CORS_ORIGINS`, `FRONTEND_URL=https://stride.susindran.in`, `WORKSPACE_STORAGE_PATH`, and AI keys.
- Point DNS `A` record `api.stride.susindran.in → <VM_EXTERNAL_IP>`, then issue TLS:
  ```bash
  mkdir -p certbot/www certbot/certs
  EMAIL=you@susindran.in ./scripts/init-letsencrypt.sh
  ./scripts/enable-https.sh
  ```

### Postgres & Redis Passwords
- `scripts/docker-secrets.sh` (Windows: `docker-secrets.ps1`) creates `POSTGRES_PASSWORD` and `REDIS_PASSWORD` in `.env` next to `docker-compose.yml`. `vm-deploy.sh` and `start*.bat` run it; existing values stay. Compose refuses to start without them and builds `DATABASE_URL` and `REDIS_URL` for the server.
- The `postgres-password` service gives an existing database the password from `.env` on every start, then ends. To change a password, edit `.env` (letters and digits only) and run `docker compose up -d` again.
- Programs outside Docker need the password from `.env`, for example `DATABASE_URL` in `server/.env` for a local API.

### Vercel Frontend
- Set `VITE_API_URL=https://api.stride.susindran.in/api/v1` in Vercel Project Settings.
- Set `stride.susindran.in` as Primary domain (`vercel.json` handles SPA rewrites, 308 redirect from `stride.vercel.app`, and cron `*/15 * * * *` → `/api/v1/cron/execute-schedules`).

### Watchlist Catalog

Set `TMDB_READ_ACCESS_TOKEN` in the backend environment. Use the [TMDB API Read Access Token](https://developer.themoviedb.org/docs/authentication-application) from the app's TMDB account. For Docker, add it to `server/.env` and recreate the server container. Manual watchlist entry is available without a token.

### Database Migrations
- They run automatically each time the server starts; no manual SQL is needed. Look for `Database migrations:` in `docker logs stride-server`.
- Each run is one transaction behind a lock: a failure changes nothing, and servers starting together do not clash. The server still starts after a failure, so check the log for `Database migration failed`.
- Tables, columns and non-unique indexes are added from the models. One-time data changes live in `server/app/db/migrations/steps.py` and are recorded in `schema_migrations`. Nothing is dropped automatically.
- If `DATABASE_URL` uses the restricted `stride_app` role, set `MIGRATION_DATABASE_URL` to the table owner's URL.
- Row-level security and the `stride_app` role stay manual (see Security).

### Common Troubleshooting
| Symptom | Fix |
|---|---|
| `AUTH_SECRET_KEY must be strong` | Generate with `openssl rand -base64 48` into `server/.env` |
| CORS 403 from preview, or Google login refused there | Add the preview to `CORS_ORIGINS`, for example `https://stride-*.vercel.app`. `https://*.vercel.app` is not accepted for logins, because anybody can put a site there |
| `502` on `/api` | Check `docker logs stride-server` (often `DATABASE_URL` typo) |
| `WHATSAPP_WORKER_SECRET is not set` in the logs, or `401` between server and worker | Set it once in `server/.env` (both containers read that file), then recreate both. In production the server refuses WhatsApp events (`503`) until it is set |
| `503` saying encryption is not configured when saving or using an own AI key | Set `GOOGLE_OAUTH_CLIENT_ID`, `GOOGLE_OAUTH_CLIENT_SECRET` and `GOOGLE_OAUTH_STATE_SECRET`. Changing the state secret makes saved AI keys and Google tokens unreadable, so users must enter or link them again |
| `503` with `Retry-After` on `/api` | All database connections were busy for 10 seconds: look for slow queries, then raise `DB_POOL_SIZE` |
| OOM on e2-micro | Check `docker stats --no-stream` + `free -h`, run `docker system prune` |
| Gradle `java.home` / `local.properties` | Set `JAVA_HOME` (JDK 21) and `sdk.dir=$env:ANDROID_HOME` in `website/android/local.properties` |

### MCP Server (Claude Code, Cursor and other AI apps)
- Endpoint: `https://api.stride.susindran.in/api/v1/mcp` (locally `http://127.0.0.1:8000/api/v1/mcp`). It runs inside the API; nothing extra to deploy.
- Create a token in Stride under Settings → Integrations → AI apps (MCP), then paste the shown command or configuration:
  ```bash
  claude mcp add --transport http stride https://api.stride.susindran.in/api/v1/mcp --header "Authorization: Bearer <token>"
  ```
- Tokens last 90 days and are revoked under Settings → Account → Devices & sessions. "Revoke other devices" and a password reset end them too.
- Apps that can only sign in with OAuth, such as custom connectors on claude.ai, are not supported.

---

## 3. Security

### Required Production Env
```dotenv
AUTH_SECRET_KEY=<openssl rand -base64 48>
CRON_SECRET=<openssl rand -hex 32>
WHATSAPP_WORKER_SECRET=<openssl rand -hex 32>
DATABASE_URL=postgresql+psycopg2://stride_app:<strong_pass>@postgres:5432/stride
TWILIO_AUTH_TOKEN=<token>
CORS_ORIGINS=https://stride.susindran.in
# Terminal commands run as the server's own user; set to false unless every account is trusted
STUDIO_COMMANDS_ENABLED=false
```

### Controls & Verification
- **Runtime**: Non-root `appuser` (UID 10001), fail-closed secrets, BOLA owner guards, SSRF protection for every address a user can name (`core/public_http.py`, which connects to the address it checked), `realpath` traversal checks, `pickle`-free JSON cache, prod-only rate limiting (`core/rate_limit.py`), API docs gated in prod.
- **RLS**: Apply `psql $DATABASE_URL -f sql/migrations.sql` as the table owner (idempotent; not part of the automatic migrations); app sets `SET LOCAL app.current_user_id = '<uid>'` per request.
- **Webhooks**: Go worker sends `X-Worker-Signature: hex(HMAC-SHA256(secret, rawBody))` verified in `api/routes/whatsapp/webhook.py`. Twilio `X-Twilio-Signature` (HMAC-SHA1) is verified in production.
- **Scans**: `gitleaks detect --source . --verbose`, `pip-audit`, `npm audit --audit-level=moderate`.

---

## 4. EVE Speech Providers (STT / TTS)

| Provider | Free Tier (approx.) | Notes |
|---|---|---|
| **Groq Whisper** (STT) | ~480 min/day (rate-limited) | Fast voice path default |
| **Google Cloud** (STT / TTS) | 60 min STT / 4M chars (~4,000 min) TTS | Standard voices |
| **OpenRouter — Fish S2.1 Pro Free** (TTS) | 200 req/day (no SLA) | `fish-audio/s2.1-pro-free:free` via `OPENROUTER_API_KEY`; optional `OPENROUTER_TTS_MODEL`, `OPENROUTER_TTS_VOICE`, `OPENROUTER_TTS_URL`; falls back to browser TTS when unconfigured |
| **Browser Web Speech** (STT / TTS) | Unlimited (local) | Zero-key fallback |
