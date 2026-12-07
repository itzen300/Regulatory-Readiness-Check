"""Preliminary Privacy Readiness Report: shared context, HTML (Jinja2, autoescaped) and PDF (ReportLab)."""
from __future__ import annotations

import io
from datetime import date
from xml.sax.saxutils import escape

from jinja2 import Environment, select_autoescape
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.assessment import Assessment
from app.models.knowledge import RegulatoryDocument
from app.models.tenancy import Organization

import re as _re


def _natural(s: str):
    return [int(t) if t.isdigit() else t for t in _re.split(r"(\d+)", s)]


DISCLAIMER = ("This is a preliminary readiness report based solely on the organisation's self-declared answers. "
              "It is not a legal opinion, an audit, or a certification of compliance with the Digital Personal Data "
              "Protection Act, 2023 or the DPDP Rules, 2025. Control mappings are pending formal legal review.")
METHODOLOGY = [
    "Applicability is derived from your profile answers using fixed rules; unsure answers are treated conservatively.",
    "Each applicable control is assessed from your declared status and evidence level: documented, informal or none.",
    "Operational risk = likelihood x impact (each 1-5). Impact reflects the Act's penalty tier and likely harm. "
    "These are internal, illustrative scores and are not statutory ratings.",
    "Legal effective dates are shown per provision; most core obligations commence on 13 May 2027.",
    "The readiness index weights controls by impact and is indicative only.",
    "No personal data, customer records or identity documents were requested or processed.",
]
PHASES = [("0-30", "Immediate (within 30 days)"), ("30-90", "Short term (30 to 90 days)"), ("90-180", "Medium term (90 to 180 days)")]
INDUSTRY = {"it_services": "IT / software services", "bfsi": "Banking, financial services, insurance", "healthcare": "Healthcare",
            "ecommerce": "E-commerce / retail", "education": "Education", "manufacturing": "Manufacturing", "telecom": "Telecom / media",
            "public": "Government / public sector", "other": "Other"}


def build_context(db: Session, assessment: Assessment, result: dict, profile: dict) -> dict:
    org = db.get(Organization, assessment.org_id)
    ctrls = [c for c in result["controls"] if c["applicable"]]
    refs = sorted({r for c in ctrls for r in c["legal_refs"]}, key=_natural)
    docs = {d.section_reference: d for d in db.scalars(select(RegulatoryDocument).where(
        RegulatoryDocument.section_reference.in_(refs), RegulatoryDocument.document_type.in_(["Act", "Rule"])))}
    provisions = [{"ref": r, "title": docs[r].title if r in docs else "", "effective_date": docs[r].effective_date.isoformat() if r in docs and docs[r].effective_date else "",
                   "source_url": docs[r].source_url if r in docs else ""} for r in refs]
    ranked = sorted((c for c in ctrls if c["risk_score"]), key=lambda c: (-c["risk_score"], c["control_id"]))
    phased = []
    for key, label in PHASES:
        items = [c for c in ranked if c["recommendation"] and c['phase'] == key]
        phased.append({"key": key, "label": label, "items": items})
    days = (get_settings().core_commencement - assessment.as_of_date).days
    s = result["summary"]
    top = [c["title"] for c in ranked if c["priority"] in ("critical", "high")][:3]
    return {
        "org": {"name": org.name, "industry": INDUSTRY.get(profile.get("industry"), profile.get("industry") or "Not stated")},
        "assessment": {"id": assessment.id, "name": assessment.name, "as_of": assessment.as_of_date.isoformat(),
                       "completed_at": assessment.completed_at.date().isoformat() if assessment.completed_at else "In progress",
                       "questionnaire_version": assessment.questionnaire_version, "control_set_version": assessment.control_set_version},
        "profile": profile, "scope": result["scope"], "summary": s, "provisions": provisions, "controls": ctrls,
        "ranked": ranked, "phased": phased, "days_to_core": days, "core_date": get_settings().core_commencement.isoformat(),
        "top_priorities": top, "disclaimer": DISCLAIMER, "methodology": METHODOLOGY,
        "generated_on": date.today().isoformat(),
    }


