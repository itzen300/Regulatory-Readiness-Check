from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import JSON, Date, DateTime, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models._common import new_id, utcnow


class RegulatoryDocument(Base):
    """Versioned regulatory content (Act sections, Rules, guidance). Global, not tenant data."""
    __tablename__ = "regulatory_documents"
    __table_args__ = (UniqueConstraint("document_name", "section_reference", "version"),)

    document_id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    document_name: Mapped[str] = mapped_column(String(200))
    document_type: Mapped[str] = mapped_column(String(40), index=True)  # Act | Rule | Notification | Platform Guidance
    section_reference: Mapped[str] = mapped_column(String(60), index=True)
    title: Mapped[str] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(80), index=True)
    content: Mapped[str] = mapped_column(Text)           # plain-language summary
    practical_note: Mapped[str] = mapped_column(Text, default="")
    keywords: Mapped[list] = mapped_column(JSON, default=list)
    source_url: Mapped[str] = mapped_column(String(500))
    publication_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    effective_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    version: Mapped[str] = mapped_column(String(60))
    review_status: Mapped[str] = mapped_column(String(40), default="draft_pending_legal_review")
    reviewed_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    last_updated: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class ComplianceControl(Base):
    """Maps legal provisions to practical organisational controls."""
    __tablename__ = "compliance_controls"

    control_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    domain: Mapped[str] = mapped_column(String(80), index=True)
    legal_refs: Mapped[list] = mapped_column(JSON)
    basis: Mapped[str] = mapped_column(String(20))  # statutory | rule | good_practice
    requirement: Mapped[str] = mapped_column(Text)
    applies_if: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    effective_date: Mapped[date] = mapped_column(Date)
    impact: Mapped[int] = mapped_column(Integer)  # 1-5, reflects penalty tier / harm, NOT a statutory rating
    evidence_examples: Mapped[list] = mapped_column(JSON, default=list)
    remediation: Mapped[str] = mapped_column(Text)
    phase: Mapped[str] = mapped_column(String(10))  # 0-30 | 30-90 | 90-180
    owner_suggestion: Mapped[str] = mapped_column(String(80), default="")
    review_status: Mapped[str] = mapped_column(String(40), default="draft_pending_legal_review")
    version: Mapped[str] = mapped_column(String(40))
