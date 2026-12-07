"""Consultation requests -> leads, with consent-gated, minimised data sharing."""
from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import redact_pii
from app.models.leads import LEAD_STATUSES, ConsultationRequest, Lead, LeadActivityLog, LeadStatus
from app.models.tenancy import Organization
from app.services.assessment.service import compute_results, get_assessment_for_org


def _summary(result: dict) -> dict:
    """The only assessment information a consultant can see, and only if the client opted in."""
    s = result["summary"]
    ranked = sorted((c for c in result["controls"] if c["applicable"] and c["risk_score"]),
                    key=lambda c: -c["risk_score"])[:3]
    return {"readiness_index": s["readiness_index"], "potential_gaps": s["potential_gaps"],
            "needs_assessment": s["needs_assessment"], "priority_counts": s["priority_counts"],
            "top_gap_titles": [c["title"] for c in ranked], "act_applicability": result["scope"]["act_applicability"]}


def create_request(db: Session, user, data) -> tuple[ConsultationRequest, Lead]:
    if not data.consent_to_share:
        raise HTTPException(422, "Consent to share the submitted information is required")
    snapshot = None
    if data.assessment_id:
        a = get_assessment_for_org(db, user.org_id, data.assessment_id)   # must belong to caller's org
        if data.share_assessment_summary:
            snapshot = _summary(compute_results(db, a))
    elif data.share_assessment_summary:
        raise HTTPException(422, "Select an assessment to share its summary")
    msg = redact_pii(data.message)[0] if data.message else None
    org = db.get(Organization, user.org_id)
    req = ConsultationRequest(
        org_id=user.org_id, requested_by=user.id, assessment_id=data.assessment_id,
        organization_name=data.organization_name or org.name, contact_name=data.contact_name,
        business_email=str(data.business_email), industry=data.industry, assistance_areas=data.assistance_areas,
        preferred_contact=data.preferred_contact, message=msg, consent_to_share=True,
        share_assessment_summary=bool(data.share_assessment_summary))
    db.add(req)
    db.flush()
    lead = Lead(request_id=req.id, org_id=user.org_id, status="new", summary_snapshot=snapshot)
    db.add(lead)
    db.flush()
    db.add(LeadStatus(lead_id=lead.id, from_status=None, to_status="new", changed_by=user.id))
    db.add(LeadActivityLog(lead_id=lead.id, actor_id=user.id, action="created",
                           detail="Consultation request submitted by client"))
    db.commit()
    return req, lead


def lead_view(db: Session, lead: Lead, *, detail: bool) -> dict:
    req = db.get(ConsultationRequest, lead.request_id)
    out = {"id": lead.id, "status": lead.status, "assigned_to": lead.assigned_to, "created_at": lead.created_at,
           "organization_name": req.organization_name, "industry": req.industry, "assistance_areas": req.assistance_areas,
           "preferred_contact": req.preferred_contact, "shares_assessment_summary": req.share_assessment_summary}
    if detail:
        out |= {"contact_name": req.contact_name, "business_email": req.business_email, "message": req.message,
                "assessment_reference": req.assessment_id if req.share_assessment_summary else None,
                "assessment_summary": lead.summary_snapshot,
                "history": [{"from": h.from_status, "to": h.to_status, "at": h.changed_at, "by": h.changed_by}
                            for h in db.scalars(select(LeadStatus).where(LeadStatus.lead_id == lead.id).order_by(LeadStatus.changed_at))],
                "activity": [{"action": l.action, "detail": l.detail, "at": l.at, "actor": l.actor_id}
                             for l in db.scalars(select(LeadActivityLog).where(LeadActivityLog.lead_id == lead.id).order_by(LeadActivityLog.at))]}
    return out


def change_status(db: Session, lead: Lead, new_status: str, actor) -> None:
    if new_status not in LEAD_STATUSES:
        raise HTTPException(422, f"status must be one of {LEAD_STATUSES}")
    if new_status == lead.status:
        return
    db.add(LeadStatus(lead_id=lead.id, from_status=lead.status, to_status=new_status, changed_by=actor.id))
    db.add(LeadActivityLog(lead_id=lead.id, actor_id=actor.id, action="status_change", detail=f"{lead.status} -> {new_status}"))
    lead.status = new_status
    db.commit()
