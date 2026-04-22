"""Pydantic models for rewrite suggestions."""
from __future__ import annotations

from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict

RewriteStatus = Literal["pending", "accepted", "rejected", "edited"]
RewriteImpact = Literal["high", "medium", "low"]


class _Base(BaseModel):
    model_config = ConfigDict(extra="ignore")


class RewriteSuggestion(_Base):
    """LLM output before persistence."""

    bullet_id: str
    suggested_text: str
    rationale: str = ""
    impact: RewriteImpact = "medium"


class RewriteRecord(_Base):
    id: str
    match_id: str
    bullet_id: str
    original_text: str
    suggested_text: str
    rationale: Optional[str] = None
    impact: Optional[RewriteImpact] = None
    status: RewriteStatus
    final_text: Optional[str] = None
    created_at: Optional[str] = None
    decided_at: Optional[str] = None


class RewritePatchBody(_Base):
    status: RewriteStatus
    final_text: Optional[str] = None


class RewriteGenerateBody(_Base):
    match_id: str


class RewriteGenerateResponse(_Base):
    rewrites: List[RewriteRecord]
