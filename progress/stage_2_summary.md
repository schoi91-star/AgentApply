# Stage 2 — Resume Parser (complete)

## What was built

### Backend

- `app/schemas/resume.py` — full Pydantic model tree for the v1.0
  resume schema (contact, summary, education, experience, projects,
  skills, certifications, metadata). Permissive (`extra="ignore"`) on
  input so the LLM can't crash us with extra fields. Includes
  `stamp_ids_and_originals()` which deterministically assigns
  `summary_001`, `edu_001/_d1`, `exp_001/_b1`, `proj_001/_b1`,
  `cert_001` IDs and copies `text` → `original_text` only on first
  parse. Idempotent: re-stamping preserves existing IDs and originals.
  `iter_editable_bullets()` helper for the downstream agents.

- `app/services/file_validation.py` — enforces size (max 5 MB),
  PDF/DOCX magic bytes (`%PDF-` and `PK\x03\x04`), and content-type
  consistency. Tolerant about content-type quirks for DOCX (browsers
  sometimes send `application/zip` or `application/octet-stream`) but
  still requires BOTH a matching extension and a matching sentinel.

- `app/services/pdf_parser.py` — pdfplumber page-wise text extraction;
  a page that fails extraction is logged and skipped rather than
  killing the whole parse.

- `app/services/docx_parser.py` — python-docx extraction covering
  paragraphs *and* table cells (resumes frequently use two-column
  table layouts).

- `app/agents/resume_parser.py` — the Claude agent itself. System
  prompt enforces: exact schema, no paraphrasing, nulls/empty-lists
  for missing fields (no fabrication), leaves ID/original/metadata
  fields to the server, returns only valid JSON. Uses Sonnet 4.6 by
  default via the shared `llm.call_json`, which already retries once
  on parse failure per the global rules. On success stamps IDs and
  `original_text`.

- `app/routes/resume.py` — `POST /api/resume/upload`,
  `GET /api/resume/{id}`, `PATCH /api/resume/{id}`, and a bonus
  `GET /api/resume` for "list recent" (used later by Match UI). Uses
  pydantic `ResumeRecord` for the response shape. Routes auto-mount
  from `main.py` via the try/except pattern established in Stage 1.

### Frontend

- `src/lib/types.ts` — TypeScript mirror of the resume schema plus a
  `LAST_RESUME_KEY` localStorage key so the Upload page can reload
  the most recently uploaded resume across refreshes.

- `src/components/ResumeUpload.tsx` — drag-and-drop + click-to-browse
  upload zone with client-side size + extension pre-check before
  round-tripping to the server. Shows a parsing progress hint
  because the LLM call is typically 5–20 s.

- `src/components/ResumeEditor.tsx` — review/edit view: color-graded
  parse-confidence badge (≥85% green, ≥70% amber, else red),
  textarea JSON editor with live "dirty" tracking, JSON-parse
  validation before save, Save / Revert actions. Calls PATCH.

- `src/pages/Upload.tsx` — orchestrates: auto-loads the previously
  uploaded resume from localStorage on mount (silently forgets if
  the backend 404s), handles new uploads, allows "forget this resume".

### Fixtures

- `backend/tests/fixtures/generate_sample.py` — reproducible sample
  resume generator using **reportlab** (see review note below).
- `backend/tests/fixtures/sample_resume.pdf` — committed fixture.

## Files added/modified

```
backend/
  requirements.txt                       (weasyprint -> reportlab)
  app/routes/resume.py                   (new)
  app/agents/resume_parser.py            (new)
  app/schemas/resume.py                  (new)
  app/services/file_validation.py        (new)
  app/services/pdf_parser.py             (new)
  app/services/docx_parser.py            (new)
  tests/fixtures/generate_sample.py      (new)
  tests/fixtures/sample_resume.pdf       (new)

frontend/
  src/lib/types.ts                       (new)
  src/components/ResumeUpload.tsx        (new)
  src/components/ResumeEditor.tsx        (new)
  src/pages/Upload.tsx                   (replaced placeholder)

PROJECT_CLAUDE.md                        (weasyprint -> reportlab, see review)
progress/stage_2_summary.md              (this file)
```

## Review findings (and fixes applied)

### Efficiency

- Single LLM call per upload; no redundant round-trips.
- `extract_text_from_pdf` degrades gracefully on a bad page rather
  than re-running.
