"""Apply rewrite decisions to a resume to produce the 'final' resume JSON.

Only `accepted` and `edited` rewrites are applied (final_text replaces
the bullet's current `text`). `original_text` is left untouched so the
provenance of every edit is preserved. `rejected` and `pending` rewrites
are no-ops.
"""
from __future__ import annotations

from typing import Iterable

from app.schemas.resume import Resume
from app.schemas.rewrite import RewriteRecord


def apply_accepted_rewrites(
    resume: Resume, rewrites: Iterable[RewriteRecord]
) -> Resume:
    by_bullet: dict[str, RewriteRecord] = {}
    for r in rewrites:
        if r.status in ("accepted", "edited") and r.final_text:
            # Latest decision per bullet wins if the caller passes duplicates.
            by_bullet[r.bullet_id] = r

    if not by_bullet:
        return resume

    for exp in resume.experience:
        for b in exp.bullets:
            r = by_bullet.get(b.id)
            if r and r.final_text:
                b.text = r.final_text
    for proj in resume.projects:
        for b in proj.bullets:
            r = by_bullet.get(b.id)
            if r and r.final_text:
                b.text = r.final_text
    return resume
