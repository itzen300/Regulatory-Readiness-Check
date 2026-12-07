"""Seeding (idempotent) and search for the regulatory knowledge base and control mappings."""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.assessment import AssessmentQuestion
from app.models.knowledge import ComplianceControl, RegulatoryDocument

_WORD = re.compile(r"[a-z0-9]+")


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _d(s: str | None) -> date | None:
    return date.fromisoformat(s) if s else None


def seed_all(db: Session, data_dir: Path | None = None) -> dict:
    root = data_dir or get_settings().regulatory_data_dir
    stats = {"documents": 0, "controls": 0, "questions": 0}

    def upsert_doc(meta: dict, review: str, ref: str, title: str, category: str, content: str, practical: str,
                   keywords: list, eff: str | None, doc_type: str | None = None, name: str | None = None):
        dtype, dname, version = doc_type or meta["type"], name or meta["name"], meta["version"]
        row = db.scalar(select(RegulatoryDocument).where(
            RegulatoryDocument.document_name == dname, RegulatoryDocument.section_reference == ref,
            RegulatoryDocument.version == version))
        row = row or RegulatoryDocument(document_name=dname, section_reference=ref, version=version)
        row.document_type, row.title, row.category = dtype, title, category
        row.content, row.practical_note, row.keywords = content, practical, keywords
        row.source_url, row.publication_date = meta["source_url"], _d(meta.get("publication_date"))
        row.effective_date, row.review_status = _d(eff), review
        db.add(row)
        stats["documents"] += 1

    act = _load(root / "act" / "dpdp_act_2023.json")
    for s in act["sections"]:
        upsert_doc(act["document"], act["review_status"], s["ref"], s["title"], s["category"], s["summary"],
                   s.get("practical", ""), s.get("keywords", []), s.get("effective_date"))
    rules = _load(root / "rules" / "dpdp_rules_2025.json")
    for r in rules["rules"]:
        upsert_doc(rules["document"], rules["review_status"], r["ref"], r["title"], r["category"], r["summary"],
                   r.get("practical", ""), r.get("keywords", []), r.get("effective_date"))
    guidance_path = root / "notifications" / "platform_guidance.json"
    if guidance_path.exists():
        g = _load(guidance_path)
        for item in g["items"]:
            upsert_doc(g["document"], "platform_authored", item["ref"], item["title"], item["category"],
                       item["summary"], item.get("practical", ""), item.get("keywords", []), None)

    ctrl_file = _load(root / "control-mappings" / "baseline_controls.json")
    for c in ctrl_file["controls"]:
        row = db.get(ComplianceControl, c["id"]) or ComplianceControl(control_id=c["id"])
        row.title, row.domain, row.legal_refs, row.basis = c["title"], c["domain"], c["legal_refs"], c["basis"]
        row.requirement, row.applies_if, row.impact = c["requirement"], c["applies_if"], c["impact"]
        row.effective_date, row.evidence_examples = date.fromisoformat(c["effective_date"]), c["evidence_examples"]
        row.remediation, row.phase, row.owner_suggestion = c["remediation"], c["phase"], c["owner"]
        row.review_status, row.version = ctrl_file["review_status"], ctrl_file["version"]
        db.add(row)
        stats["controls"] += 1
    db.flush()

    q = _load(root / "assessment" / "questionnaire.json")
    qver = q["version"]
    order = 0
    for p in q["profile_questions"]:
        order += 1
        row = db.get(AssessmentQuestion, p["id"]) or AssessmentQuestion(id=p["id"])
        row.version, row.kind, row.section, row.sort_order = qver, "profile", "Organisation profile", order
        row.field, row.control_id, row.text, row.help_text = p["field"], None, p["text"], p.get("help", "")
        row.qtype, row.options, row.show_if = p["type"], p["options"], p.get("show_if")
        db.add(row)
        stats["questions"] += 1
    for c in ctrl_file["controls"]:
        order += 1
        row = db.get(AssessmentQuestion, c["question_id"]) or AssessmentQuestion(id=c["question_id"])
        row.version, row.kind, row.section, row.sort_order = qver, "control", c["domain"], order
        row.field, row.control_id, row.text, row.help_text = None, c["id"], c["question_text"], c.get("question_help", "")
        row.qtype, row.options, row.show_if = "control", q["answer_options"], c["applies_if"]
        db.add(row)
        stats["questions"] += 1
    db.commit()
    return stats


# ------------------------------------------------------------------ search
def _tokens(s: str) -> list[str]:
    return _WORD.findall(s.lower())


def search_documents(db: Session, query: str, *, doc_type: str | None = None, category: str | None = None,
                     limit: int = 25) -> list[RegulatoryDocument]:
    stmt = select(RegulatoryDocument)
    if doc_type:
        stmt = stmt.where(RegulatoryDocument.document_type == doc_type)
    if category:
        stmt = stmt.where(RegulatoryDocument.category == category)
    docs = list(db.scalars(stmt))
    terms = _tokens(query)
    if not terms:
        return sorted(docs, key=lambda d: (d.document_type, d.section_reference))[:limit]
    scored = []
    for d in docs:
        title, ref = " ".join(_tokens(d.title)), " ".join(_tokens(d.section_reference))
        kw, body = " ".join(_tokens(" ".join(d.keywords or []))), " ".join(_tokens(d.content + " " + d.practical_note))
        score = 0
        for t in terms:
            score += 6 * (t in ref.split()) + 4 * (t in title) + 3 * (t in kw) + 1 * (t in body)
        if score:
            scored.append((score, d))
    scored.sort(key=lambda x: (-x[0], x[1].section_reference))
    return [d for _, d in scored[:limit]]
