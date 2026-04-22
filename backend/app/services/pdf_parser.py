"""Extract plain text from a PDF byte stream using pdfplumber."""
from __future__ import annotations

import io
import logging

import pdfplumber

log = logging.getLogger(__name__)


def extract_text_from_pdf(data: bytes) -> str:
    parts: list[str] = []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for page in pdf.pages:
            try:
                txt = page.extract_text() or ""
            except Exception:
                log.exception("pdfplumber page extraction failed; skipping page")
                continue
            if txt.strip():
                parts.append(txt)
    return "\n".join(parts).strip()