_env = Environment(autoescape=select_autoescape(["html"], default=True, default_for_string=True))
_HTML = _env.from_string("""<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>Privacy Readiness Report - {{ org.name }}</title>
<style>body{font:14px/1.5 system-ui,sans-serif;max-width:900px;margin:2rem auto;padding:0 1rem;color:#1a1a1a}
h1{font-size:24px}h2{font-size:18px;margin-top:2rem;border-bottom:1px solid #ddd;padding-bottom:4px}
table{border-collapse:collapse;width:100%;margin:.5rem 0}th,td{border:1px solid #ddd;padding:6px 8px;text-align:left;vertical-align:top}
th{background:#f4f4f4}.kpi{display:flex;gap:12px;flex-wrap:wrap}.kpi div{border:1px solid #ddd;border-radius:8px;padding:10px 16px;min-width:120px}
.kpi b{display:block;font-size:26px}.note{background:#fff8e1;border:1px solid #f0d58a;padding:10px;border-radius:6px}
.critical{color:#a30000;font-weight:600}.high{color:#c25400;font-weight:600}.medium{color:#8a6d00}.low{color:#2d6a2d}</style></head><body>
<h1>Preliminary Privacy Readiness Report</h1>
<p><b>{{ org.name }}</b> &middot; Assessment {{ assessment.name }} &middot; as of {{ assessment.as_of }} &middot; generated {{ generated_on }}</p>
<p class="note">{{ disclaimer }}</p>
<h2>1. Executive summary</h2>
<div class="kpi"><div><b>{{ summary.controls_assessed }}</b>Controls assessed</div><div><b>{{ summary.potential_gaps }}</b>Potential gaps</div>
<div><b>{{ summary.needs_assessment }}</b>Need further assessment</div><div><b>{{ summary.declared_implemented }}</b>Declared implemented</div>
<div><b>{{ summary.readiness_index if summary.readiness_index is not none else 'n/a' }}</b>Readiness index</div></div>
<p>{{ summary.readiness_note }} The core DPDP obligations commence on <b>{{ core_date }}</b>
({% if days_to_core > 0 %}{{ days_to_core }} days after the assessment date{% else %}already in force{% endif %}).
{% if top_priorities %}Highest-priority areas: {{ top_priorities|join('; ') }}.{% endif %}
{% if summary.declared_without_documentation %} {{ summary.declared_without_documentation }} control(s) are declared implemented but cannot yet be evidenced.{% endif %}</p>
<h2>2. Organisation profile</h2>
<table><tr><th>Industry</th><td>{{ org.industry }}</td></tr><tr><th>Employees</th><td>{{ profile.get('employees','') }}</td></tr>
<tr><th>Role</th><td>{{ profile.get('role','') }}</td></tr><tr><th>Scale</th><td>{{ profile.get('scale','') }}</td></tr>
<tr><th>Data categories</th><td>{{ (profile.get('data_categories') or [])|join(', ') }}</td></tr>
<tr><th>Children's data</th><td>{{ profile.get('children_data','') }}</td></tr><tr><th>Uses processors</th><td>{{ profile.get('uses_processors','') }}</td></tr>
<tr><th>Cross-border</th><td>{{ profile.get('cross_border','') }}</td></tr></table>
<h2>3. Assessment scope</h2>
<p>Preliminary Act applicability: <b>{{ scope.act_applicability.replace('_',' ') }}</b>. Significant Data Fiduciary indicator: <b>{{ scope.sdf_indicator }}</b>.</p>
<ul>{% for r in scope.reasons %}<li>{{ r }}</li>{% endfor %}</ul>
<p>{{ summary.controls_applicable }} of {{ summary.controls_total }} baseline controls apply to this profile.</p>
<h2>4. Relevant DPDPA provisions</h2>
<table><tr><th>Provision</th><th>Title</th><th>Effective</th></tr>
{% for p in provisions %}<tr><td>{{ p.ref }}</td><td>{{ p.title }}</td><td>{{ p.effective_date }}</td></tr>{% endfor %}</table>
<h2>5. Identified potential compliance gaps</h2>
<table><tr><th>Control</th><th>Legal reference</th><th>Declared position</th><th>Follow-up</th></tr>
{% for c in controls if c.status in ('potential_gap','needs_assessment','partially_implemented','partially_implemented_no_evidence','declared_unverified','implemented_undocumented') %}
<tr><td>{{ c.control_id }} {{ c.title }}</td><td>{{ c.legal_refs|join(', ') }}</td><td>{{ c.status_label }}</td><td>{{ c.follow_up }}</td></tr>{% endfor %}</table>
<h2>6. Risk prioritisation (illustrative)</h2>
<table><tr><th>Control</th><th>Likelihood</th><th>Impact</th><th>Score</th><th>Priority</th></tr>
{% for c in ranked %}<tr><td>{{ c.control_id }} {{ c.title }}</td><td>{{ c.likelihood }}</td><td>{{ c.impact }}</td><td>{{ c.risk_score }}</td><td class="{{ c.priority }}">{{ c.priority }}</td></tr>{% endfor %}</table>
<h2>7. Recommended remediation</h2>
{% for ph in phased %}<h3>8. {{ ph.label }}</h3>{% if ph['items'] %}<table><tr><th>Control</th><th>Action</th><th>Owner</th><th>Target by</th></tr>
{% for c in ph['items'] %}<tr><td>{{ c.control_id }} {{ c.title }}</td><td>{{ c.recommendation }}</td><td>{{ c.owner }}</td><td>{{ c.target_by }}</td></tr>{% endfor %}</table>{% else %}<p>No actions in this window.</p>{% endif %}{% endfor %}
<h2>9. Evidence checklist</h2>
<table><tr><th>Control</th><th>Evidence to maintain</th><th>Current evidence level</th></tr>
{% for c in controls %}<tr><td>{{ c.control_id }} {{ c.title }}</td><td>{{ c.evidence_examples|join('; ') }}</td><td>{{ c.evidence or 'n/a' }}</td></tr>{% endfor %}</table>
<h2>10. Limitations and methodology</h2>
<ul>{% for m in methodology %}<li>{{ m }}</li>{% endfor %}</ul>
<p>Questionnaire {{ assessment.questionnaire_version }}, control set {{ assessment.control_set_version }}, assessment ID {{ assessment.id }}.</p>
</body></html>""")


