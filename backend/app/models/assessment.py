from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import JSON, Boolean, Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models._common import new_id, utcnow


class AssessmentQuestion(Base):
    __tablename__ = "assessment_questions"
    id: Mapped[str] = mapped_column(String(10), primary_key=True)   # P-01 / Q-001
    version: Mapped[str] = mapped_column(String(30))
    kind: Mapped[str] = mapped_column(String(10))                   # profile | control
    section: Mapped[str] = mapped_column(String(80))
    sort_order: Mapped[int] = mapped_column(Integer)
    field: Mapped[str | None] = mapped_column(String(40), nullable=True)   # profile field name
    control_id: Mapped[str | None] = mapped_column(ForeignKey("compliance_controls.control_id"), nullable=True)
    text: Mapped[str] = mapped_column(Text)
    help_text: Mapped[str] = mapped_column(Text, default="")
    qtype: Mapped[str] = mapped_column(String(10))                  # single | multi | control
    options: Mapped[list] = mapped_column(JSON, default=list)       # [[value, label], ...]
    show_if: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class Assessment(Base):
    __tablename__ = "assessments"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    created_by: Mapped[str] = mapped_column(ForeignKey("organization_users.id"))
    name: Mapped[str] = mapped_column(String(200))
    questionnaire_version: Mapped[str] = mapped_column(String(30))
    control_set_version: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(20), default="draft")  # draft | in_progress | completed
    as_of_date: Mapped[date] = mapped_column(Date)  # date used to evaluate legal effective dates
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    result_snapshot: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class AssessmentResponse(Base):
    __tablename__ = "assessment_responses"
    __table_args__ = (UniqueConstraint("assessment_id", "question_id"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    assessment_id: Mapped[str] = mapped_column(ForeignKey("assessments.id", ondelete="CASCADE"), index=True)
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    question_id: Mapped[str] = mapped_column(ForeignKey("assessment_questions.id"))
    answer: Mapped[object] = mapped_column(JSON)       # string, or list of strings for multi
    evidence: Mapped[str | None] = mapped_column(String(20), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)   # PII-redacted free text
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class DataProcessingActivity(Base):
    """Description of a processing activity. Descriptions only: never store actual personal data."""
    __tablename__ = "data_processing_activities"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"), index=True)
    assessment_id: Mapped[str] = mapped_column(ForeignKey("assessments.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    purpose: Mapped[str] = mapped_column(Text)
    data_categories: Mapped[list] = mapped_column(JSON, default=list)
    lawful_ground: Mapped[str] = mapped_column(String(20), default="unsure")  # consent | legitimate_use | unsure
    storage_location: Mapped[str] = mapped_column(String(200), default="")
    retention_description: Mapped[str] = mapped_column(String(300), default="")
    recipients: Mapped[str] = mapped_column(String(300), default="")
    cross_border: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
