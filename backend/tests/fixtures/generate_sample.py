"""Generate a placeholder sample_resume.pdf using reportlab (pure Python).

Run once to (re)produce the fixture:
    python backend/tests/fixtures/generate_sample.py

The fixture is pure placeholder content for manual testing — no real user info.
"""
from __future__ import annotations

from pathlib import Path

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

HERE = Path(__file__).parent
OUT = HERE / "sample_resume.pdf"


def build() -> None:
    doc = SimpleDocTemplate(
        str(OUT),
        pagesize=LETTER,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
        title="Sample Resume",
    )
    styles = getSampleStyleSheet()
    name_style = ParagraphStyle(
        "name", parent=styles["Title"], alignment=0, fontSize=18, spaceAfter=4
    )
    muted = ParagraphStyle(
        "muted", parent=styles["Normal"], textColor="#555555", fontSize=9, spaceAfter=8
    )
    h2 = ParagraphStyle(
        "h2",
        parent=styles["Heading2"],
        fontSize=12,
        spaceBefore=10,
        spaceAfter=4,
        borderPadding=2,
    )
    role_style = ParagraphStyle(
        "role", parent=styles["Normal"], fontSize=11, spaceAfter=2
    )
    body = ParagraphStyle("body", parent=styles["Normal"], fontSize=10, leading=13)

    def bullet(text: str) -> ListItem:
        return ListItem(Paragraph(text, body), leftIndent=10, bulletColor="#333")

    story = []
    story.append(Paragraph("Jamie Sample", name_style))
    story.append(
        Paragraph(
            "Seoul, South Korea &middot; jamie.sample@example.com "
            "&middot; github.com/jamiesample",
            muted,
        )
    )

    story.append(Paragraph("Summary", h2))
    story.append(
        Paragraph(
            "Full-stack engineer with 6 years of experience shipping data-heavy "
            "products. Most recently led LLM integration for a document QA "
            "service serving 40k monthly users.",
            body,
        )
    )

    story.append(Paragraph("Experience", h2))
    story.append(
        Paragraph(
            "<b>Acme Data Co &mdash; Senior Software Engineer</b> "
            "<font color='#555555'>(2022-05 / present)</font>",
            role_style,
        )
    )
    story.append(Paragraph("Seoul, KR &mdash; document QA product team.", muted))
    story.append(
        ListFlowable(
            [
                bullet(
                    "Cut retrieval latency 60% by replacing a naive BM25 lookup "
                    "with a hybrid dense+sparse index."
                ),
                bullet(
                    "Built a multi-agent evaluation harness adopted by three "
                    "downstream teams, reducing regression triage time from 2 "
                    "days to 3 hours."
                ),
                bullet(
                    "Designed a caching layer that dropped Anthropic API spend "
                    "by 35% while keeping P95 latency under 800ms."
                ),
            ],
            bulletType="bullet",
        )
    )
    story.append(Spacer(1, 6))
    story.append(
        Paragraph(
            "<b>Bluewave Analytics &mdash; Software Engineer</b> "
            "<font color='#555555'>(2019-03 / 2022-04)</font>",
            role_style,
        )
    )
    story.append(
        ListFlowable(
            [
                bullet(
                    "Shipped a Postgres-backed ingestion pipeline processing 2B "
                    "rows/day with a 99.95% on-time SLA."
                ),
                bullet(
                    "Migrated a monolithic Django service to eight smaller "
                    "FastAPI services with zero customer-visible downtime."
                ),
            ],
            bulletType="bullet",
        )
    )

    story.append(Paragraph("Projects", h2))
    story.append(
        Paragraph(
            "<b>AgentApply</b> <font color='#555555'>(2026-04 / present)</font>",
            role_style,
        )
    )
    story.append(
        Paragraph("Multi-agent resume/JD matcher with card-stack rewrite UI.", body)
    )
    story.append(
        ListFlowable(
            [
                bullet(
                    "Designed a 4-agent pipeline (parse / analyze / score / "
                    "rewrite) with persisted per-bullet decision history for "
                    "later prompt tuning."
                ),
                bullet(
                    "Shipped a React card-stack UI with inline diff that lets "
                    "reviewers accept, reject, or edit each LLM suggestion."
                ),
            ],
            bulletType="bullet",
        )
    )

    story.append(Paragraph("Education", h2))
    story.append(
        Paragraph(
            "<b>Seoul National University &mdash; B.S. Computer Science</b> "
            "<font color='#555555'>(2013-03 / 2017-02)</font>",
            role_style,
        )
    )
    story.append(
        Paragraph(
            "GPA 3.8 / 4.3; thesis on retrieval-augmented generation.", body
        )
    )

    story.append(Paragraph("Skills", h2))
    story.append(
        Paragraph(
            "<b>Primary:</b> Python, TypeScript, SQL, React, FastAPI<br/>"
            "<b>Infrastructure:</b> Postgres, Supabase, Docker, DigitalOcean, "
            "Caddy<br/>"
            "<b>AI / ML:</b> Claude API, RAG, evaluation harnesses, prompt "
            "tuning<br/>"
            "<b>Domain:</b> Document QA, information retrieval, observability",
            body,
        )
    )

    doc.build(story)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    build()
