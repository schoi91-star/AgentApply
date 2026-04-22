"""Pydantic models for Job Description analysis."""
from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class _Base(BaseModel):
    model_config = ConfigDict(extra="ignore")


class JDStructured(_Base):
    company_name: Optional[str] = None
    role_title: Optional[str] = None
    seniority_level: Optional[str] = None
    required_skills: List[str] = Field(default_factory=list)
    preferred_skills: List[str] = Field(default_factory=list)
    responsibilities: List[str] = Field(default_factory=list)
    domain_tags: List[str] = Field(default_factory=list)
    keywords_for_ats: List[str] = Field(default_factory=list)
