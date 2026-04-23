# AgentApply — Project Context for Claude Code

This document is the source of truth for design decisions and scope.
When working on this project, Claude Code should read this file first.
If a decision here conflicts with code, update this file before changing code.

---

## What this project is

AgentApply is an AI-powered job application assistant that helps the user
evaluate how well their resume matches a given job description (JD) and
suggests concrete, bullet-level improvements.

The user is the builder and the primary user. It will be used for the user's
own job search, and serves as a portfolio project demonstrating multi-agent
orchestration applied to a real-world workflow.

---

## Current scope (v1 MVP)

### Inputs
- Resume: PDF or DOCX upload (parsed once, stored as JSON)
- JD: plain text pasted by the user (no scraping, no URL fetching)

### Outputs
- Match Score (0–100) with dimension-level breakdown
- Gap analysis (what the JD needs that the resume is weak on)
- Bullet-level rewrite suggestions with rationale
- Final tailored resume (DOCX + PDF) incorporating accepted rewrites

### Agents (4 total)
1. **Resume Parser** — converts uploaded PDF/DOCX into structured JSON
2. **JD Analyzer** — parses pasted JD into structured requirements
3. **Match Scorer** — evaluates resume vs JD across 5 dimensions
4. **Rewrite Agent** — generates bullet-level rewrite suggestions with rationale

### Match Scorer dimensions (rubric)
- Technical stack match (30 pts)
- Experience level / seniority fit (20 pts)
- Domain relevance (20 pts)
- Project similarity to JD responsibilities (20 pts)
- Soft requirements / nice-to-haves (10 pts)

Each dimension is scored by the LLM with a short justification.

---

## Out of scope for v1 (deferred to v2+)

- Chrome Extension (form filling, JD capture)
- Cover letter generation
- Company research agent
- JD discovery / scouting (finding relevant JDs from job boards)
- Application tracking and analytics
- Interview prep agent
- Auto-submission to any platform

---

## Key design decisions

### JD input: paste only
No scraping of LinkedIn, Indeed, or other job boards. User copies the JD text
and pastes it. This avoids ToS issues and scraping reliability problems.

### Resume as JSON
Uploaded PDF/DOCX is parsed into structured JSON (schema below). All downstream
agents work on the JSON, not the raw file. Every editable text block has a
unique ID and an `original_text` field preserved from the first parse.

### Rewrite UI: Card-Stack with Inline Diff
Each rewrite suggestion is a collapsible card. Expanded view shows:
- Original text
- Suggested text (diff-highlighted)
- Rationale (which JD requirements the rewrite targets)
- Accept / Reject / Edit buttons

The Edit button is important — many suggestions are 70% right and need minor
tweaks. Accept/Reject alone loses that value.

### Rewrite history is persisted
Every accept / reject / edit is saved. This is both for audit trail and for
later prompt tuning using real user decisions.

### Local-first development
All development and testing happens on localhost. VPS deployment only after
everything works locally. Deployment target is a subdomain behind Cloudflare
Access (auth gate).

### Each implementation stage includes a review pass
After each feature is built, Claude Code performs a self-review covering:
- Efficiency (redundant calls, obvious perf issues)
- Security (input validation, secret handling, injection risks)
- Consistency with this document

---

## Technical stack

- **Backend**: Python, FastAPI
- **Frontend**: React, Tailwind CSS
- **Database**: SQLite (single local file at `data/agentapply.db`, schema
  auto-created on first run, WAL journaling, FK enforced). Chosen over
  Supabase because this is a single-user local tool — removing the hosted
  Postgres dependency eliminates the account + API key + manual SQL-editor
  migration step.
- **LLM**: Anthropic Claude (Sonnet 4.6 default; Opus 4.7 for polishing;
  Haiku 4.5 for lightweight parsing)
- **Document parsing**: pdfplumber or PyMuPDF for PDF; python-docx for DOCX
- **Document generation**: python-docx for DOCX; reportlab for PDF
  (switched from weasyprint to avoid the Windows GTK3 dependency;
  reportlab is pure-Python and works out of the box on all three
  platforms)
- **Diff rendering (frontend)**: react-diff-viewer or equivalent
- **Deployment (later)**: DigitalOcean VPS + Caddy + systemd + Cloudflare Access

---

## Resume JSON schema (v1.0)

Every editable text field has:
- `id`: stable unique identifier (e.g., `exp_001_b1`)
- `text`: current value
- `original_text`: initial parsed value, preserved across edits

Top-level structure:
- `contact`: name, location, email, phone, links
- `summary`: optional one-paragraph summary with id
- `education[]`: institution, degree, dates, status, details[]
- `experience[]`: company, role, location, dates, context, bullets[]
- `projects[]`: name, tagline, dates, links, bullets[], tech_stack[]
- `skills`: categorized (primary, infrastructure, ai_ml, domain)
- `certifications[]`
- `metadata`: schema_version, created_at, updated_at, source_file,
  parse_confidence

Each bullet carries optional `tags[]` (e.g., "multi_agent", "claude_api") and
`metrics[]` (e.g., "60% reduction") for use by Match Scorer and Rewrite Agent.

(Full schema sample lives in `schemas/resume.json` once created.)

---

## Stages

Stages are logical groupings, not time-boxed. Move to the next stage only when
the current one is working end-to-end and has passed a review.

1. **Foundation** — project structure, FastAPI base, SQLite schema,
   React base, env handling, gitignore
2. **Resume Parser** — upload UI, PDF/DOCX text extraction, LLM → JSON
   conversion, validation UI, SQLite persistence
3. **JD Analyzer** — JD text input UI, LLM → structured requirements,
   persistence
4. **Match Scorer** — 5-dimension rubric scoring, results card UI
5. **Rewrite Agent** — suggestion generation, card-stack UI with inline diff,
   accept/reject/edit flow, rewrite history
6. **Export** — JSON → DOCX and JSON → PDF rendering
7. **Deployment** — Caddy reverse proxy, systemd unit, Cloudflare Access,
   subdomain setup

---

## Security baseline

- `.env` is in `.gitignore` from day one and never committed
- API keys (Anthropic) only in `.env`, never in code
- Resume data and JDs are user-owned and not shared
- No logging of API keys or full resume contents
- Uploaded files validated for type and size before parsing
- When deployed: HTTPS only, Cloudflare Access auth gate, no public
  write endpoints
