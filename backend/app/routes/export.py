"""Export routes: tailored resume → DOCX or PDF."""
from __future__ import annotations

import logging
import re
from typing import Literal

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
    return f"{base}_tailored.{ext}"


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
    filename = _safe_filename(name, ext="docx")
    return Response(
        content=data,
        media_type=(
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        ),
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/pdf")
def export_pdf(body: ExportBody) -> Response:
    resume, name = _load_assembled(body)
    data = render_resume_to_pdf(resume)
    filename = _safe_filename(name, ext="pdf")
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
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
