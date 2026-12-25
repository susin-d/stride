# Tasks

Manual deployment & infrastructure steps to finish enabling Studio subdomain publishing and any-framework builds in production:

- [ ] **Rebuild the backend Docker image on the VM** so the server container includes Node.js 20 LTS (`node`, `npm`, `npx`) and `git`:
  ```bash
  docker compose -f docker-compose.yml -f docker-compose.backend.yml up -d --build server
  ```
- [ ] **Add wildcard DNS record** at your DNS provider:
  - Type: `A`
  - Host / Name: `*.sites.stride` (for `*.sites.stride.susindran.in`)
  - Value: `<VM_EXTERNAL_IP>`
- [ ] **Set Studio environment variables** in `server/.env` on the VM:
  ```env
  STUDIO_PUBLISH_DOMAIN=sites.stride.susindran.in
  STUDIO_COMMANDS_ENABLED=true
  ```
- [ ] **Provision a wildcard TLS certificate** for `*.sites.stride.susindran.in` (Let's Encrypt DNS-01 challenge or Cloudflare Origin/Proxy SSL) and add the `listen 443 ssl` block alongside the HTTP `*.sites.stride.susindran.in` block in `nginx/conf.d/default.backend.conf`.
- [ ] **Reload Nginx** on the VM after updating config/certs:
  ```bash
  docker compose exec nginx nginx -t && docker compose exec nginx nginx -s reload
  ```
- [ ] **Verify end-to-end**:
  - Ask Eve to build a React/Vite or Vue project, confirm it builds and previews live in `ProjectPanel`.
  - Click **Publish**, choose a subdomain slug (e.g. `hello-me`), and confirm `https://hello-me.sites.stride.susindran.in/` loads cleanly.
