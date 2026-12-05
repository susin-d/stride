#!/usr/bin/env bash
# Pull and deploy backend + VM services on the GCP VM.
# Delegates to scripts/vm-deploy.sh (single source of truth).
# Usage:
#   bash scripts/vm-pull.sh
#   TAG=main-abc1234 bash scripts/vm-pull.sh
set -euo pipefail
exec bash "$(dirname "$0")/vm-deploy.sh" "$@"
