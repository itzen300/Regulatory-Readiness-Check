import json

from sqlalchemy import select

from app.core.config import get_settings
from app.models.assessment import AssessmentQuestion
from app.models.knowledge import ComplianceControl, RegulatoryDocument


def test_every_control_legal_ref_exists_in_library(db):
    refs = {d.section_reference for d in db.scalars(select(RegulatoryDocument).where(RegulatoryDocument.document_type.in_(["Act", "Rule"])))}
    missing = {(c.control_id, r) for c in db.scalars(select(ComplianceControl)) for r in c.legal_refs if r not in refs}
    assert not missing, f"controls reference provisions absent from the library: {missing}"


def test_each_control_has_exactly_one_question(db):
    q = [x.control_id for x in db.scalars(select(AssessmentQuestion).where(AssessmentQuestion.kind == "control"))]
    c = [x.control_id for x in db.scalars(select(ComplianceControl))]
    assert sorted(q) == sorted(c)


def test_security_safeguards_map_to_section_8_5_not_8_4(db):
    c = db.get(ComplianceControl, "DP-008")
    assert "Section 8(5)" in c.legal_refs and "Rule 6" in c.legal_refs
    d = db.scalar(select(RegulatoryDocument).where(RegulatoryDocument.section_reference == "Section 8(5)"))
    assert "reasonable security safeguards" in d.title.lower()


def test_effective_dates_present_and_core_commencement(db):
    docs = list(db.scalars(select(RegulatoryDocument).where(RegulatoryDocument.document_type.in_(["Act", "Rule"]))))
    assert all(d.effective_date for d in docs)
    rule6 = next(d for d in docs if d.section_reference == "Rule 6")
    assert rule6.effective_date == get_settings().core_commencement
    assert next(d for d in docs if d.section_reference == "Rule 4").effective_date.isoformat() == "2026-11-13"


def test_seed_is_idempotent(db):
    from app.services.knowledge.service import seed_all
    n1 = len(list(db.scalars(select(RegulatoryDocument))))
    seed_all(db)
    assert len(list(db.scalars(select(RegulatoryDocument)))) == n1


def test_all_json_valid_and_reviewed_flag():
    root = get_settings().regulatory_data_dir
    for p in root.rglob("*.json"):
        data = json.loads(p.read_text())
        assert data.get("review_status", "platform_authored") in ("draft_pending_legal_review", "platform_authored", "reviewed") or "profile_questions" in data or "document" in data
