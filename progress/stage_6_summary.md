# Stage 6 — Export DOCX/PDF (complete)

## What was built

### Backend

- `app/services/resume_merge.py` — `apply_accepted_rewrites` replaces
  each bullet's `text` with the rewrite's `final_text` when status is
  `accepted` or `edited`. `original_text` is NOT touched, so every
  edit's provenance is preserved. Rejected / pending rewrites are
  no-ops. "Latest decision wins" if duplicates are passed.
- `app/services/docx_export.py` — python-docx renderer.
  - Single-column, 54 pt margins, 10–11 pt body, bold section
    labels (`SUMMARY`, `EXPERIENCE`, etc.) — ATS-readable, no
    tables/images/shapes.
  - Builds: Name → contact line → Summary → Experience → Projects →
    Education → Skills → Certifications.
  - Uses `List Bullet` style (native Word bullets, ATS-friendly).
- `app/services/pdf_export.py` — reportlab renderer producing the
  same layout. Every user-supplied string is `html.escape`-d before
  being passed to Paragraph because reportlab interprets `<` / `&` /
  `>` as markup — an unescaped `<script>` in a JD-influenced bullet
  would otherwise break the document.
- `app/routes/export.py`:
  - `POST /api/export/docx` and `POST /api/export/pdf` — body
    `{resume_id, match_id}`, returns the file with a
    `Content-Disposition: attachment` header and a sanitized
    `<name>_tailored.<ext>` filename.
  - Validates that the match actually belongs to the given resume.
  - Fetches only `status in ('accepted','edited')` rewrites.
  - `POST /api/export/preview` — returns the merged JSON plus an
    applied-rewrite count. Useful for client-side debugging /
    future preview UI.

### Frontend

- `lib/api.ts` — added `api.download(path, body, fallbackName)`.
  Does a POST, throws ApiError with the server's `detail` on !ok,
  otherwise turns the response into a Blob and click-triggers a
  temporary object URL with the filename from `Content-Disposition`
  (falls back to `fallbackName`).
- `pages/Review.tsx`:
  - Now fetches `MatchRecord` alongside rewrites (to know
    `resume_id` for the export POST).
  - Adds an "Export tailored resume" card with **Download DOCX** and
    **Download PDF** buttons. Both disabled and accompanied by an
    explanatory hint until at least one rewrite is reviewed (`reviewed
    > 0` — reviewed means status != pending).
  - Download buttons show "Building…" while the POST is in flight
    and are mutually exclusive during a single export.

## Files added/modified

```
backend/app/services/resume_merge.py   (new)
backend/app/services/docx_export.py    (new)
backend/app/services/pdf_export.py     (new)
backend/app/routes/export.py           (new)

frontend/src/lib/api.ts                (added download helper)
frontend/src/pages/Review.tsx          (added export card)

progress/stage_6_summary.md            (this)
```

## Review findings

### Efficiency
- Export endpoints each run ONE Supabase query chain (resume + match
  + filtered rewrites). No LLM calls — this is pure rendering.
- Merge is O(bullets) one-time, using a dict keyed by bullet_id.
- DOCX/PDF bytes are streamed back as a single Response; no temp
  files.

### Security
- Tenant-scoping sanity: the endpoint rejects a `match_id` that
  doesn't belong to the provided `resume_id` (400), preventing a
  caller from using someone else's match to tailor their own
  resume.
- PDF path escapes every user-supplied string before passing to
  reportlab's Paragraph, which otherwise interprets `<...>` as
  tags. Prevents an LLM-crafted bullet from generating invalid
  markup or leaking control into the layout engine.
- Filename sanitization: `re.sub(r"[^A-Za-z0-9._-]+", "_", ...)` so
  a malicious `contact.name` like `"../etc/passwd"` becomes
  `"_etc_passwd_tailored.pdf"` in the Content-Disposition header.
- Only `accepted` and `edited` rewrites are applied — rejected and
  pending never leak into the output.
- `original_text` is intentionally preserved on every bullet so the
  server retains an audit record even in the final JSON.

### Consistency with PROJECT_CLAUDE.md
- "Final tailored resume (DOCX + PDF) incorporating accepted
  rewrites" — done. ✓
- "Clean single-column professional layout, no fancy design. It
  must be ATS-readable." — no tables, no multi-column layouts, no
  images; standard fonts; bullets via the native List Bullet style
  (DOCX) and ListFlowable (PDF). ✓
- "Only enabled after at least one rewrite has been reviewed" —
  buttons disabled until reviewed > 0, with a visible hint. ✓
- Runtime stack (reportlab for PDF) matches the updated
  PROJECT_CLAUDE.md note from Stage 2.

## Smoke tests run

Without hitting the API: directly exercised the services on a
synthetic resume + two rewrites (one accepted, one rejected):

- `apply_accepted_rewrites` replaces `exp_001_b1.text` with the
  rewrite's final_text, preserves its `original_text`, and leaves
  the rejected bullet untouched.
- `render_resume_to_docx` returns 37 KB starting with `PK\x03\x04`
  (valid DOCX magic).
- `render_resume_to_pdf` returns 2.4 KB starting with `%PDF-`
  (valid PDF magic).

Route table confirms the three new endpoints:

```
POST /api/export/docx
POST /api/export/pdf
POST /api/export/preview
```

`npm run typecheck` and `npm run build` both pass.

## How to manually test

1. Complete Stages 2–5: upload, paste JD, score, generate rewrites.
2. On `/review`, Accept one suggestion, Edit another (Save edit),
   Reject a third → counter shows `3 of N reviewed`.
3. Export card is now enabled. Click **Download DOCX** → a file
   named like `Jamie_Sample_tailored.docx` downloads. Open it in
   Word / LibreOffice — verify:
   - Name + contact line at the top.
   - Accepted bullet reads the suggested text; edited bullet reads
     the user's final text; rejected and pending bullets read the
     original text.
   - Sections appear in order: Summary, Experience, Projects,
     Education, Skills, Certifications (only those that have
     content).
4. Click **Download PDF** → same content rendered via reportlab,
   opens in any viewer.
5. Optional: `curl -X POST -H "Content-Type: application/json" \
   -d '{"resume_id":"…","match_id":"…"}' \
   http://127.0.0.1:8000/api/export/preview` returns the merged
   JSON + `applied_rewrite_count`.

## Known limitations

- The PDF layout is deliberately minimal; it's ATS-first, not a
  design-portfolio resume. Stage 7 / v2 could add an opt-in theme.
- No thumbnail preview in the UI yet; the Preview endpoint exists
  for future use.
