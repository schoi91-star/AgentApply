# AgentApply — VPS deploy guide

> **Status:** This directory contains templates only. No deploy is
> performed automatically. Follow the steps below on a fresh VPS when
> you're ready.

Target stack:

- **VPS:** DigitalOcean droplet (1 vCPU / 1 GB is enough for personal use).
- **OS:** Ubuntu 24.04 LTS (commands below assume Ubuntu; minor tweaks for
  Debian).
- **Reverse proxy / TLS:** Caddy (auto HTTPS via Let's Encrypt).
- **Process manager:** systemd.
- **Auth gate:** Cloudflare Access (Zero Trust).
- **DB:** Supabase (hosted — no DB on the VPS).

## 0. Pre-flight checklist

Collect these before you start:

- [ ] A real domain you control (the example below uses
      `agentapply.example.com`).
- [ ] A real Anthropic API key with spend cap configured.
- [ ] A Supabase project with the `0001_initial.sql` migration already
      applied (Supabase SQL editor → run it once).
      `SUPABASE_URL` + service-role or anon key on hand.
- [ ] A Cloudflare account with the domain's DNS managed there.
- [ ] Zero Trust (Access) enabled on that Cloudflare account.

## 1. Provision the VPS

```bash
ssh root@your.vps.ip
adduser agentapply
usermod -aG sudo agentapply
# from here on, work as the non-root user:
ssh agentapply@your.vps.ip
```

Basic packages:

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y python3.12 python3.12-venv python3-pip git curl ufw
# Node (for the frontend build). nvm keeps it simple.
curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.1/install.sh | bash
. ~/.nvm/nvm.sh
nvm install 22 && nvm use 22
# Firewall: only SSH and HTTPS need to be exposed.
sudo ufw allow OpenSSH
sudo ufw allow 80,443/tcp
sudo ufw enable
```

## 2. Clone the repo

```bash
sudo mkdir -p /srv/agentapply
sudo chown -R agentapply:agentapply /srv/agentapply
cd /srv/agentapply
git clone https://github.com/<you>/AgentApply.git .
```

## 3. Backend: venv + deps

```bash
cd /srv/agentapply/backend
python3.12 -m venv .venv
. .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
deactivate
```

## 4. Frontend: build static assets

```bash
cd /srv/agentapply/frontend
npm ci
npm run build
# dist/ now contains index.html + assets/ — that's what Caddy will serve.
```

## 5. Environment file

Copy the repo's `.env.example` and fill in real values:

```bash
cp /srv/agentapply/.env.example /srv/agentapply/.env
chmod 600 /srv/agentapply/.env
```

Required keys (see the example for the full list and defaults):

- `ANTHROPIC_API_KEY`
- `SUPABASE_URL`, `SUPABASE_KEY`
- `CLAUDE_MODEL_DEFAULT`, `CLAUDE_MODEL_HEAVY`, `CLAUDE_MODEL_LIGHT`
  (keep defaults unless you want to override)
- `BACKEND_HOST=127.0.0.1`, `BACKEND_PORT=8000`
- `CORS_ORIGINS=https://agentapply.example.com`
  (only the hostname the frontend loads from)
- `MAX_UPLOAD_MB=5`
- `LOG_LEVEL=INFO`

## 6. systemd unit

```bash
sudo cp /srv/agentapply/deploy/agentapply-backend.service \
        /etc/systemd/system/agentapply-backend.service
sudo systemctl daemon-reload
sudo systemctl enable --now agentapply-backend.service
# Follow logs:
sudo journalctl -u agentapply-backend -f
# Smoke test:
curl -sf http://127.0.0.1:8000/api/health
```

If the service fails to start, the most common causes are:
- `.env` typos (the `anthropic_configured` / `supabase_configured` flags in
  `/api/health` will be `false`).
- The venv path in the unit file doesn't exist. Edit the unit's
  `ExecStart=` line and re-run `systemctl daemon-reload`.

## 7. Caddy

```bash
sudo apt install -y debian-keyring debian-archive-keyring apt-transport-https curl
curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' \
  | sudo gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' \
  | sudo tee /etc/apt/sources.list.d/caddy-stable.list
sudo apt update && sudo apt install -y caddy

sudo cp /srv/agentapply/deploy/Caddyfile /etc/caddy/Caddyfile
# Edit the domain name:
sudo sed -i 's/agentapply\.example\.com/agentapply.your-real-domain.com/' \
        /etc/caddy/Caddyfile
sudo systemctl reload caddy
sudo journalctl -u caddy -f
```

Caddy will fetch a Let's Encrypt certificate automatically. Confirm:

```bash
curl -sI https://agentapply.your-real-domain.com/api/health
```

## 8. DNS and Cloudflare Access

1. In your Cloudflare DNS, create an **A record** for
   `agentapply.your-real-domain.com` pointing to the VPS IP,
   proxied (orange cloud).
2. In **Zero Trust → Access → Applications**, click *Add an application*:
   - Type: **Self-hosted**.
   - Application domain: `agentapply.your-real-domain.com`.
   - Session duration: pick what you're comfortable with (24h is a reasonable
     default for a personal tool).
3. Add an **Access policy**:
   - Action: *Allow*
   - Include: *Emails* → `your-personal-email@example.com`
     (and any other accounts you want to grant).
4. Save. Anyone hitting the hostname will now be redirected to Cloudflare's
   auth page; Caddy and FastAPI never see unauthenticated traffic.

## 9. Verify end-to-end

- `https://agentapply.your-real-domain.com` → redirected to Cloudflare Access
  login → after you auth with Google/GitHub/email OTP, the SPA loads.
- Home page shows `Anthropic configured: true` and
  `Supabase configured: true` in green.
- Upload a resume, paste a JD, score a match, accept/edit rewrites, export
  a PDF and a DOCX.

## 10. Updating after a push

```bash
cd /srv/agentapply
git pull
cd backend && . .venv/bin/activate && pip install -r requirements.txt && deactivate
cd ../frontend && npm ci && npm run build
sudo systemctl restart agentapply-backend
# Caddy auto-reloads when you change the Caddyfile; static files are picked up
# on the next request, no reload needed.
```

## Operational notes

- **Logs:** journalctl for the backend, `/var/log/caddy/agentapply.log` for
  the reverse proxy. Neither logs request bodies, so resumes and JDs do not
  hit disk outside Supabase.
- **Secrets:** `/srv/agentapply/.env` is `chmod 600` and owned by the
  `agentapply` user. Do not commit it.
- **Backups:** Supabase manages its own backups. The VPS is stateless —
  you can rebuild it from this repo + `.env` at any time.
- **Rollback:** `git checkout <previous-tag>` and re-run step 10.
- **Cost cap:** set an Anthropic monthly spend cap in the Anthropic console
  before going public.
