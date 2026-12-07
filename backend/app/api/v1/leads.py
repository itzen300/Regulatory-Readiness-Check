from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import audit
from app.core.database import get_db
from app.core.security import (ROLE_CONSULTANT, ROLE_PLATFORM_ADMIN, hash_password, redact_pii, require_client, require_roles)
from app.models.leads import ConsultationRequest, Lead, LeadActivityLog
from app.models.tenancy import User
from app.schemas.common import (ConsultationIn, InternalUserIn, LeadAssignIn, LeadNoteIn, LeadStatusIn, UserOut)
from app.services.leads import service as svc

router = APIRouter(tags=["leads"])
internal = require_roles(ROLE_CONSULTANT, ROLE_PLATFORM_ADMIN)
admin_only = require_roles(ROLE_PLATFORM_ADMIN)


# ---- client side
@router.post("/consultations", status_code=201)
def submit(body: ConsultationIn, request: Request, user=Depends(require_client), db: Session = Depends(get_db)):
    req, lead = svc.create_request(db, user, body)
    audit(db, "consultation.create", request=request, user=user, resource_type="lead", resource_id=lead.id,
          detail={"shared_summary": req.share_assessment_summary})
    return {"request_id": req.id, "lead_id": lead.id, "status": lead.status}


@router.get("/consultations")
def my_requests(user=Depends(require_client), db: Session = Depends(get_db)):
    rows = db.scalars(select(Lead).where(Lead.org_id == user.org_id).order_by(Lead.created_at.desc()))
    return [{"lead_id": l.id, "status": l.status, "created_at": l.created_at} for l in rows]


# ---- internal dashboard (RBAC: consultant, platform_admin)
@router.get("/internal/leads")
def list_leads(status: str | None = None, user=Depends(internal), db: Session = Depends(get_db)):
    stmt = select(Lead).order_by(Lead.created_at.desc())
    if status:
        stmt = stmt.where(Lead.status == status)
    return [svc.lead_view(db, l, detail=False) for l in db.scalars(stmt)]


@router.get("/internal/leads/{lead_id}")
def get_lead(lead_id: str, request: Request, user=Depends(internal), db: Session = Depends(get_db)):
    lead = db.get(Lead, lead_id)
    if not lead:
        raise HTTPException(404, "Lead not found")
    db.add(LeadActivityLog(lead_id=lead.id, actor_id=user.id, action="viewed"))
    db.commit()
    audit(db, "lead.view", request=request, user=user, resource_type="lead", resource_id=lead_id, org_id=lead.org_id)
    return svc.lead_view(db, lead, detail=True)


@router.patch("/internal/leads/{lead_id}/status")
def update_status(lead_id: str, body: LeadStatusIn, request: Request, user=Depends(internal), db: Session = Depends(get_db)):
    lead = db.get(Lead, lead_id)
    if not lead:
        raise HTTPException(404, "Lead not found")
    svc.change_status(db, lead, body.status, user)
    audit(db, "lead.status", request=request, user=user, resource_type="lead", resource_id=lead_id, org_id=lead.org_id,
          detail={"to": body.status})
    return {"id": lead.id, "status": lead.status}


@router.post("/internal/leads/{lead_id}/notes", status_code=201)
def add_note(lead_id: str, body: LeadNoteIn, user=Depends(internal), db: Session = Depends(get_db)):
    lead = db.get(Lead, lead_id)
    if not lead:
        raise HTTPException(404, "Lead not found")
    db.add(LeadActivityLog(lead_id=lead.id, actor_id=user.id, action="note", detail=redact_pii(body.note)[0]))
    db.commit()
    return {"ok": True}


@router.patch("/internal/leads/{lead_id}/assign")
def assign(lead_id: str, body: LeadAssignIn, request: Request, user=Depends(admin_only), db: Session = Depends(get_db)):
    lead = db.get(Lead, lead_id)
    if not lead:
        raise HTTPException(404, "Lead not found")
    if body.assigned_to:
        target = db.get(User, body.assigned_to)
        if not target or target.role not in (ROLE_CONSULTANT, ROLE_PLATFORM_ADMIN):
            raise HTTPException(422, "Assignee must be an internal user")
    lead.assigned_to = body.assigned_to
    db.add(LeadActivityLog(lead_id=lead.id, actor_id=user.id, action="assigned", detail=body.assigned_to or "unassigned"))
    db.commit()
    audit(db, "lead.assign", request=request, user=user, resource_type="lead", resource_id=lead_id, org_id=lead.org_id)
    return {"id": lead.id, "assigned_to": lead.assigned_to}


@router.post("/internal/users", response_model=UserOut, status_code=201)
def create_internal_user(body: InternalUserIn, request: Request, user=Depends(admin_only), db: Session = Depends(get_db)):
    if db.scalar(select(User).where(User.email == body.email.lower())):
        raise HTTPException(409, "User already exists")
    u = User(org_id=None, email=body.email.lower(), full_name=body.full_name, password_hash=hash_password(body.password), role=body.role)
    db.add(u)
    db.commit()
    audit(db, "internal_user.create", request=request, user=user, resource_type="user", resource_id=u.id, detail={"role": body.role})
    return u
