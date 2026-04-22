"""Pydantic models for the Match Scorer."""
from __future__ import annotations

from typing import List

from pydantic import BaseModel, ConfigDict, Field

# Rubric: dimension_key -> (label, max_points). Sum of max_points == 100.
DIMENSIONS: list[tuple[str, str, int]] = [
    ("technical_stack", "Technical stack match", 30),
    ("seniority_fit", "Experience level / seniority fit", 20),
    ("domain_relevance", "Domain relevance", 20),
    ("project_similarity", "Project similarity to JD responsibilities", 20),
    ("soft_requirements", "Soft requirements / nice-to-haves", 10),
]
DIMENSION_KEYS = [k for k, _, _ in DIMENSIONS]
DIMENSION_MAX = {k: m for k, _, m in DIMENSIONS}
DIMENSION_LABEL = {k: lbl for k, lbl, _ in DIMENSIONS}
assert sum(m for _, _, m in DIMENSIONS) == 100, "dimension weights must sum to 100"


class _Base(BaseModel):
    model_config = ConfigDict(extra="ignore")


class DimensionScore(_Base):
    key: str
    label: str = ""
    max_points: int = 0
    raw_score: float = Field(..., ge=0.0, le=1.0)
    weighted_score: float = Field(..., ge=0.0)
    justification: str = ""
    contributing_bullet_ids: List[str] = Field(default_factory=list)


class MatchBreakdown(_Base):
    dimensions: List[DimensionScore]
    total: float = Field(..., ge=0.0, le=100.0)


class MatchRecord(_Base):
    id: str
    resume_id: str
    jd_id: str
    score: float
    dimensions: List[DimensionScore]
    created_at: str | None = None
