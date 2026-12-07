"""Deterministic compliance rules engine.

No LLM is involved in any decision made here. Three dimensions are kept apart:
  1. applicability  - does the control apply to this organisation (profile-driven)?
  2. implementation - what the organisation declared, adjusted for evidence quality
  3. operational risk - likelihood x impact, an *illustrative* internal score, not a statutory rating
Every result carries a `trace` explaining which inputs and rule produced it.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, timedelta
from typing import Any

# ----------------------------------------------------------------- condition evaluator (no eval())
def eval_condition(cond: dict | None, profile: dict[str, Any]) -> bool:
    if not cond:
        return True
    if "all" in cond:
        return all(eval_condition(c, profile) for c in cond["all"])
    if "any" in cond:
        return any(eval_condition(c, profile) for c in cond["any"])
    actual = profile.get(cond["field"])
    op, expected = cond.get("op", "eq"), cond.get("value")
    if op == "eq":
        return actual == expected
    if op == "ne":
        return actual != expected
    if op == "in":
        return actual in expected if actual is not None else False
    if op == "not_in":
        return actual not in expected
    if op == "contains":
        return isinstance(actual, list) and expected in actual
    raise ValueError(f"unsupported operator: {op}")


# ----------------------------------------------------------------- scope / applicability
SENSITIVE_CATEGORIES = {"health", "financial", "biometric"}
REQUIRED_PROFILE_FIELDS = ("serves_india", "collects_digital_pd", "role")


def profile_complete(profile: dict) -> bool:
    return all(profile.get(f) not in (None, "") for f in REQUIRED_PROFILE_FIELDS)


def derive_scope(profile: dict) -> dict:
    """Preliminary scoping from profile answers. Never a legal determination."""
    reasons: list[str] = []
    verdict = "likely_applies"
    if profile.get("collects_digital_pd") == "no":
        verdict = "likely_not_in_scope"
        reasons.append("You indicated that you do not process personal data in digital form.")
    if profile.get("serves_india") == "no":
        verdict = "likely_not_in_scope"
        reasons.append("You indicated that you neither process data in India nor serve individuals in India.")
    if verdict == "likely_applies" and "unsure" in (profile.get("serves_india"), profile.get("collects_digital_pd")):
        verdict = "needs_legal_review"
        reasons.append("You were unsure about territorial scope or digital processing; confirm before relying on this result.")
    role = profile.get("role")
    if role in ("processor", "both", "unsure") and profile.get("foreign_clients_only") in ("yes", "unsure"):
        verdict = "needs_legal_review" if verdict == "likely_applies" else verdict
        reasons.append("Section 17 may narrow your obligations for outsourcing of foreign residents' data. "
                       "This tool still evaluates all applicable controls; take legal advice on the exemption.")
    if role == "unsure":
        reasons.append("Your role (Fiduciary or Processor) is unconfirmed, so both sets of controls are shown.")

    scale = profile.get("scale")
    cats = set(profile.get("data_categories") or [])
    sdf = "unlikely"
    if scale == ">1M" or (scale == "10k-1M" and cats & SENSITIVE_CATEGORIES):
        sdf = "possible"
        reasons.append("Scale and data sensitivity mean you could be notified as a Significant Data Fiduciary. "
                       "Classification is made by Government notification, not by this tool.")
    return {
        "act_applicability": verdict, "role": role, "sdf_indicator": sdf,
        "children_data": profile.get("children_data"), "reasons": reasons,
    }


def effective_profile(profile: dict) -> dict:
    """Profile plus derived fields, used when evaluating control applicability."""
    return {**profile, "sdf_indicator": derive_scope(profile)["sdf_indicator"]}


# ----------------------------------------------------------------- control evaluation
LIKELIHOOD = {
    "implemented_documented": 1, "implemented_undocumented": 2, "declared_unverified": 3,
    "partially_implemented": 3, "partially_implemented_no_evidence": 4,
    "needs_assessment": 4, "potential_gap": 5,
}
CREDIT = {
    "implemented_documented": 1.0, "implemented_undocumented": 0.7, "declared_unverified": 0.5,
    "partially_implemented": 0.4, "partially_implemented_no_evidence": 0.3,
    "needs_assessment": 0.0, "potential_gap": 0.0,
}
STATUS_LABEL = {
    "implemented_documented": "Declared implemented, documented",
    "implemented_undocumented": "Declared implemented, not documented",
    "declared_unverified": "Declared implemented, no evidence",
    "partially_implemented": "Partially implemented",
    "partially_implemented_no_evidence": "Partially implemented, no evidence",
    "needs_assessment": "Needs further assessment",
    "potential_gap": "Potential gap",
    "not_applicable": "Not applicable",
    "not_assessed": "Not yet assessed",
}
FOLLOW_UP = {
    "implemented_documented": "Retain the evidence and schedule periodic re-validation.",
    "implemented_undocumented": "Document the practice so it can be demonstrated to the Board or an auditor.",
    "declared_unverified": "Collect supporting evidence; a declaration alone cannot be demonstrated.",
    "partially_implemented": "Identify the remaining gaps and agree an owner and date.",
    "partially_implemented_no_evidence": "Identify the remaining gaps and collect evidence for what exists.",
    "needs_assessment": "Run a short fact-finding review to establish the actual position.",
    "potential_gap": "Plan and implement remediation.",
}
PHASE_DAYS = {"0-30": 30, "30-90": 90, "90-180": 180}


def status_for(answer: str | None, evidence: str | None) -> str:
    if answer is None:
        return "not_assessed"
    if answer == "implemented":
        return {"documented": "implemented_documented", "informal": "implemented_undocumented"}.get(
            evidence or "", "declared_unverified")
    if answer == "partial":
        return "partially_implemented" if evidence in ("documented", "informal") else "partially_implemented_no_evidence"
    if answer == "not_implemented":
        return "potential_gap"
    return "needs_assessment"  # unknown


def priority_band(score: int | None) -> str | None:
    if score is None:
        return None
    return "critical" if score >= 20 else "high" if score >= 12 else "medium" if score >= 6 else "low"


def evaluate_control(control: dict, response: dict | None, profile: dict, as_of: date) -> dict:
    eff = date.fromisoformat(control["effective_date"]) if isinstance(control["effective_date"], str) else control["effective_date"]
    in_force = as_of >= eff
    days_to_effective = (eff - as_of).days
    applicable = eval_condition(control.get("applies_if"), effective_profile(profile))
    base = {
        "control_id": control["control_id"], "title": control["title"], "domain": control["domain"],
        "legal_refs": control["legal_refs"], "basis": control["basis"], "requirement": control["requirement"],
        "effective_date": eff.isoformat(), "in_force": in_force, "days_to_effective": days_to_effective,
        "impact": control["impact"], "phase": control["phase"], "owner": control.get("owner_suggestion", ""),
        "evidence_examples": control.get("evidence_examples", []),
    }
    if not applicable:
        return {**base, "applicable": False, "status": "not_applicable", "status_label": STATUS_LABEL["not_applicable"],
                "likelihood": None, "risk_score": None, "priority": None, "recommendation": None, "target_by": None,
                "follow_up": None, "evidence": None,
                "trace": {"rule": "applies_if evaluated false for this profile", "applies_if": control.get("applies_if")}}

    answer = response.get("answer") if response else None
    evidence = response.get("evidence") if response else None
    status = status_for(answer, evidence)
    likelihood = LIKELIHOOD.get(status)
    score = likelihood * control["impact"] if likelihood else None
    needs_action = status in ("potential_gap", "needs_assessment", "partially_implemented",
                              "partially_implemented_no_evidence", "declared_unverified", "implemented_undocumented")
    horizon = as_of + timedelta(days=PHASE_DAYS.get(control["phase"], 90))
    target = min(horizon, eff) if eff > as_of else horizon
    return {
        **base, "applicable": True, "status": status, "status_label": STATUS_LABEL[status], "evidence": evidence,
        "likelihood": likelihood, "risk_score": score, "priority": priority_band(score),
        "follow_up": FOLLOW_UP.get(status),
        "recommendation": control["remediation"] if needs_action else None,
        "target_by": target.isoformat() if needs_action else None,
        "trace": {
            "question_id": control.get("question_id"), "answer": answer, "evidence": evidence,
            "rule": f"answer={answer!r}, evidence={evidence!r} -> status={status}; "
                    f"likelihood={likelihood} x impact={control['impact']} = {score}",
            "applies_if": control.get("applies_if"),
            "legal_status": "in force" if in_force else f"commences {eff.isoformat()} ({days_to_effective} days after assessment date)",
        },
    }


def run_assessment(controls: list[dict], responses: dict[str, dict], profile: dict, as_of: date) -> dict:
    """controls: dicts incl. question_id; responses: question_id -> {answer, evidence}."""
    results = [evaluate_control(c, responses.get(c["question_id"]), profile, as_of) for c in controls]
    applicable = [r for r in results if r["applicable"]]
    assessed = [r for r in applicable if r["status"] != "not_assessed"]
    declared = {"implemented_documented", "implemented_undocumented", "declared_unverified"}
    counts = Counter(r["status"] for r in applicable)

    weight = sum(r["impact"] for r in assessed)
    credit = sum(r["impact"] * CREDIT.get(r["status"], 0) for r in assessed)
    readiness = round(100 * credit / weight) if weight else None

    by_domain: dict[str, dict] = defaultdict(lambda: {"controls": 0, "gaps": 0, "max_risk": 0})
    for r in assessed:
        d = by_domain[r["domain"]]
        d["controls"] += 1
        d["gaps"] += r["status"] in ("potential_gap",)
        d["max_risk"] = max(d["max_risk"], r["risk_score"] or 0)

    actions = sorted((r for r in assessed if r["recommendation"] or r["follow_up"] and r["status"] != "implemented_documented"),
                     key=lambda r: (-(r["risk_score"] or 0), -r["impact"], r["control_id"]))
    scope = derive_scope(profile)
    return {
        "as_of": as_of.isoformat(),
        "scope": scope,
        "summary": {
            "controls_total": len(results), "controls_applicable": len(applicable), "controls_assessed": len(assessed),
            "not_applicable": len(results) - len(applicable),
            "potential_gaps": counts["potential_gap"],
            "partial": counts["partially_implemented"] + counts["partially_implemented_no_evidence"],
            "needs_assessment": counts["needs_assessment"],
            "declared_implemented": sum(counts[s] for s in declared),
            "declared_without_documentation": counts["implemented_undocumented"] + counts["declared_unverified"],
            "readiness_index": readiness,
            "priority_counts": dict(Counter(r["priority"] for r in assessed if r["priority"])),
            "readiness_note": "Indicative internal index weighted by control impact. It is not a legal compliance score.",
        },
        "by_domain": dict(by_domain),
        "controls": results,
        "actions": [r["control_id"] for r in actions],
    }
