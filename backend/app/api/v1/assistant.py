from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.audit import audit
from app.core.database import get_db
from app.core.security import redact_pii, require_client
from app.schemas.common import AskIn
from app.services.ai import rag
from app.services.assessment import service as svc

router = APIRouter(prefix="/assistant", tags=["assistant"])


@router.post("/ask")
def ask(body: AskIn, request: Request, user=Depends(require_client), db: Session = Depends(get_db)):
    org_ctx = None
    if body.assessment_id:
        a = svc.get_assessment_for_org(db, user.org_id, body.assessment_id)   # caller's org only
        res = svc.compute_results(db, a)
        org_ctx = {c["control_id"]: c for c in res["controls"] if c["applicable"] and c["status"] != "not_assessed"}
    ans = rag.ask(db, body.question, org_ctx=org_ctx)
    audit(db, "assistant.blocked" if ans.refusal_reason == "prompt_injection_detected" else "assistant.ask", request=request,
          user=user, detail={"q": redact_pii(body.question)[0][:200], "refused": ans.refused, "reason": ans.refusal_reason,
                             "citations": [c["id"] for c in ans.citations], "mode": ans.mode})
    return {"answer": ans.answer, "citations": ans.citations, "refused": ans.refused, "refusal_reason": ans.refusal_reason,
            "needs_expert_review": ans.needs_expert_review, "review_reasons": ans.review_reasons,
            "redacted_types": ans.redacted_types, "used_assessment_context": ans.used_assessment_context,
            "mode": ans.mode, "limitations": ans.limitations}
