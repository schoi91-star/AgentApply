"""Resume upload / fetch / edit routes."""
# Intentionally NOT using `from __future__ import annotations`:
# slowapi's decorator combined with FastAPI's dependency-analysis on an
# UploadFile parameter trips over string-form annotations. Eager evaluation
# keeps FastAPI's `get_type_hints` happy.
import logging
from typing import Any, Optional

from fastapi import APIRouter, File, HTTPException, Request, UploadFile
from pydantic import BaseModel, ValidationError
from app.agents.resume_parser import parse_resume_text
from app.config import get_settings
from app.db import require_db
from app.rate_limit import limiter
from app.schemas.resume import Resume, refresh_updated_at
from app.services.docx_parser import extract_text_from_docx
from app.services.document_errors import DocumentParseError
from app.services.file_validation import detect_and_validate
from app.services.pdf_parser import extract_text_from_pdf

router = APIRouter()
log = logging.getLogger(__name__)

_TABLE = "resumes"

# Cap extracted text sent to the LLM. A 5 MB text-heavy PDF can produce
# hundreds of thousands of characters, which would blow out the context
# window and the bill before the model returns an error.
_MAX_RESUME_TEXT_CHARS = 80_000


class ResumeRecord(BaseModel):
    id: str
    source_file: str | None = None
    resume: Resume
    created_at: str | None = None
    updated_at: str | None = None


class ResumePatchBody(BaseModel):
    resume: dict[str, Any]


def _row_to_record(row: dict[str, Any]) -> ResumeRecord:
    try:
        resume = Resume.model_validate(row["json"])
    except ValidationError as e:
        log.warning("Stored resume %s failed validation: %s", row.get("id"), e)
        raise HTTPException(status_code=500, detail="Stored resume is invalid") from e
    return ResumeRecord(
        id=str(row["id"]),
        source_file=row.get("source_file"),
        resume=resume,
        created_at=row.get("created_at"),
        updated_at=row.get("updated_at"),
    )


@router.post("/upload", response_model=ResumeRecord)
@limiter.limit("8/minute")
async def upload_resume(
    request: Request, file: UploadFile = File(...)
) -> ResumeRecord:
    settings = get_settings()

    # Early size gate: reject oversize uploads before we pull everything into
    # memory. `UploadFile.size` is populated from the Content-Length header.
    if file.size is not None and file.size > settings.max_upload_bytes:
        raise HTTPException(
            status_code=413,
            detail=(
                f"File too large (max {settings.max_upload_mb} MB, "
                f"got {file.size // (1024 * 1024)} MB)"
            ),
        )

    data = await file.read()
    file_kind = detect_and_validate(file, data, max_bytes=settings.max_upload_bytes)
    log.info(
        "Resume upload accepted: %s (%s, %d bytes)",
        file.filename,
        file_kind,
        len(data),
    )

    try:
        if file_kind == "pdf":
            text = extract_text_from_pdf(data)
        else:
            text = extract_text_from_docx(data)
    except DocumentParseError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e

    if not text or len(text.strip()) < 50:
        raise HTTPException(
            status_code=400,
            detail=(
                "Could not extract readable text from the document. "
                "If this is a scanned PDF, try a text-based export."
            ),
        )

    if len(text) > _MAX_RESUME_TEXT_CHARS:
        log.warning(
            "Resume text truncated: %d -> %d chars",
            len(text),
            _MAX_RESUME_TEXT_CHARS,
        )
        text = text[:_MAX_RESUME_TEXT_CHARS]

    try:
        resume = parse_resume_text(text, source_file=file.filename)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e

    db = require_db()
    payload = {
        "json": resume.model_dump(mode="json"),
        "source_file": file.filename,
    }
    res = db.table(_TABLE).insert(payload).execute()
    if not res.data:
        raise HTTPException(status_code=500, detail="Failed to persist resume")

    return _row_to_record(res.data[0])


@router.get("/{resume_id}", response_model=ResumeRecord)
def get_resume(resume_id: str) -> ResumeRecord:
    db = require_db()
    res = db.table(_TABLE).select("*").eq("id", resume_id).limit(1).execute()
    if not res.data:
        raise HTTPException(status_code=404, detail="Resume not found")
    return _row_to_record(res.data[0])


@router.patch("/{resume_id}", response_model=ResumeRecord)
def patch_resume(resume_id: str, body: ResumePatchBody) -> ResumeRecord:
    try:
        resume = Resume.model_validate(body.resume)
    except ValidationError as e:
        raise HTTPException(status_code=400, detail=e.errors()) from e

    refresh_updated_at(resume)
    db = require_db()
    payload = {"json": resume.model_dump(mode="json")}
    res = (
        db.table(_TABLE)
        .update(payload)
        .eq("id", resume_id)
        .execute()
    )
    if not res.data:
        raise HTTPException(status_code=404, detail="Resume not found")
    return _row_to_record(res.data[0])


class ResumeSummary(BaseModel):
    id: str
    source_file: str | None = None
    name: str | None = None
    created_at: str | None = None
    updated_at: str | None = None


@router.get("", response_model=list[ResumeSummary])
def list_resumes() -> list[ResumeSummary]:
    """Recent resumes for the picker. Uses a PostgREST jsonb alias so we don't
    fetch the full resume document just to read `contact.name`.
    """
    db = require_db()
    res = (
        db.table(_TABLE)
        .select(
            "id, source_file, created_at, updated_at, name:json->contact->>name"
        )
        .order("created_at", desc=True)
        .limit(50)
        .execute()
    )
    out: list[ResumeSummary] = []
    for row in res.data or []:
        out.append(
            ResumeSummary(
                id=str(row["id"]),
                source_file=row.get("source_file"),
                name=row.get("name"),
                created_at=row.get("created_at"),
                updated_at=row.get("updated_at"),
            )
        )
    return out
