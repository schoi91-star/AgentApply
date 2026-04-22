"""JD analyzer routes."""
from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from app.agents.jd_analyzer import analyze_jd_text
from app.db import require_db
from app.rate_limit import limiter
from app.schemas.jd import JDStructured

router = APIRouter()
log = logging.getLogger(__name__)

_TABLE = "jds"

# Cap raw JD input size. JDs rarely exceed 10 KB; 64 KB is a comfortable upper
# bound that still blocks someone pasting a whole book into the textarea.
_MAX_RAW_LEN = 64 * 1024


class JDCreateBody(BaseModel):
    text: str = Field(min_length=10)


class JDRecord(BaseModel):
    id: str
    raw_text: str
    structured: JDStructured
    created_at: str | None = None


class JDSummary(BaseModel):
    id: str
    role_title: str | None = None
    company_name: str | None = None
    created_at: str | None = None


def _row_to_record(row: dict[str, Any]) -> JDRecord:
    return JDRecord(
        id=str(row["id"]),
        raw_text=row.get("raw_text") or "",
        structured=JDStructured.model_validate(row.get("structured") or {}),
        created_at=row.get("created_at"),
    )


@router.post("", response_model=JDRecord)
@limiter.limit("12/minute")
def create_jd(request: Request, body: JDCreateBody) -> JDRecord:
    text = body.text.strip()
    if len(text) > _MAX_RAW_LEN:
        raise HTTPException(status_code=413, detail="JD text too long")

    structured = analyze_jd_text(text)

    db = require_db()
    payload = {
        "raw_text": text,
        "structured": structured.model_dump(mode="json"),
    }
    res = db.table(_TABLE).insert(payload).execute()
    if not res.data:
        raise HTTPException(status_code=500, detail="Failed to persist JD")
    return _row_to_record(res.data[0])


@router.get("/{jd_id}", response_model=JDRecord)
def get_jd(jd_id: str) -> JDRecord:
    db = require_db()
    res = db.table(_TABLE).select("*").eq("id", jd_id).limit(1).execute()
    if not res.data:
        raise HTTPException(status_code=404, detail="JD not found")
    return _row_to_record(res.data[0])


@router.get("", response_model=list[JDSummary])
def list_jds() -> list[JDSummary]:
    db = require_db()
    res = (
        db.table(_TABLE)
        .select("id, structured, created_at")
        .order("created_at", desc=True)
        .limit(50)
        .execute()
    )
    out: list[JDSummary] = []
    for row in res.data or []:
        s = row.get("structured") or {}
        out.append(
            JDSummary(
                id=str(row["id"]),
                role_title=s.get("role_title"),
                company_name=s.get("company_name"),
                created_at=row.get("created_at"),
            )
        )
    return out
