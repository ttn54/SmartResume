"""Canonical ExperienceGraph, Tailoring, Diff, and ATS Scanner Pydantic models."""

from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel, Field, model_validator


def _new_node_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:8]}"


def _coerce_nulls(data: object, str_fields: tuple[str, ...], list_fields: tuple[str, ...] = ()) -> object:
    if isinstance(data, dict):
        cleaned = dict(data)
        for k in str_fields:
            if k in cleaned and cleaned[k] is None:
                cleaned[k] = ""
        for k in list_fields:
            if k in cleaned and cleaned[k] is None:
                cleaned[k] = []
        return cleaned
    return data


class WorkExperienceNode(BaseModel):
    node_id: str = Field(default_factory=lambda: _new_node_id("exp"))
    title: str
    company: str
    location: str = ""
    start_date: str = ""
    end_date: str = "Present"
    bullets: list[str] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    source: Literal["resume", "linkedin", "user"] = "user"

    @model_validator(mode="before")
    @classmethod
    def _clean_nulls(cls, data: object) -> object:
        return _coerce_nulls(
            data,
            ("title", "company", "location", "start_date", "end_date"),
            ("bullets", "skills"),
        )


class ProjectNode(BaseModel):
    node_id: str = Field(default_factory=lambda: _new_node_id("proj"))
    name: str
    date: str = ""
    url: str = ""
    tech_stack: list[str] = Field(default_factory=list)
    github_verified_tech: list[str] = Field(default_factory=list)
    bullets: list[str] = Field(default_factory=list)
    source: Literal["resume", "github", "website", "user"] = "user"

    @model_validator(mode="before")
    @classmethod
    def _clean_nulls(cls, data: object) -> object:
        return _coerce_nulls(
            data,
            ("name", "date", "url"),
            ("tech_stack", "github_verified_tech", "bullets"),
        )


class EducationNode(BaseModel):
    node_id: str = Field(default_factory=lambda: _new_node_id("edu"))
    institution: str
    degree: str
    location: str = ""
    start_date: str = ""
    end_date: str = ""
    coursework: list[str] = Field(default_factory=list)
    gpa: str = ""

    @model_validator(mode="before")
    @classmethod
    def _clean_nulls(cls, data: object) -> object:
        return _coerce_nulls(
            data,
            ("institution", "degree", "location", "start_date", "end_date", "gpa"),
            ("coursework",),
        )


class VerifiedSkill(BaseModel):
    name: str
    category: str = "General"
    source: Literal["resume", "github", "linkedin", "user", "manual"] = "user"

    @model_validator(mode="before")
    @classmethod
    def _clean_nulls(cls, data: object) -> object:
        return _coerce_nulls(data, ("name", "category"))


class ParsedContactInfo(BaseModel):
    full_name: str = ""
    email: str = ""
    phone: str = ""
    location: str = ""
    github_url: str = ""
    linkedin_url: str = ""
    portfolio_url: str = ""

    @model_validator(mode="before")
    @classmethod
    def _clean_nulls(cls, data: object) -> object:
        return _coerce_nulls(
            data,
            ("full_name", "phone", "location", "github_url", "linkedin_url", "portfolio_url"),
        )


