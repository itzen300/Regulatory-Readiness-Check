from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.security import validate_password_strength


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---- auth
class RegisterIn(BaseModel):
    organization_name: str = Field(min_length=2, max_length=200)
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(max_length=128)
    industry: str | None = Field(default=None, max_length=60)

    @field_validator("password")
    @classmethod
    def _pw(cls, v):
        validate_password_strength(v)
        return v


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(ORM):
    id: str
    email: str
    full_name: str
    role: str
    org_id: str | None


class InternalUserIn(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(max_length=128)
    role: Literal["consultant", "platform_admin"] = "consultant"

    @field_validator("password")
    @classmethod
    def _pw(cls, v):
        validate_password_strength(v)
        return v


# ---- knowledge
class DocumentOut(ORM):
    document_id: str
    document_name: str
    document_type: str
    section_reference: str
    title: str
    category: str
    content: str
    practical_note: str
    keywords: list[str]
    source_url: str
    publication_date: date | None
    effective_date: date | None
    version: str
    review_status: str
    reviewed_by: str | None
    last_updated: datetime


class ControlOut(ORM):
    control_id: str
    title: str
    domain: str
    legal_refs: list[str]
    basis: str
    requirement: str
    effective_date: date
    impact: int
    evidence_examples: list[str]
    remediation: str
    phase: str
    owner_suggestion: str
    review_status: str


# ---- assessments
class AssessmentCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    as_of_date: date | None = None


class AssessmentOut(ORM):
    id: str
    name: str
    status: str
    as_of_date: date
    questionnaire_version: str
    control_set_version: str
    created_at: datetime
    completed_at: datetime | None


class ResponseIn(BaseModel):
    answer: str | list[str]
    evidence: Literal["documented", "informal", "none"] | None = None
    note: str | None = Field(default=None, max_length=1000)


class ActivityIn(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    purpose: str = Field(min_length=2, max_length=1000)
    data_categories: list[str] = Field(default_factory=list, max_length=20)
    lawful_ground: Literal["consent", "legitimate_use", "unsure"] = "unsure"
    storage_location: str = Field(default="", max_length=200)
    retention_description: str = Field(default="", max_length=300)
    recipients: str = Field(default="", max_length=300)
    cross_border: bool = False


class ActivityOut(ActivityIn, ORM):
    id: str


# ---- assistant
class AskIn(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    assessment_id: str | None = None


# ---- leads
class ConsultationIn(BaseModel):
    organization_name: str | None = Field(default=None, max_length=200)
    contact_name: str = Field(min_length=2, max_length=120)
    business_email: EmailStr
    industry: str | None = Field(default=None, max_length=60)
    assessment_id: str | None = None
    assistance_areas: list[str] = Field(min_length=1, max_length=10)
    preferred_contact: Literal["email", "phone", "video_call"] = "email"
    message: str | None = Field(default=None, max_length=1500)
    consent_to_share: bool
    share_assessment_summary: bool = False


class LeadStatusIn(BaseModel):
    status: str


class LeadNoteIn(BaseModel):
    note: str = Field(min_length=1, max_length=1500)


class LeadAssignIn(BaseModel):
    assigned_to: str | None
