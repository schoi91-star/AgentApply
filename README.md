# AgentApply

AI-powered job application assistant. Upload your resume, paste a job description (JD), and get a quantified match score, gap analysis, and bullet-level rewrite suggestions — then export the tailored resume as DOCX or PDF.

Built as a portfolio project demonstrating multi-agent orchestration with the Anthropic Claude API applied to a real-world workflow.

> See [PROJECT_CLAUDE.md](./PROJECT_CLAUDE.md) for full design decisions and scope.

---

## Features

- **Resume parsing** — PDF or DOCX uploaded once, parsed into structured JSON. Every editable field has a stable ID and preserves its `original_text`.
- **JD analysis** — pasted JD text is parsed into structured requirements (no scraping).
- **Match scoring** — 5-dimension rubric (technical stack, seniority fit, domain, project similarity, soft requirements) with per-dimension justifications, totalling 0–100.
- **Bullet-level rewrites** — each suggestion is a card with original / suggested / rationale, plus accept / reject / edit. Every decision is persisted for audit and later prompt tuning.
- **Export** — final tailored resume rendered to DOCX (python-docx) and PDF (reportlab, pure-Python — no Windows GTK dependency).

## Architecture

Four agents orchestrated by FastAPI:

1. **Resume Parser** — PDF/DOCX → resume JSON (Haiku 4.5)
2. **JD Analyzer** — JD text → structured requirements (Sonnet 4.6)
3. **Match Scorer** — resume JSON + JD → scored rubric (Sonnet 4.6)
4. **Rewrite Agent** — gaps + bullets → rewrite suggestions with rationale (Opus 4.7)

State is persisted in a single local SQLite file (`data/agentapply.db`, WAL journaling, FK enforced) — chosen over a hosted DB because this is a single-user local tool.

## Tech stack

| Layer | Choice |
|---|---|
| Backend | Python 3.11+, FastAPI, Uvicorn |
| Frontend | React 18, TypeScript, Vite, Tailwind CSS |
| Database | SQLite (file-based, auto-created on first run) |
| LLM | Anthropic Claude (Sonnet 4.6 / Opus 4.7 / Haiku 4.5) |
| Parsing | pdfplumber (PDF), python-docx (DOCX) |
| Export | python-docx (DOCX), reportlab (PDF) |
| Diff UI | react-diff-viewer-continued |

## Requirements

- Python 3.11 or newer
- Node.js 18 or newer
- An Anthropic API key

## Quick start (local dev)

Clone, then run the backend and frontend in two shells.

### 1. Configure environment

```bash
cp .env.example .env
# Open .env and set ANTHROPIC_API_KEY
```

### 2. Backend

```bash
cd backend
python -m venv .venv
. .venv/Scripts/activate     # Windows (Git Bash / PowerShell: .venv\Scripts\Activate.ps1)
# source .venv/bin/activate  # macOS/Linux
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

The SQLite file is created automatically at `data/agentapply.db` on first run.

### 3. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. The home page shows backend health.

## Project layout

```
.
├── backend/
│   ├── app/
│   │   ├── agents/      # 4 agents: parser, jd, scorer, rewrite
│   │   ├── routes/      # FastAPI route handlers
│   │   ├── schemas/     # Pydantic models (resume, jd, match, rewrite)
│   │   ├── services/    # PDF/DOCX parse + export, file validation, merge
│   │   ├── db.py        # SQLite schema + connection
│   │   ├── llm.py       # Anthropic client wrapper
│   │   └── main.py      # FastAPI app entry point
│   ├── tests/
│   └── requirements.txt
├── frontend/
│   ├── src/             # React + TypeScript app
│   └── package.json
├── schemas/             # Resume JSON schema reference
├── deploy/              # Caddy + systemd templates (local, not deployed)
├── progress/            # Stage-by-stage build notes
├── PROJECT_CLAUDE.md    # Source of truth for scope and design
├── .env.example
└── README.md
```

## Security notes

- `.env` is git-ignored from day one; only `.env.example` is committed.
- API keys live only in `.env`, never in code or logs.
- Uploaded files are validated for type and size before parsing (`MAX_UPLOAD_MB`, default 5 MB).
- No public write endpoints; intended for single-user local use (or behind an auth gate when deployed).

## Status

v1 MVP — all 7 stages complete (foundation → parser → JD analyzer → scorer → rewrite → export → deployment templates). See `progress/` for per-stage notes.

## License

No license file yet — all rights reserved by default. Add a license before reuse.
