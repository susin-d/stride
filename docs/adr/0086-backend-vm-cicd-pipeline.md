# ADR 0086 — Unified CI/CD Pipeline for Backend and VM Services

## Status

Accepted

- Date: 2026-12-05
- Deciders: @susin-d
- Tags: `cicd`, `github-actions`, `docker`, `gcp-vm`, `ghcr`

## Context

The previous GitHub Actions setup (`docker-backend.yml`, `docker-ghcr.yml`, `deploy-gcp.yml`) had four structural gaps:

1. **No automated test gates**: Images were built and deployed to the GCP `e2-micro` VM without running `pytest` (`server/`) or `go vet`/`go test` (`services/whatsapp-worker/`).
2. **Missing worker build**: `docker-backend.yml` triggered on `services/whatsapp-worker/**` changes but only built `server`, leaving `whatsapp-worker` unbuilt/stale on backend deployments.
3. **GHCR image naming drift**: Following the `dashboard` → `stride` rebrand (ADR 0056), `docker-ghcr.yml` pushed `ghcr.io/susin-d/stride-*`, while `docker-backend.yml` and `docker-compose.ghcr*.yml` still referenced `ghcr.io/susin-d/dashboard-*`.
4. **Fragile VM deployment**: `deploy-gcp.yml` relied on `workflow_run` without concurrency locks, deployed mutable `:latest` tags instead of commit-pinned tags, omitted health checks for `whatsapp-worker` and `nginx`, and lacked failure log diagnostics.

## Decision

Unify testing, image building, and VM deployment into two composable workflows and one idempotent VM deploy script:

- **CI gate (`.github/workflows/ci.yml`)**: Runs on `pull_request`, `push` to `main`, and `workflow_call`. Uses `dorny/paths-filter@v3` on PRs/pushes to run `test-server` (`pytest tests -q`), `test-worker` (`go vet ./...` + `go test -v ./...`), and `validate-infra` (`docker compose config --quiet` + `bash -n scripts/*.sh`).
- **CD pipeline (`.github/workflows/cd-vm.yml`)**: Replaces `docker-backend.yml` and `deploy-gcp.yml`. Calls `ci.yml` as a mandatory `test` gate, builds and pushes both `ghcr.io/susin-d/stride-server` and `ghcr.io/susin-d/stride-whatsapp-worker` with immutable `main-<short_sha>` tags, and deploys to the `production` environment with `concurrency: deploy-gcp-vm` (`cancel-in-progress: false`).
- **Single deploy script (`scripts/vm-deploy.sh`)**: Pulls the exact `TAG`, restarts the backend Compose stack (`docker-compose.yml` + `docker-compose.backend.yml` + `docker-compose.ghcr.backend.yml`), verifies health endpoints for `server` (`8000`), `whatsapp-worker` (`3001`), and `nginx` (`80`), dumps container logs on failure, and prunes dangling images. `scripts/vm-pull.sh` and `scripts/vm-manual-deploy.sh` delegate to it.
- **Image standardization**: `docker-compose.ghcr.backend.yml`, `docker-compose.ghcr.yml`, and `docker-ghcr.yml` (scoped to `website/**` + manual dispatch) standardize on `ghcr.io/susin-d/stride-{server,whatsapp-worker,website}`.

## Consequences

- **Positive:** Broken tests or invalid Compose configs block image builds and VM deploys; `whatsapp-worker` stays in sync with `server`; deploys are SHA-pinned, serialized, and self-diagnosing on failure.
- **Negative / Cost:** Every backend/worker push to `main` runs `pytest` and `go test` before building (~1–2 min added before deploy).
- **Follow-up:** Ensure GHCR packages `stride-server` and `stride-whatsapp-worker` have appropriate visibility/permissions for the VM's `GITHUB_TOKEN` or PAT.

## Alternatives Considered

| Alternative | Why rejected |
|-------------|--------------|
| Keep `workflow_run` chaining | Cannot pass immutable `sha_tag` cleanly, duplicates triggers, and lacks a single atomic status view |
| Build Docker images on the `e2-micro` VM | Exhausts 1 GB RAM / 1 vCPU on `e2-micro` and risks OOM-killing live Postgres/Redis/FastAPI containers |
| Do nothing | Leaves `whatsapp-worker` unbuilt on backend deploys and ships untested code |

## References

- `.github/workflows/ci.yml`
- `.github/workflows/cd-vm.yml`
- `scripts/vm-deploy.sh`
- `docker-compose.ghcr.backend.yml`
