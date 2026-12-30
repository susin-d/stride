#!/usr/bin/env bash
# Idempotent backend + VM services deploy script for the GCP e2-micro VM.
# Used by .github/workflows/cd-vm.yml and manual SSH deploys.
# Usage:
#   TAG=main-abc1234 bash scripts/vm-deploy.sh
#   bash scripts/vm-deploy.sh   # defaults TAG=latest
set -euo pipefail

cd "$(dirname "$0")/.."

TAG="${TAG:-latest}"
export TAG

COMPOSE_CMD=(
  docker compose
  -f docker-compose.yml
  -f docker-compose.backend.yml
  -f docker-compose.ghcr.backend.yml
)

echo "== Syncing repository (main) =="
git checkout -- nginx/conf.d/default.backend.conf 2>/dev/null || true
git fetch origin main
git checkout main
git pull --ff-only origin main

if [ -f "certbot/certs/live/api.stride.susindran.in/fullchain.pem" ]; then
  echo "== Enabling HTTPS (TLS certs present) =="
  bash scripts/enable-https.sh
fi

echo "== Database passwords =="
bash scripts/docker-secrets.sh

echo "== GHCR login =="
GHCR_USER="${GHCR_USER:-susin-d}"
if [ -n "${GITHUB_TOKEN:-}" ]; then
  printf '%s' "$GITHUB_TOKEN" | docker login ghcr.io -u "$GHCR_USER" --password-stdin
elif [ -n "${GHCR_PAT:-}" ]; then
  printf '%s' "$GHCR_PAT" | docker login ghcr.io -u "$GHCR_USER" --password-stdin
else
  echo "No GITHUB_TOKEN/GHCR_PAT set — attempting anonymous pull"
fi

echo "== Pulling images (TAG=${TAG}) =="
"${COMPOSE_CMD[@]}" pull server whatsapp-worker

echo "== Starting backend + VM services =="
"${COMPOSE_CMD[@]}" up -d --remove-orphans
"${COMPOSE_CMD[@]}" up -d --force-recreate --no-deps nginx

wait_for_health() {
  local name="$1"
  local url="$2"
  local max_attempts="$3"
  local attempt=1
  while [ "$attempt" -le "$max_attempts" ]; do
    if curl -fsS --max-time 5 "$url" >/dev/null 2>&1; then
      echo "  [ok] $name ($url)"
      return 0
    fi
    sleep 2
    attempt=$((attempt + 1))
  done
  echo "  [fail] $name did not become healthy at $url" >&2
  return 1
}

echo "== Verifying service health =="
if ! wait_for_health "server" "http://localhost:8000/api/v1/health" 15 ||
   ! wait_for_health "whatsapp-worker" "http://localhost:3001/health" 10 ||
   ! wait_for_health "nginx" "http://localhost/health" 10; then
  echo "== Compose status ==" >&2
  "${COMPOSE_CMD[@]}" ps >&2 || true
  echo "== Recent service logs ==" >&2
  "${COMPOSE_CMD[@]}" logs --tail=50 server whatsapp-worker nginx >&2 || true
  exit 1
fi

echo "== Status =="
"${COMPOSE_CMD[@]}" ps

echo "== Pruning unused images and build cache =="
docker image prune -af
docker builder prune -af

echo "== Disk usage =="
df -h /

echo "Deploy complete (TAG=${TAG})"
