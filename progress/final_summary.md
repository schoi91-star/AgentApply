# AgentApply v1 — Final summary

All seven stages are complete, committed, and each has its own
per-stage write-up in `progress/stage_N_summary.md`.

## Stages

| # | Stage | Status | Summary file |
|---|---|---|---|
| 1 | Foundation | ✅ | `progress/stage_1_summary.md` |
| 2 | Resume Parser | ✅ | `progress/stage_2_summary.md` |
| 3 | JD Analyzer | ✅ | `progress/stage_3_summary.md` |
| 4 | Match Scorer | ✅ | `progress/stage_4_summary.md` |
| 5 | Rewrite Agent | ✅ | `progress/stage_5_summary.md` |
| 6 | Export DOCX/PDF | ✅ | `progress/stage_6_summary.md` |
| 7 | Deployment prep (local only) | ✅ | `progress/stage_7_summary.md` |

## What you can actually do

- Upload a resume (PDF or DOCX, ≤5 MB). Server validates magic bytes
  **and** content-type, extracts text, and uses Claude Sonnet 4.6 to
  produce a structured JSON that follows the v1.0 schema. Every
  editable text block gets a stable ID (`exp_001_b1`, `proj_001_b2`,
  `summary_001`, …) and an `original_text` preserved on first parse.
- Edit the parsed JSON in-browser and save. `updated_at` is refreshed;
  `original_text` is never overwritten.
- Paste a job description; get it broken down into `required_skills`,
  `preferred_skills`, `responsibilities`, `seniority_level`,
  `domain_tags`, `keywords_for_ats`, plus optional `company_name` /
  `role_title`.
- Score the resume against that JD on the fixed rubric
  **Tech 30 / Seniority 20 / Domain 20 / ProjectSim 20 / Soft 10**
  (sum-to-100 enforced at import). Weights are applied in Python so
  the total is authoritative; the LLM can't invent bullet IDs — the
  server filters them against the resume.
- Generate bullet-level rewrite suggestions aimed at the weak
  dimensions. Each suggestion comes with an impact tag (high / medium
  / low) and a rationale pointing at which JD requirements it targets.
- Accept / Reject / Edit each suggestion in a card-stack UI with an
  inline unified diff (`react-diff-viewer-continued`). Every decision
  is persisted — pending, accepted, rejected, and edited are tracked
  along with `decided_at`. Regenerating rewrites preserves prior
  decisions.
- Export a tailored resume as DOCX or PDF. Accepted/edited rewrites
  replace the bullet text; rejected/pending bullets fall back to the
  original. Clean single-column ATS-readable layout.
- Deploy later from `deploy/`:  systemd unit for the backend, Caddy
  config for TLS + static serving, step-by-step VPS/Cloudflare Access
  guide in `deploy/README_DEPLOY.md`.

## Totals

- 64 source files across backend / frontend / schema / deploy,
  excluding vendor dirs (`node_modules/`, `.venv/`, `dist/`, `.git/`).
- 5,838 lines total across those files (includes the committed
  progress notes and SQL migration).

## Repo layout

```
AgentApply/
├── PROJECT_CLAUDE.md
├── README.md
├── .env.example               # .env is local-only, gitignored
├── .gitignore
├── schemas/
│   └── resume.json            # documented v1.0 sample
├── backend/
│   ├── requirements.txt
│   ├── migrations/0001_initial.sql
│   ├── app/
│   │   ├── main.py            # FastAPI entry + CORS + auto-mount
│   │   ├── config.py          # env-backed settings
│   │   ├── logging_setup.py
│   │   ├── db.py              # Supabase client (lazy)
│   │   ├── llm.py             # Anthropic wrapper, call_json retry
│   │   ├── agents/
│   │   │   ├── resume_parser.py
│   │   │   ├── jd_analyzer.py
│   │   │   ├── match_scorer.py
│   │   │   └── rewrite.py
│   │   ├── routes/
│   │   │   ├── resume.py
│   │   │   ├── jd.py
│   │   │   ├── match.py
│   │   │   ├── rewrite.py
│   │   │   └── export.py
│   │   ├── schemas/           # Pydantic models
│   │   │   ├── resume.py jd.py match.py rewrite.py
│   │   └── services/
│   │       ├── file_validation.py
│   │       ├── pdf_parser.py  docx_parser.py
│   │       ├── docx_export.py pdf_export.py
│   │       └── resume_merge.py
│   └── tests/fixtures/
│       ├── generate_sample.py
│       └── sample_resume.pdf
├── frontend/
│   ├── package.json vite.config.ts tsconfig.json
│   ├── tailwind.config.js postcss.config.js
│   ├── index.html
│   └── src/
│       ├── main.tsx App.tsx index.css
│       ├── lib/{api,types}.ts
│       ├── pages/{Home,Upload,JobMatch,Review}.tsx
│       └── components/
│           ├── ResumeUpload.tsx ResumeEditor.tsx
│           ├── JDInput.tsx     JDAnalysis.tsx
│           ├── MatchScoreCard.tsx
│           └── RewriteCard.tsx
├── deploy/
│   ├── Caddyfile
│   ├── agentapply-backend.service
│   └── README_DEPLOY.md
└── progress/
    ├── stage_1_summary.md … stage_7_summary.md
    └── final_summary.md (this file)
```

