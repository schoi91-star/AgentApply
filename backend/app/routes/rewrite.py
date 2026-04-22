"""Rewrite generation + per-suggestion decision routes."""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, HTTPException, Request

from app.agents.rewrite import generate_rewrites
from app.db import require_db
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

_TABLE = "rewrites"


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
    db = require_db()

    m_res = db.table("matches").select("*").eq("id", body.match_id).limit(1).execute()
    if not m_res.data:
        raise HTTPException(status_code=404, detail="Match not found")
    match_row = m_res.data[0]

    r_res = (
        db.table("resumes")
        .select("json")
        .eq("id", match_row["resume_id"])
        .limit(1)
        .execute()
    )
    if not r_res.data:
        raise HTTPException(status_code=404, detail="Resume not found")
    resume = Resume.model_validate(r_res.data[0]["json"])

    j_res = (
        db.table("jds")
        .select("structured")
        .eq("id", match_row["jd_id"])
        .limit(1)
        .execute()
    )
    if not j_res.data:
        raise HTTPException(status_code=404, detail="JD not found")
    jd = JDStructured.model_validate(j_res.data[0]["structured"])

    dimensions = [DimensionScore.model_validate(d) for d in (match_row.get("dimensions") or [])]

    # If the user regenerates, delete the previous pending rewrites for this
    # match so we don't pile up duplicates. Decided rewrites (accepted /
    # rejected / edited) are preserved as history.
    db.table(_TABLE).delete().eq("match_id", body.match_id).eq(
        "status", "pending"
    ).execute()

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
    res = db.table(_TABLE).insert(payload).execute()
    if not res.data:
        raise HTTPException(status_code=500, detail="Failed to persist rewrites")

    records = [_row_to_record(r) for r in res.data]
    return RewriteGenerateResponse(rewrites=records)


@router.get("/by-match/{match_id}", response_model=list[RewriteRecord])
def list_by_match(match_id: str) -> list[RewriteRecord]:
    db = require_db()
    res = (
        db.table(_TABLE)
        .select("*")
        .eq("match_id", match_id)
        .order("created_at", desc=False)
        .execute()
    )
    return [_row_to_record(r) for r in (res.data or [])]


@router.patch("/{rewrite_id}", response_model=RewriteRecord)
def patch_rewrite(rewrite_id: str, body: RewritePatchBody) -> RewriteRecord:
    db = require_db()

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
        row = (
            db.table(_TABLE)
            .select("suggested_text")
            .eq("id", rewrite_id)
            .limit(1)
            .execute()
        )
        if not row.data:
            raise HTTPException(status_code=404, detail="Rewrite not found")
        update["final_text"] = row.data[0]["suggested_text"]
    elif body.status == "rejected":
        update["final_text"] = None
    elif body.status == "pending":
        update["final_text"] = None
        update["decided_at"] = None

    if body.status != "pending":
        update["decided_at"] = datetime.now(tz=timezone.utc).isoformat()

    res = db.table(_TABLE).update(update).eq("id", rewrite_id).execute()
    if not res.data:
        raise HTTPException(status_code=404, detail="Rewrite not found")
    return _row_to_record(res.data[0])
