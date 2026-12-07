from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import distinct, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.models.knowledge import ComplianceControl, RegulatoryDocument
from app.schemas.common import ControlOut, DocumentOut
from app.services.knowledge.service import search_documents

router = APIRouter(prefix="/knowledge", tags=["knowledge"])  # public, read-only, no tenant data


@router.get("/documents", response_model=list[DocumentOut])
def documents(q: str = Query("", max_length=200), type: str | None = None, category: str | None = None,
              limit: int = Query(50, ge=1, le=200), db: Session = Depends(get_db)):
    return search_documents(db, q, doc_type=type, category=category, limit=limit)


@router.get("/documents/{document_id}", response_model=DocumentOut)
def document(document_id: str, db: Session = Depends(get_db)):
    d = db.get(RegulatoryDocument, document_id)
    if not d:
        raise HTTPException(404, "Not found")
    return d


@router.get("/categories")
def categories(db: Session = Depends(get_db)):
    return sorted(db.scalars(select(distinct(RegulatoryDocument.category))))


@router.get("/controls", response_model=list[ControlOut])
def controls(domain: str | None = None, db: Session = Depends(get_db)):
    stmt = select(ComplianceControl).order_by(ComplianceControl.control_id)
    if domain:
        stmt = stmt.where(ComplianceControl.domain == domain)
    return list(db.scalars(stmt))


@router.get("/timeline")
def timeline():
    """Commencement phases with live countdown."""
    today = date.today()
    phases = [
        ("2025-11-13", "Board constitution, definitions (Rules 1, 2, 17-21)"),
        ("2026-11-13", "Consent Manager registration (Rule 4)"),
        (get_settings().core_commencement.isoformat(), "Core obligations: notice, consent, security safeguards, breach, erasure, rights, children, SDF, cross-border (Rules 3, 5-16, 22, 23)"),
    ]
    return [{"date": d, "description": t, "in_force": date.fromisoformat(d) <= today,
             "days_remaining": max((date.fromisoformat(d) - today).days, 0)} for d, t in phases]