class ExperienceGraphData(BaseModel):
    contact: ParsedContactInfo = Field(default_factory=ParsedContactInfo)
    summary: str = ""
    skills: list[VerifiedSkill] = Field(default_factory=list)
    work_experiences: list[WorkExperienceNode] = Field(default_factory=list)
    projects: list[ProjectNode] = Field(default_factory=list)
    educations: list[EducationNode] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def _clean_nulls(cls, data: object) -> object:
        if isinstance(data, dict) and data.get("contact") is None:
            data = {**data, "contact": {}}
        return _coerce_nulls(
            data,
            ("summary",),
            ("skills", "work_experiences", "projects", "educations", "certifications"),
        )

    def all_verified_skills_lower(self) -> set[str]:
        found: set[str] = set()
        for sk in self.skills:
            found.add(sk.name.lower())
        for proj in self.projects:
            for t in (*proj.tech_stack, *proj.github_verified_tech):
                found.add(t.lower())
        for exp in self.work_experiences:
            for s in exp.skills:
                found.add(s.lower())
        return found

    def all_node_ids(self) -> dict[str, str]:
        """Map node_id -> human-readable citation label."""
        labels: dict[str, str] = {}
        for exp in self.work_experiences:
            labels[exp.node_id] = f"Experience: {exp.title} @ {exp.company}"
        for proj in self.projects:
            suffix = " (Verified via GitHub)" if proj.github_verified_tech else ""
            labels[proj.node_id] = f"Project: {proj.name}{suffix}"
        for edu in self.educations:
            labels[edu.node_id] = f"Education: {edu.institution}"
        return labels


class TailoredBullet(BaseModel):
    text: str
    source_node_id: str
    original_text: str = ""
    added_keywords: list[str] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def _clean_nulls(cls, data: object) -> object:
        return _coerce_nulls(data, ("text", "source_node_id", "original_text"), ("added_keywords",))


class TailoredExperienceOut(BaseModel):
    source_node_id: str
    title: str
    company: str
    location: str = ""
    start_date: str = ""
    end_date: str = ""
    bullets: list[TailoredBullet] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def _clean_nulls(cls, data: object) -> object:
        return _coerce_nulls(
            data,
            ("source_node_id", "title", "company", "location", "start_date", "end_date"),
            ("bullets",),
        )


class TailoredProjectOut(BaseModel):
    source_node_id: str
    name: str
    date: str = ""
    url: str = ""
    tech_stack: list[str] = Field(default_factory=list)
    github_verified: bool = False
    relevance_score: int = 0
    bullets: list[TailoredBullet] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def _clean_nulls(cls, data: object) -> object:
        return _coerce_nulls(data, ("source_node_id", "name", "date", "url"), ("tech_stack", "bullets"))


class StudySkillItem(BaseModel):
    skill: str
    category: str = "Technical Skills"
    why_needed: str = ""
    study_focus: str = ""
    included_on_resume: bool = False

    @model_validator(mode="before")
    @classmethod
    def _clean_nulls(cls, data: object) -> object:
        return _coerce_nulls(data, ("skill", "category", "why_needed", "study_focus"))


class TailoredResumePayload(BaseModel):
    domain_detected: str = "general"
    tailor_mode: Literal["grounded", "stretch"] = "grounded"
    tailored_summary: str = ""
    skills_by_category: dict[str, list[str]] = Field(default_factory=dict)
    experiences: list[TailoredExperienceOut] = Field(default_factory=list)
    projects: list[TailoredProjectOut] = Field(default_factory=list)
    educations: list[EducationNode] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    study_checklist: list[StudySkillItem] = Field(default_factory=list)
    ats_score_before: int = 0
    ats_score_after: int = 0

    @model_validator(mode="before")
    @classmethod
    def _clean_nulls(cls, data: object) -> object:
        return _coerce_nulls(
            data,
            ("domain_detected", "tailored_summary"),
            ("experiences", "projects", "educations", "certifications", "missing_skills", "study_checklist"),
        )


class ResumeDiffItem(BaseModel):
    section: Literal["experience", "project", "summary"]
    source_node_id: str
    citation_label: str
    original_text: str
    tailored_text: str
    added_keywords: list[str] = Field(default_factory=list)
    verified: bool = True


class CoverLetterOutput(BaseModel):
    tone: Literal["professional", "friendly", "confident"] = "professional"
    subject_line: str = ""
    body: str


class ATSScanResult(BaseModel):
    score: int
    matched_keywords: list[str]
    missing_keywords: list[str]
    word_count: int
    issues: list[str]
    recommendations: list[str]
