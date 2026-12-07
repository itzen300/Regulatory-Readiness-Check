"""Questionnaire logic: conditional visibility, validated responses, completion and results."""
from __future__ import annotations

from datetime import date, datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import redact_pii
from app.models.assessment import Assessment, AssessmentQuestion, AssessmentResponse
from app.models.knowledge import ComplianceControl
from app.services.compliance import rules

CONTROL_ANSWERS = {"implemented", "partial", "not_implemented", "unknown"}
EVIDENCE_VALUES = {"documented", "informal", "none"}


def get_assessment_for_org(db: Session, org_id: str, assessment_id: str) -> Assessment:
    """Tenant-scoped fetch. Returns 404 (not 403) for other tenants' ids to avoid confirming existence."""
    a = db.scalar(select(Assessment).where(Assessment.id == assessment_id, Assessment.org_id == org_id))
    if a is None:
        raise HTTPException(404, "Assessment not found")
    return a


def _responses(db: Session, assessment_id: str) -> dict[str, AssessmentResponse]:
    return {r.question_id: r for r in db.scalars(
        select(AssessmentResponse).where(AssessmentResponse.assessment_id == assessment_id))}


def build_profile(db: Session, assessment_id: str) -> dict:
    profile: dict = {}
    resp = _responses(db, assessment_id)
    for q in db.scalars(select(AssessmentQuestion).where(AssessmentQuestion.kind == "profile")):
        if q.id in resp:
            profile[q.field] = resp[q.id].answer
    return profile


def visible_questions(db: Session, assessment_id: str) -> tuple[list[AssessmentQuestion], dict]:
    profile = build_profile(db, assessment_id)
    eff = rules.effective_profile(profile)
    ready = rules.profile_complete(profile)
    out = []
    for q in db.scalars(select(AssessmentQuestion).order_by(AssessmentQuestion.sort_order)):
        if q.kind == "control" and not ready:
            continue
        if q.kind == "profile" and not rules.eval_condition(q.show_if, eff):
            continue
        if q.kind == "control" and not rules.eval_condition(q.show_if, eff):
            continue
        out.append(q)
    return out, profile


def questionnaire_view(db: Session, assessment: Assessment) -> dict:
    questions, profile = visible_questions(db, assessment.id)
    resp = _responses(db, assessment.id)
    return {
        "assessment_id": assessment.id, "status": assessment.status, "profile_complete": rules.profile_complete(profile),
        "scope": rules.derive_scope(profile) if rules.profile_complete(profile) else None,
        "questions": [{
            "id": q.id, "kind": q.kind, "section": q.section, "text": q.text, "help": q.help_text, "type": q.qtype,
            "options": q.options, "control_id": q.control_id,
            "answer": resp[q.id].answer if q.id in resp else None,
            "evidence": resp[q.id].evidence if q.id in resp else None,
            "note": resp[q.id].note if q.id in resp else None,
        } for q in questions],
        "answered": sum(1 for q in questions if q.id in resp), "total": len(questions),
    }


def save_response(db: Session, assessment: Assessment, question_id: str, answer, evidence: str | None,
                  note: str | None) -> AssessmentResponse:
    if assessment.status == "completed":
        raise HTTPException(409, "Assessment is completed and read-only. Start a new version to change answers.")
    questions, _ = visible_questions(db, assessment.id)
    q = next((x for x in questions if x.id == question_id), None)
    if q is None:
        raise HTTPException(422, "This question is not available for this assessment")
    allowed = {o[0] for o in q.options}
    if q.qtype == "multi":
        if not isinstance(answer, list) or not answer or not set(answer) <= allowed:
            raise HTTPException(422, f"Select one or more of: {sorted(allowed)}")
    else:
        if not isinstance(answer, str) or answer not in allowed:
            raise HTTPException(422, f"Answer must be one of: {sorted(allowed)}")
    if evidence is not None and evidence not in EVIDENCE_VALUES:
        raise HTTPException(422, "Invalid evidence level")
    if q.kind != "control" or answer not in ("implemented", "partial"):
        evidence = None
    clean_note = None
    if note:
        clean_note, _found = redact_pii(note[:1000])
    row = db.scalar(select(AssessmentResponse).where(
        AssessmentResponse.assessment_id == assessment.id, AssessmentResponse.question_id == question_id))
    if row is None:
        row = AssessmentResponse(assessment_id=assessment.id, org_id=assessment.org_id, question_id=question_id,
                                 answer=answer, evidence=evidence, note=clean_note)
        db.add(row)
    else:
        row.answer, row.evidence, row.note = answer, evidence, clean_note
    if assessment.status == "draft":
        assessment.status = "in_progress"
    db.commit()
    return row


def controls_as_dicts(db: Session) -> list[dict]:
    qmap = {q.control_id: q.id for q in db.scalars(select(AssessmentQuestion).where(AssessmentQuestion.kind == "control"))}
    out = []
    for c in db.scalars(select(ComplianceControl).order_by(ComplianceControl.control_id)):
        out.append({"control_id": c.control_id, "title": c.title, "domain": c.domain, "legal_refs": c.legal_refs,
                    "basis": c.basis, "requirement": c.requirement, "applies_if": c.applies_if,
                    "effective_date": c.effective_date, "impact": c.impact, "evidence_examples": c.evidence_examples,
                    "remediation": c.remediation, "phase": c.phase, "owner_suggestion": c.owner_suggestion,
                    "question_id": qmap.get(c.control_id)})
    return out


def compute_results(db: Session, assessment: Assessment) -> dict:
    if assessment.status == "completed" and assessment.result_snapshot:
        return assessment.result_snapshot
    resp = _responses(db, assessment.id)
    profile = build_profile(db, assessment.id)
    res = {qid: {"answer": r.answer, "evidence": r.evidence} for qid, r in resp.items()}
    return rules.run_assessment(controls_as_dicts(db), res, profile, assessment.as_of_date)


def complete_assessment(db: Session, assessment: Assessment) -> dict:
    if assessment.status == "completed":
        return assessment.result_snapshot
    questions, profile = visible_questions(db, assessment.id)
    if not rules.profile_complete(profile):
        raise HTTPException(422, "Complete the organisation profile first")
    resp = _responses(db, assessment.id)
    missing = [q.id for q in questions if q.id not in resp]
    if missing:
        raise HTTPException(422, {"message": "Unanswered questions remain", "missing": missing})
    result = compute_results(db, assessment)
    assessment.result_snapshot = result
    assessment.status = "completed"
    assessment.completed_at = datetime.now(timezone.utc)
    db.commit()
    return result
