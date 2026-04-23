"""Resume Parser agent.

Converts raw resume text into the structured Resume JSON using Claude.
Server-side post-processing stamps stable IDs and `original_text`.
"""
from __future__ import annotations

import logging

from app.llm import call_json
from app.schemas.resume import Resume, stamp_ids_and_originals

log = logging.getLogger(__name__)

_SYSTEM = """You are a resume-parsing agent. Convert the provided raw resume text
into a JSON document matching this schema exactly:

{
  "metadata": { "parse_confidence": <float 0.0-1.0> },
  "contact": {
    "name": string,
    "location": string|null,
    "email": string|null,
    "phone": string|null,
    "links": [ { "label": string, "url": string } ]
  },
  "summary": { "text": string } | null,
  "education": [
    {
      "institution": string,
      "degree": string|null,
      "dates": string|null,
      "status": string|null,
      "details": [ { "text": string } ]
    }
  ],
  "experience": [
    {
      "company": string,
      "role": string,
      "location": string|null,
      "dates": string|null,
      "context": string|null,
      "bullets": [ { "text": string, "tags": [string], "metrics": [string] } ]
    }
  ],
  "projects": [
    {
      "name": string,
      "tagline": string|null,
      "dates": string|null,
      "links": [ { "label": string, "url": string } ],
      "bullets": [ { "text": string, "tags": [string], "metrics": [string] } ],
      "tech_stack": [string]
    }
  ],
  "skills": {
    "primary": [string],
    "infrastructure": [string],
    "ai_ml": [string],
    "domain": [string]
  },
  "certifications": [ { "name": string, "issuer": string|null, "date": string|null } ]
}

Rules:
- Preserve the resume's original phrasing in every text field. DO NOT paraphrase
  or add content that is not in the source.
- Match the field type in the schema above:
  - `string` (required): use empty string "" if missing. Do NOT use null here.
  - `string|null` (optional): use null if missing.
  - lists: use [] if missing.
  Do not fabricate.
- `metrics` should contain quantitative phrases you actually see ("60% reduction",
  "$2M ARR", "10k MAU"). Leave empty if none.
- `tags` may be a few short topic labels you can confidently infer from the bullet
  text (e.g., "multi_agent", "retrieval", "llm_evals"). Leave empty if unsure.
- Do NOT generate `id`, `original_text`, `created_at`, `updated_at`, or
  `schema_version` fields. The server fills those in.
- `parse_confidence` is your own estimate of how complete and accurate your
  extraction is, in [0.0, 1.0].
- Return ONLY valid JSON. No prose, no markdown code fences, no commentary.
""".strip()


def parse_resume_text(
    text: str, *, source_file: str | None = None, model: str | None = None
) -> Resume:
    if not text or not text.strip():
        raise ValueError("Empty resume text")

    user = (
        "Raw resume text (between the fences):\n"
        "----- BEGIN -----\n"
        f"{text}\n"
        "----- END -----\n\n"
        "Return the JSON object now."
    )
    raw = call_json(system=_SYSTEM, user=user, model=model, max_tokens=6000)

    if not isinstance(raw, dict):
        raise ValueError("Resume parser expected a JSON object")

    resume = Resume.model_validate(raw)
    stamp_ids_and_originals(resume, source_file=source_file)
    log.info(
        "Parsed resume: exp=%d proj=%d edu=%d conf=%s",
        len(resume.experience),
        len(resume.projects),
        len(resume.education),
        resume.metadata.parse_confidence,
    )
    return resume
