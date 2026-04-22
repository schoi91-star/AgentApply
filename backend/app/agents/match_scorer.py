"""Match Scorer agent.

Given a parsed resume + structured JD, the LLM produces a dimension-by-dimension
score with justifications and contributing bullet IDs. Weights are applied
server-side so the Python total is authoritative.
"""
from __future__ import annotations

import json
import logging
from typing import Iterable

from app.llm import call_json
from app.schemas.jd import JDStructured
from app.schemas.match import (
    DIMENSION_KEYS,
    DIMENSION_LABEL,
    DIMENSION_MAX,
    DIMENSIONS,
    DimensionScore,
    MatchBreakdown,
)
from app.schemas.resume import Resume

log = logging.getLogger(__name__)


def _system_prompt() -> str:
    rubric_lines = "\n".join(
        f"  - {key} ({label}) — worth {pts} points"
        for key, label, pts in DIMENSIONS
    )
    return (
        "You are a senior technical recruiter + hiring manager. Score how well "
        "the provided resume matches the structured job description.\n\n"
        "Use this rubric (weights sum to 100):\n"
        f"{rubric_lines}\n\n"
        "For EACH dimension, produce a JSON object:\n"
        "  {\n"
        '    "key": <one of the dimension keys above>,\n'
        '    "raw_score": <float 0.0 to 1.0, how well the resume satisfies this dimension>,\n'
        '    "justification": <1-2 sentences, concrete, evidence-grounded>,\n'
        '    "contributing_bullet_ids": [<resume bullet ids that supported or hurt this score>]\n'
        "  }\n\n"
        "Use bullet IDs exactly as they appear in the resume JSON you are given "
        '(e.g. "exp_001_b1", "proj_001_b2", "summary_001"). Only reference IDs '
        "that actually exist in the resume. If no bullet is directly relevant "
        "to a dimension, leave the list empty.\n\n"
        "Return a JSON object with exactly this shape:\n"
        '  { "dimensions": [<one object per dimension, in the order above>] }\n\n'
        "Do NOT invent your own dimensions. Do NOT include any other top-level "
        "fields. Do NOT include weighted scores or a total — those are computed "
        "server-side. Return ONLY valid JSON. No prose, no code fences."
    )


def _all_bullet_ids(resume: Resume) -> set[str]:
    ids: set[str] = set()
    if resume.summary and resume.summary.id:
        ids.add(resume.summary.id)
    for exp in resume.experience:
        if exp.id:
            ids.add(exp.id)
        for b in exp.bullets:
            if b.id:
                ids.add(b.id)
    for proj in resume.projects:
        if proj.id:
            ids.add(proj.id)
        for b in proj.bullets:
            if b.id:
                ids.add(b.id)
    for edu in resume.education:
        if edu.id:
            ids.add(edu.id)
        for d in edu.details:
            if d.id:
                ids.add(d.id)
    return ids


def _filter_bullet_ids(requested: Iterable[str], allowed: set[str]) -> list[str]:
    out: list[str] = []
    for i in requested:
        if i in allowed and i not in out:
            out.append(i)
    return out


def score_match(resume: Resume, jd: JDStructured, *, model: str | None = None) -> MatchBreakdown:
    payload = {
        "resume": resume.model_dump(mode="json"),
        "jd": jd.model_dump(mode="json"),
    }
    user = (
        "Score the match using the rubric above. The resume JSON and JD JSON "
        "follow:\n\n"
        f"{json.dumps(payload, ensure_ascii=False)}\n\n"
        "Return the JSON object now."
    )
    raw = call_json(
        system=_system_prompt(), user=user, model=model, max_tokens=3000
    )
    if not isinstance(raw, dict):
        raise ValueError("Match scorer expected a JSON object")

    dims_raw = raw.get("dimensions")
    if not isinstance(dims_raw, list):
        raise ValueError("Match scorer returned no dimensions")

    by_key = {
        d.get("key"): d for d in dims_raw if isinstance(d, dict) and d.get("key")
    }
    allowed_ids = _all_bullet_ids(resume)

    dimensions: list[DimensionScore] = []
    total = 0.0
    for key in DIMENSION_KEYS:
        entry = by_key.get(key)
        if entry is None:
            log.warning("Match scorer omitted dimension %s; defaulting to 0", key)
            entry = {"key": key, "raw_score": 0.0, "justification": "(missing)"}

        try:
            raw_score = float(entry.get("raw_score", 0.0))
        except (TypeError, ValueError):
            raw_score = 0.0
        raw_score = max(0.0, min(1.0, raw_score))

        max_pts = DIMENSION_MAX[key]
        weighted = round(raw_score * max_pts, 2)
        total += weighted

        ids = entry.get("contributing_bullet_ids") or []
        if not isinstance(ids, list):
            ids = []
        ids = _filter_bullet_ids((str(i) for i in ids if i is not None), allowed_ids)

        dimensions.append(
            DimensionScore(
                key=key,
                label=DIMENSION_LABEL[key],
                max_points=max_pts,
                raw_score=raw_score,
                weighted_score=weighted,
                justification=(str(entry.get("justification") or "")).strip(),
                contributing_bullet_ids=ids,
            )
        )

    total = round(min(100.0, max(0.0, total)), 2)
    log.info(
        "Match scored: total=%.2f dims=%s",
        total,
        {d.key: d.weighted_score for d in dimensions},
    )
    return MatchBreakdown(dimensions=dimensions, total=total)
