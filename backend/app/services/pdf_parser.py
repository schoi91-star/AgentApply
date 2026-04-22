"""Extract plain text from a PDF byte stream using pdfplumber."""
from __future__ import annotations

import io
import logging

import pdfplumber

from app.services.document_errors import DocumentParseError

log = logging.getLogger(__name__)


def extract_text_from_pdf(data: bytes) -> str:
    parts: list[str] = []
    try:
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            for page in pdf.pages:
                try:
                    txt = page.extract_text() or ""
                except Exception:
                    log.exception("pdfplumber page extraction failed; skipping page")
                    continue
                if txt.strip():
                    parts.append(txt)
    except Exception as e:
        # pdfplumber wraps pdfminer.six errors as a variety of types; the only
        # thing the route handler cares about is "this file is unusable".
        raise DocumentParseError(
            "Could not decode PDF. The file may be corrupt or password-protected."
        ) from e
    return "\n".join(parts).strip()
