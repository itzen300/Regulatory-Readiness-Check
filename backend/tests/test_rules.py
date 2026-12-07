from datetime import date

from app.services.compliance import rules

AS_OF = date(2026, 12, 7)
CTRL = {"control_id": "DP-X", "title": "t", "domain": "Security", "legal_refs": ["Section 8(5)"], "basis": "rule",
        "requirement": "r", "applies_if": None, "effective_date": date(2027, 5, 13), "impact": 5, "evidence_examples": [],
        "remediation": "fix", "phase": "0-30", "owner_suggestion": "x", "question_id": "Q-X"}


def ev(answer, evidence=None, ctrl=CTRL, profile=None):
    return rules.evaluate_control(ctrl, {"answer": answer, "evidence": evidence}, profile or {"role": "fiduciary"}, AS_OF)


def test_condition_evaluator_all_any_and_missing_field():
    p = {"role": "fiduciary", "children_data": "yes"}
    assert rules.eval_condition(None, p)
    assert rules.eval_condition({"all": [{"field": "role", "op": "eq", "value": "fiduciary"}, {"field": "children_data", "op": "in", "value": ["yes"]}]}, p)
    assert not rules.eval_condition({"any": [{"field": "role", "op": "eq", "value": "processor"}, {"field": "nope", "op": "in", "value": ["x"]}]}, p)


def test_status_and_risk_matrix():
    assert ev("not_implemented")["status"] == "potential_gap" and ev("not_implemented")["risk_score"] == 25
    assert ev("not_implemented")["priority"] == "critical"
    assert ev("implemented", "documented")["status"] == "implemented_documented"
    assert ev("implemented", "documented")["risk_score"] == 5 and ev("implemented", "documented")["priority"] == "low"
    # declared with no evidence must NOT be treated as fully implemented
    assert ev("implemented")["status"] == "declared_unverified" and ev("implemented")["recommendation"]
    assert ev("implemented", "informal")["status"] == "implemented_undocumented"
    assert ev("partial", "documented")["status"] == "partially_implemented"
    assert ev("unknown")["status"] == "needs_assessment"


def test_effective_dates_are_respected():
    r = ev("not_implemented")
    assert r["in_force"] is False and r["days_to_effective"] == (date(2027, 5, 13) - AS_OF).days
    later = rules.evaluate_control(CTRL, {"answer": "not_implemented"}, {"role": "fiduciary"}, date(2027, 6, 1))
    assert later["in_force"] is True
    # remediation target never later than the commencement date while it is still in the future
    assert date.fromisoformat(r["target_by"]) <= date(2027, 5, 13)


def test_applicability_gates_controls():
    child = {**CTRL, "applies_if": {"field": "children_data", "op": "in", "value": ["yes", "unsure"]}}
    assert ev("not_implemented", ctrl=child, profile={"children_data": "no"})["status"] == "not_applicable"
    assert ev("not_implemented", ctrl=child, profile={"children_data": "unsure"})["applicable"] is True


def test_scope_and_sdf_indicator():
    assert rules.derive_scope({"collects_digital_pd": "no", "serves_india": "yes", "role": "fiduciary"})["act_applicability"] == "likely_not_in_scope"
    assert rules.derive_scope({"collects_digital_pd": "yes", "serves_india": "unsure", "role": "fiduciary"})["act_applicability"] == "needs_legal_review"
    assert rules.derive_scope({"collects_digital_pd": "yes", "serves_india": "yes", "role": "fiduciary", "scale": ">1M"})["sdf_indicator"] == "possible"
    assert rules.derive_scope({"collects_digital_pd": "yes", "serves_india": "yes", "role": "fiduciary", "scale": "<10k"})["sdf_indicator"] == "unlikely"


def test_run_assessment_summary_counts():
    c2 = {**CTRL, "control_id": "DP-Y", "question_id": "Q-Y", "impact": 2}
    out = rules.run_assessment([CTRL, c2], {"Q-X": {"answer": "not_implemented"}, "Q-Y": {"answer": "implemented", "evidence": "documented"}},
                               {"role": "fiduciary", "serves_india": "yes", "collects_digital_pd": "yes"}, AS_OF)
    s = out["summary"]
    assert s["potential_gaps"] == 1 and s["declared_implemented"] == 1 and s["controls_assessed"] == 2
    assert 0 <= s["readiness_index"] <= 100 and out["actions"][0] == "DP-X"
