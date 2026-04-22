"""Match Scorer routes."""
from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from app.agents.match_scorer import score_match
from app.db import require_db
from app.rate_limit import limiter
from app.schemas.jd import JDStructured
from app.schemas.match import DimensionScore, MatchRecord
from app.schemas.resume import Resume

router = APIRouter()
log = logging.getLogger(__name__)

_TABLE = "matches"


class MatchCreateBody(BaseModel):
    resume_id: str
    jd_id: str


def _row_to_record(row: dict[str, Any]) -> MatchRecord:
    dims_raw = row.get("dimensions") or []
    dims = [DimensionScore.model_validate(d) for d in dims_raw]
    return MatchRecord(
        id=str(row["id"]),
        resume_id=str(row["resume_id"]),
        jd_id=str(row["jd_id"]),
        score=float(row["score"]),
        dimensions=dims,
        created_at=row.get("created_at"),
    )


def _load_resume(db, resume_id: str) -> Resume:
    res = db.table("resumes").select("json").eq("id", resume_id).limit(1).execute()
    if not res.data:
        raise HTTPException(status_code=404, detail=f"Resume {resume_id} not found")
    return Resume.model_validate(res.data[0]["json"])


def _load_jd(db, jd_id: str) -> JDStructured:
    res = db.table("jds").select("structured").eq("id", jd_id).limit(1).execute()
    if not res.data:
        raise HTTPException(status_code=404, detail=f"JD {jd_id} not found")
    return JDStructured.model_validate(res.data[0]["structured"])


@router.post("", response_model=MatchRecord)
@limiter.limit("8/minute")
def create_match(request: Request, body: MatchCreateBody) -> MatchRecord:
    db = require_db()
    resume = _load_resume(db, body.resume_id)
    jd = _load_jd(db, body.jd_id)

    breakdown = score_match(resume, jd)

    payload = {
        "resume_id": body.resume_id,
        "jd_id": body.jd_id,
        "score": breakdown.total,
        "dimensions": [d.model_dump(mode="json") for d in breakdown.dimensions],
    }
    res = db.table(_TABLE).insert(payload).execute()
    if not res.data:
        raise HTTPException(status_code=500, detail="Failed to persist match")
    return _row_to_record(res.data[0])


@router.get("/{match_id}", response_model=MatchRecord)
def get_match(match_id: str) -> MatchRecord:
    db = require_db()
    res = db.table(_TABLE).select("*").eq("id", match_id).limit(1).execute()
    if not res.data:
        raise HTTPException(status_code=404, detail="Match not found")
    return _row_to_record(res.data[0])
