# Stage 7 — Deployment prep (complete)

**No deploy was performed.** This stage only produces templates and a
step-by-step guide the user can follow on a VPS when ready.

## What was built

- `deploy/Caddyfile` — production reverse proxy + static server
  config. Serves the built React bundle from
  `/srv/agentapply/frontend/dist`, proxies `/api/*` to the FastAPI
  unit on `127.0.0.1:8000`, sends baseline security headers
  (CSP, HSTS, frame/referrer/nosniff), and writes rotated logs
  to `/var/log/caddy/agentapply.log`. Placeholder hostname is
  `agentapply.example.com`.
- `deploy/agentapply-backend.service` — systemd unit for the
  backend. Runs `uvicorn` under a dedicated `agentapply` user with
  `NoNewPrivileges`, `ProtectSystem=strict`, `ProtectHome=true`,
  `PrivateTmp=true`, `MemoryDenyWriteExecute=true`, and a
  `ReadWritePaths=` allow-list scoped to the backend dir.
  `EnvironmentFile=/srv/agentapply/.env`; restarts on failure.
  `--proxy-headers --forwarded-allow-ips=127.0.0.1` so Uvicorn
  trusts Caddy's X-Forwarded-* headers and nothing else.
- `deploy/README_DEPLOY.md` — end-to-end guide:
  1. Pre-flight checklist (domain, Anthropic key, Supabase
     migration applied, Cloudflare Zero Trust enabled).
  2. Provision VPS (Ubuntu 24.04), create non-root user, UFW
     (open only 22/80/443).
  3. Install Python 3.12 + Node 22 (via nvm).
  4. Clone the repo into `/srv/agentapply`.
  5. Backend venv + `pip install -r requirements.txt`.
  6. Frontend `npm ci && npm run build`.
  7. `.env` setup (chmod 600; full env-var checklist).
  8. Drop the systemd unit, `systemctl enable --now`, verify
     `curl 127.0.0.1:8000/api/health`.
  9. Install Caddy from the Cloudsmith repo, copy the Caddyfile,
     swap in the real domain, reload.
  10. DNS A record (proxied) + Cloudflare Access Application +
      Allow policy limited to the user's email.
  11. End-to-end smoke test.
  12. Update-after-push runbook (`git pull` → reinstall deps →
      restart backend).
  13. Operational notes (logs, secrets, backups, rollback, cost
      cap).

## Files added

```
deploy/Caddyfile
deploy/agentapply-backend.service
deploy/README_DEPLOY.md
progress/stage_7_summary.md
```

## Review findings

### Efficiency
- Static assets are gzipped/zstd-encoded and cached for a year
  (`/assets/*` is content-hashed so immutable caching is safe).
  `index.html` gets `Cache-Control: no-cache` so the shell is
  revalidated every navigation.
- Two Uvicorn workers (`--workers 2`) is plenty for a personal
  tool; anything higher is wasted memory on a 1 GB droplet.

### Security
- Auth gate is **Cloudflare Access at the edge**, per
  `PROJECT_CLAUDE.md`. Neither Caddy nor FastAPI sees
  unauthenticated traffic.
- The systemd unit uses the standard hardening set
  (`ProtectSystem=strict`, `ProtectHome=true`, `PrivateTmp=true`,
  `MemoryDenyWriteExecute=true`, `LockPersonality=true`,
  `RestrictSUIDSGID=true`, `RestrictRealtime=true`). This keeps
  blast radius minimal even if the backend is compromised.
- `.env` is `chmod 600` and loaded via `EnvironmentFile=` so it
  never appears in `ps` output.
- UFW limits exposed ports to SSH + 80/443. Uvicorn binds to
  `127.0.0.1` only, not `0.0.0.0`, so the backend can't be reached
  around Caddy.
- Baseline response headers: HSTS, nosniff, DENY framing,
  `strict-origin-when-cross-origin` referrer, and a
  `default-src 'self'` CSP.
- Frontend and backend logs deliberately exclude request bodies
  (already enforced in `llm.py` / route handlers; Caddy's default
  log format does not record bodies).
- `CORS_ORIGINS` is pinned to the production hostname in the
  guide, not the dev localhost.

### Consistency with PROJECT_CLAUDE.md
- "Deployment (later): DigitalOcean VPS + Caddy + systemd +
  Cloudflare Access" — all four present. ✓
- "Subdomain behind Cloudflare Access (auth gate)" — covered in
  the DNS + Access sections. ✓
- Local-first: **nothing was deployed**. The guide is the deploy;
  the user runs it later. ✓

## Smoke tests run

- `cd frontend && npm run build` → emits `dist/index.html` and
  `dist/assets/` with content-hashed CSS/JS bundles. These are the
  exact files Caddy's `file_server` serves in the provided
  Caddyfile.
- Backend route table and Python `-c 'from app.main import app'`
  checks continue to pass (no changes to app code in this stage).

## Verification the user can do

Without touching a VPS:

1. `cd frontend && npm run build && ls dist dist/assets` — the
   output layout matches what the Caddyfile expects (`dist/index.html`
   + `dist/assets/*`).
2. Read through `deploy/README_DEPLOY.md` and confirm every
   placeholder (domain, email, SSH host) has a matching
   `sed` / edit step.
3. Run `systemd-analyze verify deploy/agentapply-backend.service`
   on any Linux host with systemd; it should report no errors.
   (Not runnable on this Windows machine, so left for the user.)

## Known limitations / follow-ups

- No CI/CD pipeline yet. Deploys are manual (`git pull` + restart).
  A GitHub Actions job that builds the frontend and rsyncs it would
  be a nice v2.
- No log shipping. `journalctl` on the VPS is the only runtime
  log store. Acceptable for a personal tool.
- No Supabase migration automation — the SQL is run manually in the
  Supabase editor. Migration tooling is out of scope for v1.
