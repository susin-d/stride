#!/usr/bin/env bash
# Manual deploy on GCP VM — backend + VM services (no website).
# Delegates to scripts/vm-deploy.sh (single source of truth).
# Run inside VM:  ~/stride/scripts/vm-manual-deploy.sh
set -euo pipefail
exec bash "$(dirname "$0")/vm-deploy.sh" "$@"
