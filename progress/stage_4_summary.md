# Stage 4 — Match Scorer (complete)

## What was built

### Backend

- `app/schemas/match.py` — `DIMENSIONS` tuple list drives the rubric:
  `technical_stack` 30, `seniority_fit` 20, `domain_relevance` 20,
  `project_similarity` 20, `soft_requirements` 10. A module-level
  `assert` enforces the sum == 100. `DimensionScore`, `MatchBreakdown`,
  `MatchRecord` Pydantic models.
- `app/agents/match_scorer.py` — Sonnet 4.6 agent. The system prompt
  lists the rubric, asks for per-dimension `raw_score` in [0, 1] +
  justification + `contributing_bullet_ids`. **Weighting is done in
  Python**, not left to the LLM, so the total is authoritative and
  consistent. Server-side post-processing also:
  - Fills missing dimensions with 0 (never silently drop).
  - Clamps `raw_score` to [0, 1].
  - Filters `contributing_bullet_ids` against the actual bullet/section
    IDs present in the resume — the LLM cannot make up IDs.
  - Rounds weighted scores to 2 dp; total clamped to [0, 100].
- `app/routes/match.py` — `POST /api/match {resume_id, jd_id}` (loads
  both from Supabase, runs scorer, persists), `GET /api/match/{id}`.
  Returns 404 on missing resume/JD, 503 on missing DB, passes LLM
  errors through as 500 from the agent (via call_json).

### Frontend

- Types extended: `DimensionScore`, `MatchRecord`.
- `components/MatchScoreCard.tsx` — prominent headline score
  (green ≥80, amber ≥60, else red), per-dimension bars with
  `weighted / max_points`, 1–2 sentence justification underneath,
  and a compact row of contributing bullet-id chips.
- `pages/JobMatch.tsx` — orchestrates the full Stage 1–4 flow:
  - Loads last resume + JD + match from localStorage on mount.
  - Invalidates a stale match if resume or JD changes.
  - Shows a "Score match" CTA once both are loaded; the button
    disables while scoring.
  - After scoring, renders `MatchScoreCard` plus a "Generate rewrites"
    section with a re-score link and a "Go to rewrites" button
    (navigates to `/review` — Stage 5 will wire the other end).

## Files added/modified

```
backend/app/schemas/match.py            (new)
backend/app/agents/match_scorer.py      (new)
backend/app/routes/match.py             (new)

frontend/src/lib/types.ts               (extended)
frontend/src/components/MatchScoreCard.tsx  (new)
frontend/src/pages/JobMatch.tsx         (expanded from Stage 3)

progress/stage_4_summary.md             (this)
```

## Review findings

### Efficiency
- Single LLM call per `/api/match` POST.
- Resume + JD loaded in two indexed PK lookups.
- Weight math + clamping + id filtering all in Python (O(bullets)
  one-time; a single set lookup per id).
- Match list endpoint deliberately omitted to avoid an unbounded
  select; only GET by id is exposed.

### Security
- Request body is two UUID strings — validated by the downstream
  `_load_resume` / `_load_jd`, which 404 cleanly if missing.
- LLM cannot smuggle arbitrary bullet IDs into the record:
  `_filter_bullet_ids` drops anything not in the resume's actual id
  set.
- LLM cannot inflate scores: raw_score is clamped to [0, 1] and
  weights are re-applied server-side regardless of what the model
  returns. The model never sees or emits a total.
- No logging of resume/JD contents — only score + dim summary.

### Consistency with PROJECT_CLAUDE.md
- All five dimensions exactly as documented (names, points, sum to
  100). ✓
- Each dimension has raw_score, weighted_score, justification, and
  contributing bullet IDs. ✓
- Match is persisted; GET endpoint returns full breakdown. ✓
- Frontend shows headline score prominently with dimension bars +
  justifications, plus a "Generate rewrites" CTA. ✓

## Smoke tests run

- `python -c 'from app.main import app'` prints the expected route
  table including `POST /api/match` and `GET /api/match/{match_id}`.
- `npm run typecheck` and `npm run build` both pass.
- The module-level `assert sum(...) == 100` passed on import.

(End-to-end with real creds requires Anthropic + Supabase + an
uploaded resume + a pasted JD. Steps below.)

## How to manually test

1. With real `.env`, migration applied, at least one resume uploaded
   (Stage 2) and one JD analyzed (Stage 3).
2. Go to http://localhost:5173/match.
3. Both "Resume" and JD analysis panels should appear pre-populated.
4. Click "Score match". After ~5–15 s the MatchScoreCard appears.
5. Verify:
   - Headline score is between 0 and 100.
   - The five dimensions render in order with weighted_score ≤ the
     max_points shown (e.g. 24 / 30 for technical_stack).
   - Justifications are 1–2 sentences.
   - Any bullet-id chips shown actually exist in the uploaded resume.
6. Reload the page — the score is fetched back via `LAST_MATCH_KEY`.
7. Click "change" to replace the resume (or "paste a different JD")
   — the old MatchScoreCard disappears immediately because the match
   is now stale.
8. Click "re-score" to recompute; click "Go to rewrites" to navigate
   to `/review` (Stage 5 will render content there).

## Known limitations

- Re-scoring creates a new `matches` row each time. That's deliberate
  (historical scoring is useful later) but you may want a
  "latest-only" view in v2.
