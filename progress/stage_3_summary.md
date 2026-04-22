# Stage 3 — JD Analyzer (complete)

## What was built

### Backend

- `app/schemas/jd.py` — `JDStructured` Pydantic model matching the
  required output: `company_name`, `role_title`, `seniority_level`,
  `required_skills`, `preferred_skills`, `responsibilities`,
  `domain_tags`, `keywords_for_ats`.
- `app/agents/jd_analyzer.py` — Sonnet 4.6 agent that extracts the
  structured JD. System prompt is explicit about deduping across
  lists (each item appears in at most one), using the JD's own
  phrasing, never inventing a company/title, and returning ONLY
  valid JSON.
- `app/routes/jd.py` — `POST /api/jd` (body: `{text}`), `GET /api/jd/{id}`,
  `GET /api/jd` (list recent). 64 KB cap on raw JD text; 10-char
  minimum enforced by Pydantic `Field(min_length=10)`.

### Frontend

- Types extended (`lib/types.ts`): `JDRecord`, `JDStructured`,
  `JDSummary`; `LAST_JD_KEY` and `LAST_MATCH_KEY` constants.
- `components/JDInput.tsx` — textarea with a live char counter
  against the 60 KB soft client-side cap, "Analyze" button, and a
  busy hint ("3–10 seconds").
- `components/JDAnalysis.tsx` — structured result panel:
  - Role title + company header
  - Seniority chip
  - Required / Preferred skill chips (color-differentiated)
  - Responsibilities list
  - Domain tags + ATS keywords side-by-side on wide screens
- `pages/JobMatch.tsx` — fully wired JD flow:
  - Shows the previously uploaded resume's name/source (from
    `LAST_RESUME_KEY`), with a link to Upload if missing.
  - Auto-loads the last analyzed JD from `LAST_JD_KEY`.
  - Paste → Analyze → view; "paste a different JD" clears state.
  - A dashed "Next: Stage 4" placeholder block reserves space for
    the Match Scorer UI.

## Files added/modified

```
backend/app/schemas/jd.py           (new)
backend/app/agents/jd_analyzer.py   (new)
backend/app/routes/jd.py            (new)

frontend/src/lib/types.ts           (extended)
frontend/src/components/JDInput.tsx        (new)
frontend/src/components/JDAnalysis.tsx     (new)
frontend/src/pages/JobMatch.tsx     (replaced placeholder)

progress/stage_3_summary.md         (this)
```

## Review findings

### Efficiency
- One LLM call per `/api/jd` POST. No redundant DB reads.
- List endpoint selects only the columns it renders.

### Security
- Input bounds: `min_length=10` + server-side `_MAX_RAW_LEN = 64 KB`.
  Client uses a 60 KB soft cap on the textarea to reject paste-bombs
  before the round trip.
- JD text passes through Pydantic before it's sent to the LLM.
- Log line includes counts only, never the JD text.
- No URL scraping path — the endpoint accepts text only, matching the
  "paste only" design decision.

### Consistency with PROJECT_CLAUDE.md
- JD is pasted text, no scraping. ✓
- Output fields match the build prompt's required set exactly. ✓
- Sonnet 4.6 used (via shared `llm.call_json`). ✓

## Smoke tests run

```
POST /api/jd body={"text":"hi"}            → 422 (min_length)
POST /api/jd body={"text":<valid>}         → 503 "LLM not configured" (expected without key)
GET  /api/jd/<any>                         → 503 "Database not configured"
```

Frontend `npm run typecheck` and `npm run build` both pass.

## How to manually test

1. With real `.env` credentials and the migration applied, go to
   http://localhost:5173/match.
2. Resume card at the top should show the resume you uploaded in
   Stage 2.
3. Paste a real JD into the textarea. Click Analyze.
4. After 3–10 s you should see the structured panel: required /
   preferred chips, responsibilities list, ATS keywords, domain
   tags, seniority chip (if inferable).
5. Reload the page — the analysis is reloaded from the server
   (localStorage keeps the JD ID).
6. Click "paste a different JD" to clear and start over.
