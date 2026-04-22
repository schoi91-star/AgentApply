"""Domain exception for failures inside the PDF/DOCX parsers.

Routes translate this to 400 instead of letting it bubble up as 500.
"""
from __future__ import annotations


class DocumentParseError(Exception):
    """Raised when a PDF or DOCX cannot be decoded into plain text."""
