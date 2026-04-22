"""Export routes: tailored resume → DOCX or PDF."""
from __future__ import annotations

import logging
import re
from typing import Literal
from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel

from app.db import require_db
from app.schemas.resume import Resume
from app.schemas.rewrite import RewriteRecord
from app.services.docx_export import render_resume_to_docx
from app.services.pdf_export import render_resume_to_pdf
from app.services.resume_merge import apply_accepted_rewrites

router = APIRouter()
log = logging.getLogger(__name__)


class ExportBody(BaseModel):
    resume_id: str
    match_id: str


def _safe_filename(name: str, *, ext: str) -> str:
    base = re.sub(r"[^A-Za-z0-9._-]+", "_", (name or "resume").strip())
    if not base or base == "_":
        base = "resume"
    # Clip so a pathological contact.name can't produce a 10 KB header value.
    return f"{base[:80]}_tailored.{ext}"


def _utf8_filename(name: str, *, ext: str) -> str:
    cleaned = (name or "resume").strip() or "resume"
    return f"{cleaned[:80]}_tailored.{ext}"


def _disposition(raw_name: str, *, ext: str) -> str:
    """RFC 5987 Content-Disposition header.

    Browsers prefer `filename*=UTF-8''<quoted>` and fall back to `filename=` if
    they can't parse the extended form. Offering both keeps Korean/Japanese
    names intact without breaking older clients.
    """
    ascii_part = _safe_filename(raw_name, ext=ext)
    utf8_part = quote(_utf8_filename(raw_name, ext=ext), safe="")
    return f"attachment; filename=\"{ascii_part}\"; filename*=UTF-8''{utf8_part}"


def _load_assembled(body: ExportBody) -> tuple[Resume, str]:
    db = require_db()

    r_res = db.table("resumes").select("json").eq("id", body.resume_id).limit(1).execute()
    if not r_res.data:
        raise HTTPException(status_code=404, detail="Resume not found")
    resume = Resume.model_validate(r_res.data[0]["json"])

    m_res = db.table("matches").select("id, resume_id").eq("id", body.match_id).limit(1).execute()
    if not m_res.data:
        raise HTTPException(status_code=404, detail="Match not found")
    if str(m_res.data[0]["resume_id"]) != body.resume_id:
        raise HTTPException(
            status_code=400,
            detail="Match does not belong to the provided resume",
        )

    rw_res = (
        db.table("rewrites")
        .select("*")
        .eq("match_id", body.match_id)
        .in_("status", ["accepted", "edited"])
        .execute()
    )
    rewrites = [RewriteRecord.model_validate(r) for r in (rw_res.data or [])]
    apply_accepted_rewrites(resume, rewrites)
    name = resume.contact.name or "resume"
    log.info(
        "Export: resume=%s match=%s applied_rewrites=%d",
        body.resume_id,
        body.match_id,
        len(rewrites),
    )
    return resume, name


@router.post("/docx")
def export_docx(body: ExportBody) -> Response:
    resume, name = _load_assembled(body)
    data = render_resume_to_docx(resume)
    return Response(
        content=data,
        media_type=(
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        ),
        headers={"Content-Disposition": _disposition(name, ext="docx")},
    )


@router.post("/pdf")
def export_pdf(body: ExportBody) -> Response:
    resume, name = _load_assembled(body)
    data = render_resume_to_pdf(resume)
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": _disposition(name, ext="pdf")},
    )


# A diagnostic preview of the assembled resume JSON — useful in the UI for
# users who want to sanity-check the merge before downloading.
class PreviewResponse(BaseModel):
    resume: Resume
    applied_rewrite_count: int


@router.post("/preview", response_model=PreviewResponse)
def preview(body: ExportBody) -> PreviewResponse:
    resume, _ = _load_assembled(body)
    db = require_db()
    rw_res = (
        db.table("rewrites")
        .select("id")
        .eq("match_id", body.match_id)
        .in_("status", ["accepted", "edited"])
        .execute()
    )
    return PreviewResponse(
        resume=resume, applied_rewrite_count=len(rw_res.data or [])
    )


# Export from the frontend uses POST (JSON body, returns a file). Some browsers
# complain about streaming downloads from fetch; the frontend constructs a
# Blob from the response and triggers a client-side download, so POST is fine.


# Supported literal export kinds to keep future additions explicit.
ExportKind = Literal["docx", "pdf"]
