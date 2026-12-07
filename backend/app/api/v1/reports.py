from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session

from app.core.audit import audit
from app.core.database import get_db
from app.core.security import require_client
from app.services.assessment import service as svc
from app.services.compliance import rules
from app.services.reporting import render

router = APIRouter(prefix="/assessments", tags=["reports"])


def _ctx(db, user, aid):
    a = svc.get_assessment_for_org(db, user.org_id, aid)
    profile = svc.build_profile(db, a.id)
    if not rules.profile_complete(profile):
        raise HTTPException(422, "Complete the organisation profile before generating a report")
    result = svc.compute_results(db, a)
    return render.build_context(db, a, result, profile)


@router.get("/{aid}/report.html")
def report_html(aid: str, request: Request, user=Depends(require_client), db: Session = Depends(get_db)):
    ctx = _ctx(db, user, aid)
    audit(db, "report.view", request=request, user=user, resource_type="assessment", resource_id=aid)
    return Response(render.render_html(ctx), media_type="text/html",
                    headers={"Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'", "Cache-Control": "no-store"})


@router.get("/{aid}/report.pdf")
def report_pdf(aid: str, request: Request, user=Depends(require_client), db: Session = Depends(get_db)):
    ctx = _ctx(db, user, aid)
    audit(db, "report.download", request=request, user=user, resource_type="assessment", resource_id=aid)
    return Response(render.render_pdf(ctx), media_type="application/pdf",
                    headers={"Content-Disposition": 'attachment; filename="privacy-readiness-report.pdf"', "Cache-Control": "no-store"})
