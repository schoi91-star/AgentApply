"""Render a Resume to a PDF byte stream via reportlab. ATS-friendly layout."""
from __future__ import annotations

import io
from html import escape

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    ListFlowable,
    ListItem,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
)

from app.schemas.resume import Resume


_MUTED = HexColor("#555555")


def _styles():
    base = getSampleStyleSheet()
    return {
        "name": ParagraphStyle(
            "name",
            parent=base["Title"],
            alignment=0,
            fontSize=18,
            spaceAfter=2,
            leading=22,
        ),
        "muted": ParagraphStyle(
            "muted",
            parent=base["Normal"],
            textColor=_MUTED,
            fontSize=9,
            spaceAfter=6,
            leading=12,
        ),
        "h2": ParagraphStyle(
            "h2",
            parent=base["Heading2"],
            fontSize=11,
            spaceBefore=10,
            spaceAfter=2,
            leading=14,
            textTransform=None,
        ),
        "role": ParagraphStyle(
            "role",
            parent=base["Normal"],
            fontSize=10.5,
            spaceAfter=1,
            leading=13,
        ),
        "body": ParagraphStyle(
            "body",
            parent=base["Normal"],
            fontSize=10,
            leading=13,
            spaceAfter=2,
        ),
    }


def _bullet(text: str, body_style) -> ListItem:
    return ListItem(Paragraph(escape(text), body_style), leftIndent=10)


def _headline(label: str, dates: str | None) -> str:
    # Escape user content, then insert HTML tags for reportlab's paragraph parser.
    label_html = f"<b>{escape(label)}</b>"
    if dates:
        return f"{label_html} <font color='#555555'>({escape(dates)})</font>"
    return label_html


def render_resume_to_pdf(resume: Resume) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=LETTER,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
        title=f"{resume.contact.name or 'Resume'} — tailored",
    )
    s = _styles()
    story = []

    # Header
    story.append(Paragraph(escape(resume.contact.name or "(No name)"), s["name"]))
    contact_bits: list[str] = []
    if resume.contact.location:
        contact_bits.append(escape(resume.contact.location))
    if resume.contact.email:
        contact_bits.append(escape(resume.contact.email))
    if resume.contact.phone:
        contact_bits.append(escape(resume.contact.phone))
    for link in resume.contact.links:
        if link.url:
            contact_bits.append(escape(link.url))
    if contact_bits:
        story.append(Paragraph(" &middot; ".join(contact_bits), s["muted"]))

    # Summary
    if resume.summary and resume.summary.text.strip():
        story.append(Paragraph("Summary", s["h2"]))
        story.append(Paragraph(escape(resume.summary.text), s["body"]))

    # Experience
    if resume.experience:
        story.append(Paragraph("Experience", s["h2"]))
        for exp in resume.experience:
            label = f"{exp.company} — {exp.role}".strip(" —") or "Role"
            story.append(Paragraph(_headline(label, exp.dates), s["role"]))
            sub_bits: list[str] = []
            if exp.location:
                sub_bits.append(escape(exp.location))
            if exp.context:
                sub_bits.append(escape(exp.context))
            if sub_bits:
                story.append(Paragraph(" &middot; ".join(sub_bits), s["muted"]))
            bullets = [_bullet(b.text, s["body"]) for b in exp.bullets if b.text.strip()]
            if bullets:
                story.append(ListFlowable(bullets, bulletType="bullet"))
            story.append(Spacer(1, 4))

    # Projects
    if resume.projects:
        story.append(Paragraph("Projects", s["h2"]))
        for proj in resume.projects:
            story.append(Paragraph(_headline(proj.name, proj.dates), s["role"]))
            if proj.tagline:
                story.append(Paragraph(escape(proj.tagline), s["muted"]))
            if proj.tech_stack:
                story.append(
                    Paragraph(
                        "Tech: " + escape(", ".join(proj.tech_stack)), s["muted"]
                    )
                )
            bullets = [_bullet(b.text, s["body"]) for b in proj.bullets if b.text.strip()]
            if bullets:
                story.append(ListFlowable(bullets, bulletType="bullet"))
            story.append(Spacer(1, 4))

    # Education
    if resume.education:
        story.append(Paragraph("Education", s["h2"]))
        for edu in resume.education:
            label = edu.institution or "Institution"
            if edu.degree:
                label = f"{label} — {edu.degree}"
            story.append(Paragraph(_headline(label, edu.dates), s["role"]))
            bullets = [_bullet(d.text, s["body"]) for d in edu.details if d.text.strip()]
            if bullets:
                story.append(ListFlowable(bullets, bulletType="bullet"))

    # Skills
    groups = [
        ("Primary", resume.skills.primary),
        ("Infrastructure", resume.skills.infrastructure),
        ("AI / ML", resume.skills.ai_ml),
        ("Domain", resume.skills.domain),
    ]
    if any(items for _, items in groups):
        story.append(Paragraph("Skills", s["h2"]))
        for label, items in groups:
            if items:
                story.append(
                    Paragraph(
                        f"<b>{escape(label)}:</b> {escape(', '.join(items))}",
                        s["body"],
                    )
                )

    # Certifications
    if resume.certifications:
        story.append(Paragraph("Certifications", s["h2"]))
        for c in resume.certifications:
            bits = [c.name]
            if c.issuer:
                bits.append(c.issuer)
            if c.date:
                bits.append(c.date)
            story.append(Paragraph(escape(" — ".join(bits)), s["body"]))

    doc.build(story)
    return buf.getvalue()
