"""Render a Resume to a DOCX byte stream. Clean single-column, ATS-readable."""
from __future__ import annotations

import io

from docx import Document
from docx.enum.text import WD_PARAGRAPH_ALIGNMENT
from docx.shared import Pt, RGBColor

from app.schemas.resume import Resume


_MUTED = RGBColor(0x55, 0x55, 0x55)


def _add_heading(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(2)
    run = p.add_run(text.upper())
    run.bold = True
    run.font.size = Pt(11)
    # A horizontal rule feels heavy for ATS; a thin label line instead.


def _add_body(doc: Document, text: str, *, muted: bool = False, bold: bool = False) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    run = p.add_run(text)
    run.font.size = Pt(10)
    run.bold = bold
    if muted:
        run.font.color.rgb = _MUTED


def _add_bullet(doc: Document, text: str) -> None:
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    for run in p.runs:
        run.font.size = Pt(10)
    if not p.runs:
        run = p.add_run(text)
        run.font.size = Pt(10)
    else:
        # Replace placeholder run with actual text (python-docx sets empty run)
        for r in p.runs:
            r.text = ""
        run = p.runs[0]
        run.text = text
        run.font.size = Pt(10)


def render_resume_to_docx(resume: Resume) -> bytes:
    doc = Document()

    # Page margins
    for section in doc.sections:
        section.left_margin = section.right_margin = Pt(54)
        section.top_margin = section.bottom_margin = Pt(54)

    # Header: name + contact line
    name = resume.contact.name or "(No name)"
    title = doc.add_paragraph()
    title.alignment = WD_PARAGRAPH_ALIGNMENT.LEFT
    run = title.add_run(name)
    run.bold = True
    run.font.size = Pt(18)

    contact_bits: list[str] = []
    if resume.contact.location:
        contact_bits.append(resume.contact.location)
    if resume.contact.email:
        contact_bits.append(resume.contact.email)
    if resume.contact.phone:
        contact_bits.append(resume.contact.phone)
    for link in resume.contact.links:
        if link.url:
            contact_bits.append(link.url)
    if contact_bits:
        _add_body(doc, " · ".join(contact_bits), muted=True)

    # Summary
    if resume.summary and resume.summary.text.strip():
        _add_heading(doc, "Summary")
        _add_body(doc, resume.summary.text)

    # Experience
    if resume.experience:
        _add_heading(doc, "Experience")
        for exp in resume.experience:
            headline = f"{exp.company} — {exp.role}".strip(" —")
            if exp.dates:
                headline = f"{headline}  ({exp.dates})"
            _add_body(doc, headline, bold=True)
            sub_bits: list[str] = []
            if exp.location:
                sub_bits.append(exp.location)
            if exp.context:
                sub_bits.append(exp.context)
            if sub_bits:
                _add_body(doc, " · ".join(sub_bits), muted=True)
            for b in exp.bullets:
                if b.text.strip():
                    _add_bullet(doc, b.text)
            doc.add_paragraph()  # spacer

    # Projects
    if resume.projects:
        _add_heading(doc, "Projects")
        for proj in resume.projects:
            headline = proj.name
            if proj.dates:
                headline = f"{headline}  ({proj.dates})"
            _add_body(doc, headline, bold=True)
            if proj.tagline:
                _add_body(doc, proj.tagline, muted=True)
            if proj.tech_stack:
                _add_body(doc, "Tech: " + ", ".join(proj.tech_stack), muted=True)
            for b in proj.bullets:
                if b.text.strip():
                    _add_bullet(doc, b.text)
            doc.add_paragraph()

    # Education
    if resume.education:
        _add_heading(doc, "Education")
        for edu in resume.education:
            headline = edu.institution
            if edu.degree:
                headline = f"{headline} — {edu.degree}"
            if edu.dates:
                headline = f"{headline}  ({edu.dates})"
            _add_body(doc, headline, bold=True)
            for d in edu.details:
                if d.text.strip():
                    _add_bullet(doc, d.text)

    # Skills
    groups = [
        ("Primary", resume.skills.primary),
        ("Infrastructure", resume.skills.infrastructure),
        ("AI / ML", resume.skills.ai_ml),
        ("Domain", resume.skills.domain),
    ]
    if any(items for _, items in groups):
        _add_heading(doc, "Skills")
        for label, items in groups:
            if items:
                _add_body(doc, f"{label}: " + ", ".join(items))

    # Certifications
    if resume.certifications:
        _add_heading(doc, "Certifications")
        for c in resume.certifications:
            bits = [c.name]
            if c.issuer:
                bits.append(c.issuer)
            if c.date:
                bits.append(c.date)
            _add_body(doc, " — ".join(bits))

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
