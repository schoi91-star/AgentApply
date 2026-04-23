"""Rewrite generation + per-suggestion decision routes."""
# Intentionally NOT using `from __future__ import annotations`:
# slowapi's @limiter.limit wraps the handler and, combined with FastAPI's
# dependency analysis, trips over string-form annotations — it ends up
# treating the Pydantic body model as a query parameter and returns 422.
import logging
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, HTTPException, Request

from app import db
from app.agents.rewrite import generate_rewrites
from app.rate_limit import limiter
from app.schemas.jd import JDStructured
from app.schemas.match import DimensionScore
from app.schemas.resume import Resume
from app.schemas.rewrite import (
    RewriteGenerateBody,
    RewriteGenerateResponse,
    RewritePatchBody,
    RewriteRecord,
)

router = APIRouter()
log = logging.getLogger(__name__)


def _row_to_record(row: dict[str, Any]) -> RewriteRecord:
    return RewriteRecord(
        id=str(row["id"]),
        match_id=str(row["match_id"]),
        bullet_id=str(row["bullet_id"]),
        original_text=row.get("original_text") or "",
        suggested_text=row.get("suggested_text") or "",
        rationale=row.get("rationale"),
        impact=row.get("impact"),
        status=row.get("status") or "pending",
        final_text=row.get("final_text"),
        created_at=row.get("created_at"),
        decided_at=row.get("decided_at"),
    )


def _flatten_bullet_text(resume: Resume) -> dict[str, str]:
    out: dict[str, str] = {}
    for exp in resume.experience:
        for b in exp.bullets:
            if b.id:
                out[b.id] = b.text
    for proj in resume.projects:
        for b in proj.bullets:
            if b.id:
                out[b.id] = b.text
    return out


@router.post("/generate", response_model=RewriteGenerateResponse)
@limiter.limit("4/minute")
def generate(request: Request, body: RewriteGenerateBody) -> RewriteGenerateResponse:
    db.require_db()

    match_row = db.get_match_row(body.match_id)
    if not match_row:
        raise HTTPException(status_code=404, detail="Match not found")

    resume_data = db.get_resume_json(match_row["resume_id"])
    if resume_data is None:
        raise HTTPException(status_code=404, detail="Resume not found")
    resume = Resume.model_validate(resume_data)

    jd_data = db.get_jd_structured(match_row["jd_id"])
    if jd_data is None:
        raise HTTPException(status_code=404, detail="JD not found")
    jd = JDStructured.model_validate(jd_data)

    dimensions = [
        DimensionScore.model_validate(d) for d in (match_row.get("dimensions") or [])
    ]

    # If the user regenerates, delete the previous pending rewrites for this
    # match so we don't pile up duplicates. Decided rewrites (accepted /
    # rejected / edited) are preserved as history.
    db.delete_pending_rewrites(body.match_id)

    suggestions = generate_rewrites(resume, jd, dimensions)
    if not suggestions:
        return RewriteGenerateResponse(rewrites=[])

    bullet_text = _flatten_bullet_text(resume)
    payload = [
        {
            "match_id": body.match_id,
            "bullet_id": s.bullet_id,
            # Use authoritative original from the resume JSON, not whatever the
            # LLM echoed back.
            "original_text": bullet_text.get(s.bullet_id, ""),
            "suggested_text": s.suggested_text,
            "rationale": s.rationale,
            "impact": s.impact,
            "status": "pending",
        }
        for s in suggestions
    ]
    rows = db.insert_rewrites(payload)
    return RewriteGenerateResponse(rewrites=[_row_to_record(r) for r in rows])


@router.get("/by-match/{match_id}", response_model=list[RewriteRecord])
def list_by_match(match_id: str) -> list[RewriteRecord]:
    db.require_db()
    rows = db.list_rewrites_by_match(match_id)
    return [_row_to_record(r) for r in rows]


@router.patch("/{rewrite_id}", response_model=RewriteRecord)
def patch_rewrite(rewrite_id: str, body: RewritePatchBody) -> RewriteRecord:
    db.require_db()

    update: dict[str, Any] = {"status": body.status}
    if body.status == "edited":
        if not body.final_text or not body.final_text.strip():
            raise HTTPException(
                status_code=400, detail="final_text is required for edited status"
            )
        update["final_text"] = body.final_text.strip()
    elif body.status == "accepted":
        # Accept copies the suggestion into final_text so export has a single
        # source of truth regardless of status.
        existing = db.get_rewrite_row(rewrite_id)
        if not existing:
            raise HTTPException(status_code=404, detail="Rewrite not found")
        update["final_text"] = existing.get("suggested_text")
    elif body.status == "rejected":
        update["final_text"] = None
    elif body.status == "pending":
        update["final_text"] = None
        update["decided_at"] = None

    if body.status != "pending":
        update["decided_at"] = datetime.now(tz=timezone.utc).isoformat()

    row = db.update_rewrite(rewrite_id, update)
    if not row:
        raise HTTPException(status_code=404, detail="Rewrite not found")
    return _row_to_record(row)
