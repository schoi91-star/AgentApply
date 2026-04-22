# Stage 5 — Rewrite Agent (complete)

## What was built

### Backend

- `app/schemas/rewrite.py` — Literal-typed `RewriteStatus`
  (`pending|accepted|rejected|edited`) and `RewriteImpact`
  (`high|medium|low`); request/response models for generate + patch.
- `app/agents/rewrite.py` — Sonnet 4.6 agent. The prompt:
  - Returns `{suggestions: [...]}` with `bullet_id`, `suggested_text`,
    `rationale` (references JD requirement / ATS keyword / weak
    dimension by name), and `impact`.
  - Forbids new bullet IDs, forbids fabricated metrics/companies/dates.
  - Tells the model to focus on 3–8 high-leverage bullets tied to the
    weak dimensions, and that returning fewer (or zero) suggestions
    is OK if the resume already fits.
  Server-side post-processing:
  - Filters to bullet IDs that actually exist in `experience[].bullets[]`
    or `projects[].bullets[]` (via `_flatten_bullets`).
  - Dedupes by bullet_id (first suggestion per bullet wins).
  - Drops no-op suggestions where `suggested_text == original_text`.
  - Normalizes `impact` to the allowed set (`medium` if unknown).
- `app/routes/rewrite.py`:
  - `POST /api/rewrite/generate {match_id}` — loads match + resume +
    JD, **deletes prior pending rewrites for this match** (decided
    ones are preserved as history), runs the agent, inserts one row
    per suggestion with `original_text` copied authoritatively from
    the resume JSON (not the LLM echo).
  - `GET /api/rewrite/by-match/{match_id}` — ordered by created_at,
    all statuses.
  - `PATCH /api/rewrite/{id} {status, final_text?}`:
    - `accepted` → server copies `suggested_text` to `final_text`.
    - `edited`   → requires non-empty `final_text`.
    - `rejected` → clears `final_text`.
    - `pending`  → clears `final_text` and `decided_at`.
    - Stamps `decided_at` (UTC ISO) on any non-pending status.

### Frontend

- Types extended: `RewriteStatus`, `RewriteImpact`, `RewriteRecord`.
- `components/RewriteCard.tsx` — one collapsible card per rewrite:
  - Collapsed header: bullet id chip, status pill (colored),
    impact badge, 2-line truncated original text, expand/collapse
    toggle.
  - Expanded: rationale, diff view via `react-diff-viewer-continued`
    (unified mode), Accept / Reject / Edit actions.
  - Edit mode: inline textarea pre-filled with the current suggested
    (or previously edited) text; Save button disables when empty or
    equal to original; Cancel reverts.
  - Pills change color with status (accepted = emerald, edited =
    indigo, rejected = rose, pending = slate). A "reset to pending"
    link lets the user undo a decision.
- `pages/Review.tsx`:
  - Reads `LAST_MATCH_KEY`. If missing, renders a helpful empty
    state linking to `/match`.
  - Loads rewrites for the match. If zero, shows a "Generate
    rewrites" CTA with a 10–25 s busy hint.
  - Shows a "N of M reviewed" progress counter in the header.
  - "regenerate pending" link runs generation again; decided
    rewrites are preserved, new pending ones appear.
  - A dashed Stage-6 placeholder reserves space for the export
    buttons.

## Files added/modified

```
backend/app/schemas/rewrite.py       (new)
backend/app/agents/rewrite.py        (new)
backend/app/routes/rewrite.py        (new)

frontend/src/lib/types.ts            (extended)
frontend/src/components/RewriteCard.tsx  (new)
frontend/src/pages/Review.tsx        (replaced placeholder)

progress/stage_5_summary.md          (this)
```

## Review findings

### Efficiency
- One LLM call per generate (or per regenerate). Uses
  `call_json`'s retry-once-on-parse-failure path.
- Regenerate first deletes only `status=pending` rows for this
  match, so decided rewrites aren't duplicated or lost.
- Per-decision PATCHes are single-row updates keyed by PK.
- Frontend RewriteCard only re-renders the card being mutated —
  `handleUpdate` in Review maps over rewrites but React reconciles
  by key.

### Security
- LLM cannot invent bullet IDs — server filters against the
  resume's actual id set.
- Original text is copied from the resume JSON server-side,
  preventing the LLM from smuggling altered "original" text.
- Status is a Pydantic `Literal`; arbitrary strings are rejected.
- `edited` status requires non-empty `final_text` (server enforces),
  blocking accidental blanking.
- `impact` coerced to the allowed set to avoid arbitrary values in
  the DB.
- Log lines only include suggestion counts, never full bullet text.

### Consistency with PROJECT_CLAUDE.md
- "Card-Stack with Inline Diff" — matches. ✓
- "Edit button is important — many suggestions are 70% right and
  need minor tweaks" — implemented and Save-disabled when draft is
  empty or equals the original. ✓
- "Rewrite history is persisted" — every accept / reject / edit
  writes `status` + `decided_at`; prior decisions survive
  regenerate. ✓
- No new bullets are created; only existing bullets are rewritten.
  Resume schema invariant (stable IDs) is respected. ✓

## Smoke tests run

- `python -c 'from app.main import app'` shows the three new routes:
  `POST /api/rewrite/generate`, `GET /api/rewrite/by-match/{match_id}`,
  `PATCH /api/rewrite/{rewrite_id}`.
- `npm run typecheck` passes.
- `npm run build` produces the expected bundle
  (bundle grew to ~80 KB gzip — mostly `react-diff-viewer-continued`).

## How to manually test

1. With real `.env` + migration applied, complete Stages 2–4:
   upload a resume, paste a JD, run the match.
2. Navigate to `/review`.
3. Click "Generate rewrites" — after 10–25 s a list of cards
   appears. Each card's header shows the bullet_id, impact, and
   status=pending.
4. Expand any card — the diff should highlight what changed vs
   the original; rationale should reference specific JD items
   (required skills, ATS keywords, or weak dimensions).
5. Click Accept on one → status flips to accepted (green), and
   the top counter increments (e.g. "1 of 7 reviewed").
6. Click Reject on another → status flips to rejected (rose).
7. Click Edit on a third → textarea with the suggested text; tweak
   it; Save edit → status flips to edited (indigo), diff view
   reflects the edited text.
8. Click "reset to pending" on any decided card → back to pending.
9. Click "regenerate pending" — decided cards stay, new pending
   suggestions appear beneath.
10. Reload the page — all statuses come back from the server.

## Known limitations

- Regeneration uses a fresh LLM call; it doesn't consider the user's
  prior accept/reject decisions to avoid resuggesting rejected ones.
  That would be a nice v2 addition but isn't in v1 scope.
- The diff viewer is unified (`splitView=false`) to save horizontal
  space on typical laptop screens. If the user wants side-by-side
  diffing later, flip the prop.
