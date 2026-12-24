# Stride

Stride is a personal AI productivity workspace uniting an AI timetable & task
scheduler (Gmail, WhatsApp, Google Calendar/ICS, Google Chat, call transcripts,
Quick Drop, webhooks) with projects, job applications, tasks, documents, a code
IDE, hackathons, competitive programming, and the EVE AI assistant.

## Documentation

| File | Purpose |
|---|---|
| `AGENTS.md` | Permanent agent rules, layering, canonical modules, and checklists |
| `context.md` | Current implementation state, route/page/file map, and verification commands |
| `docs/OPERATIONS.md` | Android/Desktop/OTA builds, Docker/VM/Vercel deployment, security, and speech providers |
| `todo.md` | Planned feature additions (items removed once implemented) |

## Stack

| Area | Technology |
|---|---|
| Frontend (`website/`) | React 19 + Vite, vanilla CSS design tokens (Loopsii Paper, Drafting Dark, Void IDE), Monaco Editor, `lucide-react`, Framer Motion |
| Native shells | Tauri v2 desktop (`website/src-tauri`), Capacitor Android (`website/android`) |
| Backend (`server/`) | FastAPI (Python 3.12), Async SQLAlchemy 2.0, PostgreSQL 16 + pgvector, Redis/LRU cache |
| Auth | Bearer `itsdangerous` tokens + Google/GitHub OAuth with native deep-link |
| Worker (`services/whatsapp-worker/`) | Go (WhatsMeow) WhatsApp bridge |
| Deploy | Docker Compose on a VM, or Vercel (frontend) + GCP VM (backend) — see `docs/OPERATIONS.md` |

Firebase is **not** used for sessions or storage; `FIREBASE_*` credentials are only needed for FCM push notifications.

## Local Setup

Prerequisites: Node.js 22.12+ or 24+, Python 3.12+, and (for full stack) Docker with Compose v2.20+.

### 1. Backend & Database

```powershell
cd server
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Set at minimum in `server/.env` (never commit `.env` files):

```dotenv
APP_ENV=development
DATABASE_URL=postgresql+asyncpg://stride:<POSTGRES_PASSWORD from .env>@localhost:5432/stride
AUTH_SECRET_KEY=<openssl rand -base64 48>
CRON_SECRET=<openssl rand -hex 32>
OPENROUTER_API_KEY=            # default EVE provider is openrouter/free
```

Start PostgreSQL and Redis (or use local instances):

```powershell
.\scripts\docker-secrets.ps1       # creates POSTGRES_PASSWORD and REDIS_PASSWORD in .env, once
docker compose up -d postgres postgres-password redis
```

Run the API from `server/`:

```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### 2. Frontend

```powershell
cd website
Copy-Item .env.example .env   # set VITE_API_URL=http://127.0.0.1:8000/api/v1
npm install
npm run dev
```

- App: `http://127.0.0.1:5173`
- API docs: `http://127.0.0.1:8000/docs`
- Health: `http://127.0.0.1:8000/api/v1/health`

### 3. Full Stack in Docker

```powershell
Copy-Item .env.docker.example server/.env
.\scripts\docker-secrets.ps1       # Linux: bash scripts/docker-secrets.sh
docker compose up --build -d
curl -i http://localhost/health
```

## Verification

```powershell
# Frontend (website/)
npm run lint && npm run build && npm test

# Backend (server/)
.\.venv\Scripts\python.exe -m pytest tests -q

# Smart test cache (root)
./scripts/test-smart.ps1 -Scope all   # server|website|worker, -PerFile, -Force
```
