"""Upload validation: size + content-type + magic bytes.

Global rule: enforce max size and reject anything that isn't PDF or DOCX
by content-type AND magic bytes.
"""
from __future__ import annotations

from fastapi import HTTPException, UploadFile

PDF_MAGIC = b"%PDF-"
# DOCX is a ZIP container; the real check also confirms content-type.
ZIP_MAGIC = b"PK\x03\x04"

PDF_CONTENT_TYPES = {"application/pdf", "application/x-pdf"}
DOCX_CONTENT_TYPES = {
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    # Some browsers/tools send these for .docx; still require matching magic.
    "application/zip",
    "application/octet-stream",
}


def _ext_of(filename: str) -> str:
    if not filename:
        return ""
    name = filename.lower()
    if name.endswith(".pdf"):
        return "pdf"
    if name.endswith(".docx"):
        return "docx"
    return ""


def detect_and_validate(
    upload: UploadFile, data: bytes, *, max_bytes: int
) -> str:
    """Return 'pdf' or 'docx'. Raises HTTP 400/413 on any mismatch."""
    if not data:
        raise HTTPException(status_code=400, detail="Empty file")
    if len(data) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File too large (max {max_bytes // (1024 * 1024)} MB)",
        )

    content_type = (upload.content_type or "").lower()
    ext = _ext_of(upload.filename or "")

    # PDF path
    if data.startswith(PDF_MAGIC):
        if content_type in PDF_CONTENT_TYPES or (
            ext == "pdf" and content_type in {"", "application/octet-stream"}
        ):
            return "pdf"
        raise HTTPException(
            status_code=400,
            detail="PDF magic bytes present but content-type does not match",
        )

    # DOCX path — must be a zip AND be declared as docx (ext or content-type)
    if data.startswith(ZIP_MAGIC):
        declares_docx = (
            content_type
            == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        ) or (ext == "docx" and content_type in DOCX_CONTENT_TYPES)
        if declares_docx:
            return "docx"
        raise HTTPException(
            status_code=400,
            detail=(
                "Zip file detected but not declared as a DOCX "
                "(expected .docx extension and matching content-type)"
            ),
        )

    raise HTTPException(
        status_code=400,
        detail="Unsupported file type. Upload a PDF or DOCX resume.",
    )
