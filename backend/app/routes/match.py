"""Match Scorer routes."""
# Intentionally NOT using `from __future__ import annotations`:
# slowapi's @limiter.limit wraps the handler and, combined with FastAPI's
# dependency analysis, trips over string-form annotations — it ends up
# treating the Pydantic body model as a query parameter and returns 422.
import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from app import db
from app.agents.match_scorer import score_match
from app.rate_limit import limiter
from app.schemas.jd import JDStructured
from app.schemas.match import DimensionScore, MatchRecord
from app.schemas.resume import Resume

router = APIRouter()
log = logging.getLogger(__name__)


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


def _load_resume(resume_id: str) -> Resume:
    data = db.get_resume_json(resume_id)
    if data is None:
        raise HTTPException(status_code=404, detail=f"Resume {resume_id} not found")
    return Resume.model_validate(data)


def _load_jd(jd_id: str) -> JDStructured:
    data = db.get_jd_structured(jd_id)
    if data is None:
        raise HTTPException(status_code=404, detail=f"JD {jd_id} not found")
    return JDStructured.model_validate(data)


@router.post("", response_model=MatchRecord)
@limiter.limit("8/minute")
def create_match(request: Request, body: MatchCreateBody) -> MatchRecord:
    db.require_db()
    resume = _load_resume(body.resume_id)
    jd = _load_jd(body.jd_id)

    breakdown = score_match(resume, jd)

    row = db.insert_match(
        resume_id=body.resume_id,
        jd_id=body.jd_id,
        score=breakdown.total,
        dimensions=[d.model_dump(mode="json") for d in breakdown.dimensions],
    )
    return _row_to_record(row)


@router.get("/{match_id}", response_model=MatchRecord)
def get_match(match_id: str) -> MatchRecord:
    db.require_db()
    row = db.get_match_row(match_id)
    if not row:
        raise HTTPException(status_code=404, detail="Match not found")
    return _row_to_record(row)
