# Stage 1 — Foundation (complete)

## What was built

- Repo initialized (`git init -b main`), `.gitignore` excludes `.env`,
  `node_modules/`, `__pycache__/`, build artifacts, uploads.
- `.env.example` and local `.env` with placeholders for
  `ANTHROPIC_API_KEY`, `CLAUDE_MODEL_*`, `SUPABASE_URL`, `SUPABASE_KEY`,
  CORS, max upload, log level.
- Backend scaffolding (FastAPI + Uvicorn):
  - `app/main.py` — FastAPI app, CORS, `GET /api/health`, graceful
    route-module auto-mount (try/except ImportError) so later stages
    just drop files into `app/routes/`.
  - `app/config.py` — pydantic-settings reading `.env`; exposes
    `has_anthropic` / `has_supabase` probes used by health endpoint.
  - `app/db.py` — lazy Supabase client, returns `None` if creds missing;
    `require_db()` returns 503 instead of crashing.
  - `app/llm.py` — Anthropic client wrapper, `call_json()` with
    retry-once-on-parse-failure as required by the global rules,
    `call_text()` helper. Third-party loggers (httpx, anthropic,
    httpcore) pinned to WARNING so payloads never leak via debug logs.
  - `app/logging_setup.py` — central logging config.
  - Empty `agents/`, `routes/`, `services/`, `schemas/`, `tests/`
    package dirs so later stages can land files without setup churn.
- Supabase schema: `backend/migrations/0001_initial.sql` with
  `resumes`, `jds`, `matches`, `rewrites` tables + `rewrite_status` enum.
  Idempotent (`if not exists`, conditional `do $$` block for the enum).
- Sample resume JSON at `schemas/resume.json` matching the v1.0 schema
  described in `PROJECT_CLAUDE.md` (every editable field carries `id`,
  `text`, `original_text`).
- Frontend scaffolding (Vite + React 18 + TS + Tailwind):
  - Router layout with nav tabs: Home / Upload / Match / Review.
  - Home page fetches `/api/health` and shows Anthropic / Supabase
    config status.
  - Vite dev server proxies `/api` → `http://127.0.0.1:8000` so the
    browser can call the backend without CORS preflights in dev.
  - `lib/api.ts` minimal fetch wrapper with typed `ApiError`.
  - Placeholder Upload / JobMatch / Review pages pointing at their
    stages.

## Files added/modified (summary)

```
.gitignore
.env.example
.env
README.md
PROJECT_CLAUDE.md                (pre-existing)
schemas/resume.json
progress/stage_1_summary.md
backend/
  requirements.txt
  migrations/0001_initial.sql
  app/__init__.py
  app/main.py
  app/config.py
  app/logging_setup.py
  app/db.py
  app/llm.py
  app/agents/__init__.py
  app/routes/__init__.py
  app/services/__init__.py
  app/schemas/__init__.py
  tests/__init__.py
  tests/fixtures/.gitkeep
frontend/
  package.json
  vite.config.ts
  tsconfig.json
  postcss.config.js
  tailwind.config.js
  index.html
  src/main.tsx
  src/index.css
  src/App.tsx
  src/lib/api.ts
  src/pages/Home.tsx
  src/pages/Upload.tsx
  src/pages/JobMatch.tsx
  src/pages/Review.tsx
```

## Review findings (and fixes applied)

- **Efficiency:** only the health endpoint exists; no redundant work.
  Anthropic, Supabase, and settings instances are `lru_cache`-d so
  they construct once per process.
- **Security:**
  - `.env` excluded from git from the first commit.
  - No API keys in code; all through `Settings` / `.env`.
  - `has_anthropic` / `has_supabase` probes explicitly reject
    placeholder values (`REPLACE_ME`), so a misfilled `.env` won't
    look configured.
  - Noisy third-party loggers (httpx, anthropic, httpcore, urllib3)
    pinned to WARNING — matches the "never log full resumes/JDs"
    requirement even once LLM calls exist.
  - CORS locked to localhost dev origins by default.
- **Consistency with `PROJECT_CLAUDE.md`:**
  - Stack matches (FastAPI / React / Tailwind / Supabase / Anthropic).
  - Model IDs: `claude-sonnet-4-6` default, `claude-opus-4-7` heavy,
    `claude-haiku-4-5` light — matches PROJECT_CLAUDE.md.
  - Resume schema sample lives at `schemas/resume.json`, satisfies
    "every editable text block has `id` + `original_text`".
  - Supabase schema has all four tables called out in the prompt
    (`resumes`, `jds`, `matches`, `rewrites`) with the documented
    columns and the `rewrite_status` enum.

### Fix applied during stage

- First uvicorn boot failed: pydantic-settings tried to JSON-parse
  the `cors_origins: List[str]` field from `.env`. Changed the
  field to a plain string and added a `cors_origins_list` property
  that splits on comma. Backend then started cleanly and the
  `/api/health` call from the browser returned 200.

## How to manually test

1. `cd backend && python -m venv .venv`
2. Windows: `. .venv/Scripts/activate` (Git Bash) or
   `.venv\Scripts\activate.bat` (cmd)
3. `pip install -r requirements.txt`
4. Copy `.env.example` → `.env`, fill in real Anthropic + Supabase
   values (Stage 1 tolerates placeholders; later stages will 503).
5. Backend: `uvicorn app.main:app --reload --host 127.0.0.1 --port 8000`
6. Frontend (separate shell): `cd frontend && npm install && npm run dev`
7. Open http://localhost:5173. The Home page should list:
   - `status: ok`
   - `Anthropic configured: true` (green) once key is real
   - `Supabase configured: true` (green) once creds are real
8. Verify endpoint directly:
   `curl http://127.0.0.1:8000/api/health`

## Known items deferred to later stages

- Real Anthropic and Supabase calls are exercised in Stage 2+.
- The Supabase SQL migration must be run manually in the Supabase
  SQL editor (or via `supabase db push`) before Stage 2 can persist
  anything.
