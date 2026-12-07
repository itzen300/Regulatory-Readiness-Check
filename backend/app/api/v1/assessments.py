from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import audit
from app.core.database import get_db
from app.core.security import redact_pii, require_client
from app.models.assessment import Assessment, AssessmentQuestion, AssessmentResponse, DataProcessingActivity
from app.models.knowledge import ComplianceControl
from app.schemas.common import ActivityIn, ActivityOut, AssessmentCreate, AssessmentOut, ResponseIn
from app.services.assessment import service as svc

router = APIRouter(prefix="/assessments", tags=["assessments"])


@router.post("", response_model=AssessmentOut, status_code=201)
def create(body: AssessmentCreate, request: Request, user=Depends(require_client), db: Session = Depends(get_db)):
    q = db.scalar(select(AssessmentQuestion).limit(1))
    c = db.scalar(select(ComplianceControl).limit(1))
    if not q or not c:
        raise HTTPException(503, "Knowledge base not seeded")
    a = Assessment(org_id=user.org_id, created_by=user.id, name=body.name.strip(), questionnaire_version=q.version,
                   control_set_version=c.version, as_of_date=body.as_of_date or date.today())
    db.add(a)
    db.commit()
    audit(db, "assessment.create", request=request, user=user, resource_type="assessment", resource_id=a.id)
    return a


@router.get("", response_model=list[AssessmentOut])
def list_assessments(user=Depends(require_client), db: Session = Depends(get_db)):
    return list(db.scalars(select(Assessment).where(Assessment.org_id == user.org_id).order_by(Assessment.created_at.desc())))


@router.get("/{aid}", response_model=AssessmentOut)
def get_one(aid: str, user=Depends(require_client), db: Session = Depends(get_db)):
    return svc.get_assessment_for_org(db, user.org_id, aid)


@router.get("/{aid}/questionnaire")
def questionnaire(aid: str, user=Depends(require_client), db: Session = Depends(get_db)):
    return svc.questionnaire_view(db, svc.get_assessment_for_org(db, user.org_id, aid))


@router.put("/{aid}/responses/{qid}")
def answer(aid: str, qid: str, body: ResponseIn, request: Request, user=Depends(require_client), db: Session = Depends(get_db)):
    a = svc.get_assessment_for_org(db, user.org_id, aid)
    svc.save_response(db, a, qid, body.answer, body.evidence, body.note)
    audit(db, "assessment.answer", request=request, user=user, resource_type="assessment", resource_id=aid, detail={"question": qid})
    return svc.questionnaire_view(db, a)


@router.post("/{aid}/complete")
def complete(aid: str, request: Request, user=Depends(require_client), db: Session = Depends(get_db)):
    a = svc.get_assessment_for_org(db, user.org_id, aid)
    result = svc.complete_assessment(db, a)
    audit(db, "assessment.complete", request=request, user=user, resource_type="assessment", resource_id=aid)
    return result


@router.get("/{aid}/results")
def results(aid: str, user=Depends(require_client), db: Session = Depends(get_db)):
    a = svc.get_assessment_for_org(db, user.org_id, aid)
    return {"status": a.status, "preliminary": a.status != "completed", **svc.compute_results(db, a)}


@router.post("/{aid}/clone", response_model=AssessmentOut, status_code=201)
def clone(aid: str, request: Request, user=Depends(require_client), db: Session = Depends(get_db)):
    """Start a new editable version from an existing assessment (completed ones are immutable)."""
    src = svc.get_assessment_for_org(db, user.org_id, aid)
    q = db.scalar(select(AssessmentQuestion).limit(1))
    c = db.scalar(select(ComplianceControl).limit(1))
    new = Assessment(org_id=user.org_id, created_by=user.id, name=f"{src.name} (revision)", questionnaire_version=q.version,
                     control_set_version=c.version, as_of_date=date.today(), status="in_progress")
    db.add(new)
    db.flush()
    valid = {x for x in db.scalars(select(AssessmentQuestion.id))}
    for r in db.scalars(select(AssessmentResponse).where(AssessmentResponse.assessment_id == src.id)):
        if r.question_id in valid:
            db.add(AssessmentResponse(assessment_id=new.id, org_id=new.org_id, question_id=r.question_id,
                                      answer=r.answer, evidence=r.evidence, note=r.note))
    db.commit()
    audit(db, "assessment.clone", request=request, user=user, resource_type="assessment", resource_id=new.id, detail={"from": aid})
    return new


# ---- data processing activities (descriptions only)
@router.post("/{aid}/activities", response_model=ActivityOut, status_code=201)
def add_activity(aid: str, body: ActivityIn, user=Depends(require_client), db: Session = Depends(get_db)):
    a = svc.get_assessment_for_org(db, user.org_id, aid)
    data = body.model_dump()
    for f in ("name", "purpose", "storage_location", "retention_description", "recipients"):
        data[f] = redact_pii(data[f])[0]
    row = DataProcessingActivity(org_id=a.org_id, assessment_id=a.id, **data)
    db.add(row)
    db.commit()
    return row


@router.get("/{aid}/activities", response_model=list[ActivityOut])
def list_activities(aid: str, user=Depends(require_client), db: Session = Depends(get_db)):
    a = svc.get_assessment_for_org(db, user.org_id, aid)
    return list(db.scalars(select(DataProcessingActivity).where(DataProcessingActivity.assessment_id == a.id,
                                                                DataProcessingActivity.org_id == user.org_id)))


@router.delete("/{aid}/activities/{act_id}", status_code=204)
def delete_activity(aid: str, act_id: str, user=Depends(require_client), db: Session = Depends(get_db)):
    a = svc.get_assessment_for_org(db, user.org_id, aid)
    row = db.scalar(select(DataProcessingActivity).where(DataProcessingActivity.id == act_id,
                                                         DataProcessingActivity.assessment_id == a.id))
    if not row:
        raise HTTPException(404, "Not found")
    db.delete(row)
    db.commit()
