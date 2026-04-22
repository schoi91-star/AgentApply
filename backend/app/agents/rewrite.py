"""Rewrite Agent.

Given a match breakdown + resume + JD, generate bullet-level rewrite
suggestions targeting the weakest dimensions. Only rewrites existing
bullets (experience / projects) — never fabricates new bullets.
"""
from __future__ import annotations

import json
import logging
from typing import Iterable

from app.llm import call_json
from app.schemas.jd import JDStructured
from app.schemas.match import DimensionScore
from app.schemas.resume import Bullet, Resume
from app.schemas.rewrite import RewriteSuggestion

log = logging.getLogger(__name__)

_VALID_IMPACTS = {"high", "medium", "low"}


_SYSTEM = """You are a resume coach. Given a parsed resume, a structured job
description, and a match breakdown, propose bullet-level rewrites that improve
the resume's fit for this specific JD.

For each suggestion produce:
{
  "bullet_id": <string — MUST match an existing id in experience[].bullets[] or projects[].bullets[]>,
  "suggested_text": <the rewritten bullet text>,
  "rationale": <1-2 sentences: which JD requirement(s), ATS keyword(s), or weak
                dimension(s) this targets. Reference them by name.>,
  "impact":  "high" | "medium" | "low"
}

Rules:
- ONLY rewrite existing bullets. Never invent a new bullet_id and never propose
  adding new experience/projects.
- Preserve truthfulness: do not fabricate skills, companies, timeframes, or
  metrics that are not implied by the original bullet. Tightening language or
  surfacing an existing detail is fine; inventing numbers is not.
- Prefer the JD's own wording for required skills, responsibilities, and ATS
  keywords, while keeping the bullet concise (single sentence if possible,
  ≤ 2 lines).
- Focus on the 3–8 bullets with the most leverage given the weakest dimensions
  in the match breakdown. If the resume is already strong, it is OK to return
  fewer suggestions (or an empty list) — do NOT pad with low-value edits.
- Do not suggest rewrites that would duplicate content already present in a
  sibling bullet.

Return a JSON object with exactly this shape:
  { "suggestions": [ ...one object per suggestion... ] }
Return ONLY valid JSON. No prose, no markdown fences.
""".strip()


def _flatten_bullets(resume: Resume) -> dict[str, Bullet]:
    out: dict[str, Bullet] = {}
    for exp in resume.experience:
        for b in exp.bullets:
            if b.id:
                out[b.id] = b
    for proj in resume.projects:
        for b in proj.bullets:
            if b.id:
                out[b.id] = b
    return out


def _clean_impact(v: str) -> str:
    v = (v or "").strip().lower()
    return v if v in _VALID_IMPACTS else "medium"


def generate_rewrites(
    resume: Resume,
    jd: JDStructured,
    dimensions: Iterable[DimensionScore],
    *,
    model: str | None = None,
) -> list[RewriteSuggestion]:
    bullets = _flatten_bullets(resume)
    if not bullets:
        log.info("Resume has no editable bullets; skipping rewrite generation")
        return []

    payload = {
        "resume": resume.model_dump(mode="json"),
        "jd": jd.model_dump(mode="json"),
        "match_breakdown": [d.model_dump(mode="json") for d in dimensions],
    }
    user = (
        "Generate rewrite suggestions using the rules above. "
        "The resume, JD, and match breakdown follow:\n\n"
        f"{json.dumps(payload, ensure_ascii=False)}\n\n"
        "Return the JSON object now."
    )
    raw = call_json(system=_SYSTEM, user=user, model=model, max_tokens=4000)
    if not isinstance(raw, dict):
        raise ValueError("Rewrite agent expected a JSON object")

    items = raw.get("suggestions")
    if not isinstance(items, list):
        raise ValueError("Rewrite agent returned no suggestions array")

    seen_ids: set[str] = set()
    out: list[RewriteSuggestion] = []
    for entry in items:
        if not isinstance(entry, dict):
            continue
        bid = str(entry.get("bullet_id", "")).strip()
        if not bid or bid not in bullets:
            continue
        if bid in seen_ids:
            continue  # dedupe: first suggestion per bullet wins
        suggested = str(entry.get("suggested_text") or "").strip()
        if not suggested:
            continue
        original = bullets[bid].text
        if suggested == original:
            continue  # no-op suggestion
        out.append(
            RewriteSuggestion(
                bullet_id=bid,
                suggested_text=suggested,
                rationale=str(entry.get("rationale") or "").strip(),
                impact=_clean_impact(str(entry.get("impact") or "medium")),
            )
        )
        seen_ids.add(bid)

    log.info("Generated %d rewrite suggestions", len(out))
    return out
