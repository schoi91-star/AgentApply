# AgentApply

AI-powered job application assistant. See [PROJECT_CLAUDE.md](./PROJECT_CLAUDE.md) for scope and design.

Full README will be written in a later stage.

## Quick start (local dev)

```bash
# Backend
cd backend
python -m venv .venv
. .venv/Scripts/activate     # Windows (Git Bash)
# source .venv/bin/activate  # macOS/Linux
pip install -r requirements.txt
cp ../.env.example ../.env   # then fill in real values
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

```bash
# Frontend (separate shell)
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. The home page shows backend health.
