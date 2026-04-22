"""JD Analyzer agent: raw JD text -> structured requirements."""
from __future__ import annotations

import logging

from app.llm import call_json
from app.schemas.jd import JDStructured

log = logging.getLogger(__name__)

_SYSTEM = """You are a job-description analyzer. Given raw JD text pasted by a
candidate, extract a structured JSON object matching this schema:

{
  "company_name": string | null,
  "role_title": string | null,
  "seniority_level": string | null,           // e.g. "junior" | "mid" | "senior" | "staff" | "lead" | "manager" | null
  "required_skills":  [string],               // hard requirements ("must have", "required", "X years of ...")
  "preferred_skills": [string],               // "nice to have", "bonus", "plus"
  "responsibilities": [string],               // what the person will DO, one bullet per item
  "domain_tags":      [string],               // high-level domain/industry tags (e.g., "fintech", "cv", "ml_platform")
  "keywords_for_ats": [string]                // short ATS-friendly keywords a resume should ideally contain
}

Rules:
- Prefer noun phrases for skills and keywords ("distributed systems",
  "PyTorch", "product analytics"). Use the JD's own phrasing where possible.
- Deduplicate across lists; a given item should appear in at most ONE of
  required_skills / preferred_skills / keywords_for_ats (the most specific
  list).
- If seniority is not explicit, infer conservatively from years-of-experience
  language; otherwise null.
- Do NOT invent a company_name or role_title if the JD text does not state them.
- Return ONLY valid JSON. No prose, no markdown code fences.
""".strip()


def analyze_jd_text(text: str, *, model: str | None = None) -> JDStructured:
    if not text or not text.strip():
        raise ValueError("Empty JD text")

    user = (
        "Raw job description text (between the fences):\n"
        "----- BEGIN -----\n"
        f"{text}\n"
        "----- END -----\n\n"
        "Return the JSON object now."
    )
    raw = call_json(system=_SYSTEM, user=user, model=model, max_tokens=2500)
    if not isinstance(raw, dict):
        raise ValueError("JD analyzer expected a JSON object")
    structured = JDStructured.model_validate(raw)
    log.info(
        "Analyzed JD: req=%d pref=%d resp=%d seniority=%s",
        len(structured.required_skills),
        len(structured.preferred_skills),
        len(structured.responsibilities),
        structured.seniority_level,
    )
    return structured
