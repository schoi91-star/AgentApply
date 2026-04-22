"""Extract plain text from a DOCX byte stream using python-docx."""
from __future__ import annotations

import io

import docx


def extract_text_from_docx(data: bytes) -> str:
    document = docx.Document(io.BytesIO(data))
    lines: list[str] = []

    for para in document.paragraphs:
        text = para.text.strip()
        if text:
            lines.append(text)

    # Tables are common in resumes (two-column layouts).
    for table in document.tables:
        for row in table.rows:
            for cell in row.cells:
                cell_text = cell.text.strip()
                if cell_text:
                    lines.append(cell_text)

    return "\n".join(lines).strip()
