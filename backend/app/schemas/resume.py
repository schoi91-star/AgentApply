"""Pydantic models for resume v1.0.

Matches `schemas/resume.json` and the schema described in PROJECT_CLAUDE.md:
every editable text block carries a stable `id`, a current `text`, and an
`original_text` preserved from the first parse.

The LLM returns the document *without* IDs / originals; `stamp_ids_and_originals`
fills them in server-side so IDs are deterministic and auditable.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated, List, Optional

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field

SCHEMA_VERSION = "1.0"


# The parser prompt asks the LLM to use null for missing strings, but several
# structural fields (role, company, institution, ...) are typed as required
# strings with "" default. If the LLM still emits null for one of those, coerce
# it rather than fail the whole resume parse.
def _none_to_empty(v: object) -> object:
    return "" if v is None else v


NullableStr = Annotated[str, BeforeValidator(_none_to_empty)]


class _Base(BaseModel):
    # Permissive on input: the LLM may return unknown fields; we accept and drop.
    model_config = ConfigDict(extra="ignore")


class Link(_Base):
    label: str
    url: str


class Contact(_Base):
    name: NullableStr = ""
    location: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    links: List[Link] = Field(default_factory=list)


class Summary(_Base):
    id: str = ""
    text: str
    original_text: str = ""


class EducationDetail(_Base):
    id: str = ""
    text: str
    original_text: str = ""


class Education(_Base):
    id: str = ""
    institution: NullableStr = ""
    degree: Optional[str] = None
    dates: Optional[str] = None
    status: Optional[str] = None
    details: List[EducationDetail] = Field(default_factory=list)


class Bullet(_Base):
    id: str = ""
    text: str
    original_text: str = ""
    tags: List[str] = Field(default_factory=list)
    metrics: List[str] = Field(default_factory=list)


class Experience(_Base):
    id: str = ""
    company: NullableStr = ""
    role: NullableStr = ""
    location: Optional[str] = None
    dates: Optional[str] = None
    context: Optional[str] = None
    bullets: List[Bullet] = Field(default_factory=list)


class Project(_Base):
    id: str = ""
    name: NullableStr = ""
    tagline: Optional[str] = None
    dates: Optional[str] = None
    links: List[Link] = Field(default_factory=list)
    bullets: List[Bullet] = Field(default_factory=list)
    tech_stack: List[str] = Field(default_factory=list)


class Skills(_Base):
    primary: List[str] = Field(default_factory=list)
    infrastructure: List[str] = Field(default_factory=list)
    ai_ml: List[str] = Field(default_factory=list)
    domain: List[str] = Field(default_factory=list)


class Certification(_Base):
    id: str = ""
    name: str
    issuer: Optional[str] = None
    date: Optional[str] = None


class ResumeMetadata(_Base):
    schema_version: str = SCHEMA_VERSION
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    source_file: Optional[str] = None
    parse_confidence: Optional[float] = None


class Resume(_Base):
    metadata: ResumeMetadata = Field(default_factory=ResumeMetadata)
    contact: Contact = Field(default_factory=Contact)
    summary: Optional[Summary] = None
    education: List[Education] = Field(default_factory=list)
    experience: List[Experience] = Field(default_factory=list)
    projects: List[Project] = Field(default_factory=list)
    skills: Skills = Field(default_factory=Skills)
    certifications: List[Certification] = Field(default_factory=list)


def _now_iso() -> str:
    return datetime.now(tz=timezone.utc).isoformat()


def stamp_ids_and_originals(
    resume: Resume, *, source_file: Optional[str] = None
) -> Resume:
    """Fill stable IDs and `original_text` fields in-place; set metadata.

    Idempotent: will not overwrite existing non-empty IDs or originals.
    Called immediately after LLM output on first parse.
    """
    # summary
    if resume.summary is not None:
        if not resume.summary.id:
            resume.summary.id = "summary_001"
        if not resume.summary.original_text:
            resume.summary.original_text = resume.summary.text

    # education
    for i, edu in enumerate(resume.education, start=1):
        if not edu.id:
            edu.id = f"edu_{i:03d}"
        for j, d in enumerate(edu.details, start=1):
            if not d.id:
                d.id = f"{edu.id}_d{j}"
            if not d.original_text:
                d.original_text = d.text

    # experience
    for i, exp in enumerate(resume.experience, start=1):
        if not exp.id:
            exp.id = f"exp_{i:03d}"
        for j, b in enumerate(exp.bullets, start=1):
            if not b.id:
                b.id = f"{exp.id}_b{j}"
            if not b.original_text:
                b.original_text = b.text

    # projects
    for i, proj in enumerate(resume.projects, start=1):
        if not proj.id:
            proj.id = f"proj_{i:03d}"
        for j, b in enumerate(proj.bullets, start=1):
            if not b.id:
                b.id = f"{proj.id}_b{j}"
            if not b.original_text:
                b.original_text = b.text

    # certifications
    for i, c in enumerate(resume.certifications, start=1):
        if not c.id:
            c.id = f"cert_{i:03d}"

    now = _now_iso()
    if not resume.metadata.created_at:
        resume.metadata.created_at = now
    resume.metadata.updated_at = now
    if source_file and not resume.metadata.source_file:
        resume.metadata.source_file = source_file
    if not resume.metadata.schema_version:
        resume.metadata.schema_version = SCHEMA_VERSION
    return resume


def refresh_updated_at(resume: Resume) -> Resume:
    resume.metadata.updated_at = _now_iso()
    return resume


def iter_editable_bullets(resume: Resume):
    """Yield (parent_id, bullet) for all bullets in experience + projects.

    Used by Match Scorer and Rewrite Agent to reason about every editable bullet.
    """
    for exp in resume.experience:
        for b in exp.bullets:
            yield exp.id, b
    for proj in resume.projects:
        for b in proj.bullets:
            yield proj.id, b