## Manual test walkthrough (end-to-end)

Prereqs:

- Real `ANTHROPIC_API_KEY` and `SUPABASE_URL` / `SUPABASE_KEY` in
  `.env`.
- The migration `backend/migrations/0001_initial.sql` applied in
  your Supabase project.

Steps:

1. **Backend:**
   ```bash
   cd backend
   . .venv/Scripts/activate       # Windows (Git Bash)
   uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
   ```
2. **Frontend (another shell):**
   ```bash
   cd frontend
   npm install        # first run only
   npm run dev
   ```
3. Open http://localhost:5173.  Home should show
   `status: ok`, `Anthropic configured: true` (green), and
   `Supabase configured: true` (green).
4. Navigate to **Upload Resume**. Drag in
   `backend/tests/fixtures/sample_resume.pdf` (or your own PDF/DOCX
   ≤ 5 MB). Wait 5–20 s for the parse. Verify the confidence badge
   and the parsed JSON. Edit any bullet, click Save.
5. Navigate to **Match**. The Resume card at the top should show
   the name + source filename. Paste a real JD into the textarea,
   click **Analyze** — the structured panel appears (required /
   preferred chips, responsibilities list, ATS keywords).
6. Click **Score match**. A match card appears with a headline
   score (0–100), five dimension bars, justifications, and lists of
   contributing bullet IDs.
7. Click **Go to rewrites**. On `/review`, click **Generate
   rewrites**. After 10–25 s a list of cards appears, each pending.
8. Expand any card to see the diff, rationale, and impact.
   - Accept one → pill turns emerald.
   - Reject another → pill turns rose.
   - Edit a third → textarea, tweak, Save edit → pill turns indigo.
   Counter at the top updates: `3 of N reviewed`.
9. Click **regenerate pending** — decided cards stay; new pending
   suggestions appear below.
10. Click **Download DOCX** and **Download PDF**. Both files
    download with a sanitized `<Name>_tailored.<ext>` filename.
    Open them: accepted/edited text replaces the corresponding
    bullets; rejected/pending bullets read the original text.
    Sections are single-column, standard fonts, no tables or images
    — ATS-safe.
11. Reload each page — state is restored from Supabase via the
    localStorage `LAST_*_KEY` pointers. `/match` shows the
    MatchScoreCard; `/review` shows every rewrite with its current
    status.

## Known limitations / follow-ups

- **Scanned PDFs fail extraction.** The min-text length check
  returns a helpful 400. OCR is out of scope for v1.
- **No auth yet.** Stage 7's deploy bundle uses Cloudflare Access
  as the auth gate; locally the app runs without auth.
- **Re-scoring writes a new row per call.** That's deliberate for
  history, but a "latest-only" view is a nice-to-have.
- **Rewrite regeneration doesn't consider prior rejections.** The
  LLM may resuggest edits the user has already rejected. Would be
  a v2 addition.
- **PDF layout is minimal.** ATS-first, not design-portfolio. An
  optional theme toggle could live in v2.
- **No CI/CD yet.** Deploys are manual per `deploy/README_DEPLOY.md`.
- **No Supabase migration automation.** SQL is run once by hand in
  the Supabase editor. Fine for a personal tool.
- **Windows dev note:** switched from `weasyprint` to `reportlab`
  (pure Python, no GTK3 runtime needed). `PROJECT_CLAUDE.md` was
  updated accordingly.

## Commit history

```
stage 1: foundation complete
stage 2: resume parser complete
stage 3: jd analyzer complete
stage 4: match scorer complete
stage 5: rewrite agent complete
stage 6: export DOCX/PDF complete
stage 7: deployment prep (local-only templates and guide)
```
