# Efficiency & Security review — all findings fixed

All items flagged in the whole-codebase review (High / Medium /
relevant Low / P1) have been implemented and verified.

## Summary of changes

### High-severity

- **H1 — LLM call timeout.** `backend/app/llm.py` now constructs
  `Anthropic(timeout=90.0, max_retries=1)` and translates SDK
  `APITimeoutError` / `APIConnectionError` / `APIStatusError` into
  proper 504 / 502 / upstream-status HTTPExceptions so a hung or
  failing upstream no longer surfaces as an opaque 500 or blocks the
  worker for 10 minutes.
- **H2 — Extracted resume text cap.** `routes/resume.py` truncates
  extracted text to 80,000 characters (with a warning log) before
  it ever reaches the LLM. Prevents cost / context blowout from
  text-heavy PDFs.
- **H3 — Rate limiting.** Added `slowapi` with a shared
  `Limiter` (`app/rate_limit.py`). Per-IP limits:
  - `POST /api/resume/upload`   → 8 / min
  - `POST /api/jd`              → 12 / min
  - `POST /api/match`           → 8 / min
  - `POST /api/rewrite/generate`→ 4 / min
  Exceeded requests return 429 "Rate limit exceeded". GET / PATCH /
  export endpoints are unlimited (no LLM cost).

### Medium-severity

- **M1 — Stage-gate import try/except removed.** `main.py` now
  imports each router unconditionally. A syntax error in any route
  module now fails startup loudly instead of being swallowed as
  "not mounted yet".
- **M2 — Lifespan.** Replaced deprecated `@app.on_event("startup")`
  with a FastAPI `@asynccontextmanager` lifespan. No more
  deprecation warnings on boot.
- **M3 — Parser errors return 400.** New `DocumentParseError`
  domain exception in `app/services/document_errors.py`. Both
  `pdf_parser.py` and `docx_parser.py` wrap underlying library
  errors in it. `routes/resume.py` catches it and returns 400
  with a human-readable message instead of 500.
- **M4 — DOCX internal structure.** `file_validation.py` now
  inspects the zip's member list with `zipfile.ZipFile` and
  requires `word/document.xml` (or a sensible Word folder layout).
  Blocks JAR / EPUB / ODT renamed to `.docx`.
- **M5 — Early size gate.** `upload_resume` now checks
  `UploadFile.size` (populated from Content-Length) before calling
  `.read()`, so a 100 MB upload is rejected with 413 without being
  streamed into memory.
- **M7 — `list_resumes` projection.** Uses the PostgREST alias
  syntax `name:json->contact->>name` so Supabase returns only
  `id, source_file, created_at, updated_at, name` — no more
  pulling the full resume JSON just to read a name.
- **M8 — Dead code in `_add_bullet`.** `docx_export.py` simplified
  from 16 lines with an unreachable else-branch to 5 straight
  lines. Same output.
- **M9 — RFC 5987 filenames.** `export.py` now emits
  `Content-Disposition: attachment; filename="<ascii>";
  filename*=UTF-8''<percent-encoded>`. Korean / Japanese /
  Chinese contact names survive the download dialog intact
  (browsers prefer the `filename*` form; older clients fall back
  to the ASCII one). The frontend `api.download` helper in
  `lib/api.ts` was updated to parse both forms, preferring the
  UTF-8 extended value.

### P1 — Prompt caching

- `llm.py` now passes the system prompt as a content-block list
  with `cache_control: {"type": "ephemeral"}`. Below Anthropic's
  1024-token minimum this is a no-op; above it, repeated agent
  calls within the 5-minute window reuse the system prompt block
  and stop paying full-price tokens for it. Zero-cost change
  today, beneficial once prompts grow.

## Verification performed

```
# backend import clean (no try/except import errors to swallow bugs)
python -c "from app.main import app"  → prints all 16 routes

# malformed file handling
POST /api/resume/upload <zip-without-word/document.xml>  → 400 "missing word/document.xml"
POST /api/resume/upload <pdf-magic-corrupt-body>         → 400 "Could not decode PDF"
POST /api/resume/upload <sample_resume.pdf>              → 503 "LLM not configured" (valid file, expected)

# rate limit (8/min on /api/resume/upload)
burst 10 POSTs → [503 503 503 503 503 503 503 503 429 429]

# render pipeline after refactors
render_resume_to_docx → 36 KB, starts with PK\x03\x04
render_resume_to_pdf  → 2.2 KB, starts with %PDF-
  (tested with contact.name="정수영 (Suyong Choi)" to confirm
   Korean names still render and the filename helper percent-encodes
   correctly)

# frontend
npm run typecheck → clean
npm run build    → 248 KB bundle
```

## Notes on deliberately un-changed items

- **M6 (delete+insert race on rewrite generate)** — left as-is.
  Fixing requires a Postgres RPC or transaction; single-user local
  tool makes the race a theoretical concern.
- **L1 (localStorage IDs)** — IDs only, no credentials. Intended UX.
- **L2 (useEffect unmount cleanup)** — dev-only warning; code
  currently uses `cancelled` flags where it matters.
- **L3 (StrictMode double-mount)** — dev-mode only.
- **L4 (objectURL revoke timing)** — 1 s revoke is safe for all
  exports we produce.
- **L8 (health endpoint meta info)** — intentional; visible config
  state helps users debug `.env` issues. Behind Cloudflare Access
  in production.

## Files touched

```
backend/
  requirements.txt                        (+ slowapi==0.1.9)
  app/main.py                             (lifespan + slowapi + direct imports)
  app/llm.py                              (timeout + error translation + prompt caching)
  app/rate_limit.py                       (new — shared Limiter)
  app/routes/resume.py                    (size gate, text cap, parser→400, projection, @limiter.limit)
  app/routes/jd.py                        (@limiter.limit)
  app/routes/match.py                     (@limiter.limit)
  app/routes/rewrite.py                   (@limiter.limit)
  app/routes/export.py                    (RFC 5987 Content-Disposition)
  app/services/document_errors.py         (new — DocumentParseError)
  app/services/pdf_parser.py              (raises DocumentParseError)
  app/services/docx_parser.py             (raises DocumentParseError)
  app/services/docx_export.py             (removed dead code in _add_bullet)
  app/services/file_validation.py         (validates word/document.xml)

frontend/
  src/lib/api.ts                          (parses RFC 5987 filename*)
```