- `lru_cache` on settings / Anthropic client / Supabase client
  already established in Stage 1 ensures no per-request construction.

### Security

- Upload validated in this order: empty check → size → magic bytes →
  content-type consistency → extension. Magic-byte check runs on the
  full upload BEFORE we hand bytes to pdfplumber / python-docx,
  reducing the attack surface of malformed input.
- Content-type AND magic bytes must both match — satisfies the
  "AND" requirement from the master build prompt.
- Size capped at 5 MB via `MAX_UPLOAD_MB` env setting.
- Error messages from the LLM / DB layers reveal only configuration
  hints (e.g. "Set ANTHROPIC_API_KEY in .env"), never keys or paths.
- Logs include filename, kind, and byte count — **not** resume
  contents.
- PATCH revalidates the full resume through Pydantic before write,
  so the UI cannot persist arbitrary structures into the `jsonb`
  column.
- LLM output validated through Pydantic (`extra="ignore"`) before
  persist.

### Consistency with PROJECT_CLAUDE.md

- Every editable text block carries `id`, `text`, `original_text`
  (post-stamp) — matches the "Resume as JSON" decision exactly.
- Sonnet 4.6 is the default for the parse agent — matches stack.
- UI flow: upload page → loading → review/edit view with Save and
  `parse_confidence` display — matches prompt.
- Fixtures are placeholder content only, no real user data — matches
  "use placeholder content, not real resume".
- **Deviation noted and documented**: swapped `weasyprint` →
  `reportlab` for PDF generation. Weasyprint hard-requires the
  GTK3 runtime on Windows, which conflicts with the "local-first
  development" principle (the app literally cannot import
  `weasyprint` on the target machine). `reportlab` is pure-Python
  with no native dependencies. Updated PROJECT_CLAUDE.md to reflect
  the change.

### Fix applied during stage

- Renamed `ResumeRecord.json` and `ResumePatchBody.json` fields to
  `resume` — `json` collides with the deprecated `BaseModel.json()`
  method in Pydantic v2 and produces a warning. Doesn't affect the
  DB column name (`json` in the `resumes` table remains the SQL
  identifier).

## Smoke tests run

```
GET /api/health                           → 200 ok
GET /api/resume (no DB configured)        → 503 {detail: "... SUPABASE_KEY ..."}
GET /api/resume/{id} (no DB configured)   → 503
POST /api/resume/upload <fake .pdf>       → 400 "Unsupported file type"
POST /api/resume/upload <fixture pdf>     → 503 "LLM not configured" (passes file validation)
```

Frontend `npm run typecheck` and `npm run build` both pass.

Module-level sanity tests (no network) verified:

- Pydantic validation accepts the documented shape.
- `stamp_ids_and_originals()` assigns deterministic IDs and is
  idempotent (second call does not overwrite existing IDs or
  originals; `original_text` survives a subsequent edit to `text`).
- `pdfplumber` extracts 1.7 KB of text from the generated fixture.

## How to manually test (end-to-end)

Prereqs: a real `ANTHROPIC_API_KEY` and `SUPABASE_URL` / `SUPABASE_KEY`
in `.env`; the migration `backend/migrations/0001_initial.sql` run in
Supabase.

1. Backend: `cd backend && uvicorn app.main:app --reload`
2. Frontend: `cd frontend && npm run dev`
3. Open http://localhost:5173 → verify Home shows both Anthropic and
   Supabase as `true` (green).
4. Navigate to Upload → drop `backend/tests/fixtures/sample_resume.pdf`
   (or your own PDF / DOCX). After 5–20 s the parsed resume appears.
5. Check the badge: parse confidence should be in the 70–95% range
   for the fixture.
6. Edit any bullet `text`, click Save → response refreshes; reload
   the page and confirm the change persisted (auto-loads via
   localStorage).
7. Edit JSON to break it (unclosed brace) → Save → see the red
   "Invalid JSON" banner; the record is NOT saved.
8. `curl http://127.0.0.1:8000/api/resume` shows your resume in the
   list.

## Known limitations

- Scanned / image-only PDFs will fail extraction (min-text-length
  check returns a helpful 400). OCR is out of scope for v1.
- No auth yet; the Upload page relies on localStorage, not a logged-in
  user. Stage 7 deployment uses Cloudflare Access as the auth gate.
- Fixture is a reportlab-generated placeholder that uses `(cid:127)`
  bullets when rendered back to text — that's cosmetic and does not
  affect parsing.