def render_html(ctx: dict) -> str:
    return _HTML.render(**ctx)


def render_pdf(ctx: dict) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
                            title=f"Privacy Readiness Report - {ctx['org']['name']}", author="Regulatory Readiness Check")
    ss = getSampleStyleSheet()
    body = ParagraphStyle("b", parent=ss["BodyText"], fontSize=9, leading=12)
    cell = ParagraphStyle("c", parent=body, fontSize=8, leading=10)
    h1, h2, h3 = ss["Title"], ss["Heading2"], ss["Heading3"]
    note = ParagraphStyle("n", parent=body, backColor=colors.HexColor("#fff8e1"), borderPadding=6, spaceAfter=8)

    def P(t, st=body):
        return Paragraph(escape(str(t)), st)

    def table(rows, widths, header=True):
        data = [[P(c, cell) for c in r] for r in rows]
        t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
        style = [("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cccccc")), ("VALIGN", (0, 0), (-1, -1), "TOP")]
        if header:
            style.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f0f0f0")))
        t.setStyle(TableStyle(style))
        return t

    W = A4[0] - 32 * mm
    s, a = ctx["summary"], ctx["assessment"]
    st = [P("Preliminary Privacy Readiness Report", h1),
          P(f"{ctx['org']['name']} | {a['name']} | as of {a['as_of']} | generated {ctx['generated_on']}"),
          Spacer(1, 4), P(ctx["disclaimer"], note),
          P("1. Executive summary", h2),
          table([["Controls assessed", "Potential gaps", "Need further assessment", "Declared implemented", "Readiness index"],
                 [s["controls_assessed"], s["potential_gaps"], s["needs_assessment"], s["declared_implemented"],
                  s["readiness_index"] if s["readiness_index"] is not None else "n/a"]], [W / 5] * 5),
          Spacer(1, 4),
          P(f"{s['readiness_note']} Core DPDP obligations commence on {ctx['core_date']} "
            + (f"({ctx['days_to_core']} days after the assessment date)." if ctx["days_to_core"] > 0 else "(already in force).")
            + (f" Highest-priority areas: {'; '.join(ctx['top_priorities'])}." if ctx["top_priorities"] else "")),
          P("2. Organisation profile", h2)]
    pr = ctx["profile"]
    st.append(table([["Industry", ctx["org"]["industry"]], ["Employees", pr.get("employees", "")], ["Role", pr.get("role", "")],
                     ["Scale", pr.get("scale", "")], ["Data categories", ", ".join(pr.get("data_categories") or [])],
                     ["Children's data", pr.get("children_data", "")], ["Uses processors", pr.get("uses_processors", "")],
                     ["Cross-border", pr.get("cross_border", "")]], [W * 0.3, W * 0.7], header=False))
    sc = ctx["scope"]
    st += [P("3. Assessment scope", h2),
           P(f"Preliminary Act applicability: {sc['act_applicability'].replace('_', ' ')}. SDF indicator: {sc['sdf_indicator']}.")]
    st += [P("- " + r) for r in sc["reasons"]]
    st += [P(f"{s['controls_applicable']} of {s['controls_total']} baseline controls apply to this profile."),
           P("4. Relevant DPDPA provisions", h2),
           table([["Provision", "Title", "Effective"]] + [[p["ref"], p["title"], p["effective_date"]] for p in ctx["provisions"]],
                 [W * 0.22, W * 0.58, W * 0.2])]
    act = ("potential_gap", "needs_assessment", "partially_implemented", "partially_implemented_no_evidence", "declared_unverified", "implemented_undocumented")
    st += [P("5. Identified potential compliance gaps", h2),
           table([["Control", "Legal reference", "Declared position", "Follow-up"]] +
                 [[f"{c['control_id']} {c['title']}", ", ".join(c["legal_refs"]), c["status_label"], c["follow_up"]]
                  for c in ctx["controls"] if c["status"] in act], [W * 0.3, W * 0.17, W * 0.2, W * 0.33]),
           P("6. Risk prioritisation (illustrative, not statutory)", h2),
           table([["Control", "L", "I", "Score", "Priority"]] +
                 [[f"{c['control_id']} {c['title']}", c["likelihood"], c["impact"], c["risk_score"], c["priority"]] for c in ctx["ranked"]],
                 [W * 0.55, W * 0.08, W * 0.08, W * 0.12, W * 0.17]),
           P("7. Recommended remediation and timelines", h2)]
    for ph in ctx["phased"]:
        st.append(P(ph["label"], h3))
        if ph["items"]:
            st.append(table([["Control", "Action", "Owner", "Target by"]] +
                            [[f"{c['control_id']} {c['title']}", c["recommendation"], c["owner"], c["target_by"]] for c in ph["items"]],
                            [W * 0.25, W * 0.45, W * 0.15, W * 0.15]))
        else:
            st.append(P("No actions in this window."))
    st += [P("8. Evidence checklist", h2),
           table([["Control", "Evidence to maintain", "Current level"]] +
                 [[f"{c['control_id']} {c['title']}", "; ".join(c["evidence_examples"]), c["evidence"] or "n/a"] for c in ctx["controls"]],
                 [W * 0.3, W * 0.55, W * 0.15]),
           P("9. Limitations and methodology", h2)]
    st += [P("- " + m) for m in ctx["methodology"]]
    st.append(P(f"Questionnaire {a['questionnaire_version']}, control set {a['control_set_version']}, assessment ID {a['id']}."))
    doc.build(st)
    return buf.getvalue()
