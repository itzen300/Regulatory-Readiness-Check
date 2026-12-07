from tests.conftest import PROFILE, fill_assessment


def test_conditional_questions_and_validation(client, auth_a, new_assessment):
    aid = new_assessment(auth_a)
    qn = client.get(f"/api/v1/assessments/{aid}/questionnaire", headers=auth_a).json()
    assert all(q["kind"] == "profile" for q in qn["questions"])          # controls hidden until profile is known
    ids = {q["id"] for q in qn["questions"]}
    assert "P-06" not in ids                                              # processor-only question hidden for unknown role
    r = client.put(f"/api/v1/assessments/{aid}/responses/P-03", json={"answer": "maybe"}, headers=auth_a)
    assert r.status_code == 422
    r = client.put(f"/api/v1/assessments/{aid}/responses/Q-001", json={"answer": "implemented"}, headers=auth_a)
    assert r.status_code == 422                                           # not yet visible


def test_children_controls_only_when_children_data(client, auth_a, auth_b, new_assessment):
    a = new_assessment(auth_a)
    qa = fill_assessment(client, auth_a, a)
    assert any(q["control_id"] == "DP-019" for q in qa["questions"])
    b = new_assessment(auth_b)
    qb = fill_assessment(client, auth_b, b, profile={**PROFILE, "P-09": "no"})
    assert not any(q["control_id"] in ("DP-019", "DP-020") for q in qb["questions"])
    p6 = client.get(f"/api/v1/assessments/{b}/questionnaire", headers=auth_b).json()
    assert p6["scope"]["act_applicability"] == "likely_applies"


def test_complete_requires_all_answers_then_is_immutable(client, auth_a, new_assessment):
    aid = new_assessment(auth_a)
    for qid, ans in PROFILE.items():
        client.put(f"/api/v1/assessments/{aid}/responses/{qid}", json={"answer": ans}, headers=auth_a)
    r = client.post(f"/api/v1/assessments/{aid}/complete", headers=auth_a)
    assert r.status_code == 422
    fill_assessment(client, auth_a, aid, "implemented", "documented")
    done = client.post(f"/api/v1/assessments/{aid}/complete", headers=auth_a)
    assert done.status_code == 200 and done.json()["summary"]["potential_gaps"] == 0
    assert client.put(f"/api/v1/assessments/{aid}/responses/P-01", json={"answer": "bfsi"}, headers=auth_a).status_code == 409
    rev = client.post(f"/api/v1/assessments/{aid}/clone", headers=auth_a)
    assert rev.status_code == 201 and rev.json()["status"] == "in_progress"


def test_results_trace_and_pii_redaction_in_notes(client, auth_a, new_assessment):
    aid = new_assessment(auth_a)
    qn = fill_assessment(client, auth_a, aid)
    qid = next(q["id"] for q in qn["questions"] if q["control_id"] == "DP-009")
    r = client.put(f"/api/v1/assessments/{aid}/responses/{qid}", headers=auth_a,
                   json={"answer": "not_implemented", "note": "ping ravi@corp.in or 9876543210, aadhaar 1234 5678 9012"})
    note = next(q for q in r.json()["questions"] if q["id"] == qid)["note"]
    assert "ravi@corp.in" not in note and "9876543210" not in note and "1234 5678 9012" not in note
    res = client.get(f"/api/v1/assessments/{aid}/results", headers=auth_a).json()
    c = next(x for x in res["controls"] if x["control_id"] == "DP-009")
    assert c["status"] == "potential_gap" and c["risk_score"] == 25 and "likelihood=5 x impact=5" in c["trace"]["rule"]
    assert res["preliminary"] is True and res["summary"]["potential_gaps"] >= 1


def test_activity_descriptions_are_redacted_and_scoped(client, auth_a, auth_b, new_assessment):
    aid = new_assessment(auth_a)
    r = client.post(f"/api/v1/assessments/{aid}/activities", headers=auth_a,
                    json={"name": "Patient intake", "purpose": "Booking, contact 9876543210", "data_categories": ["contact"], "lawful_ground": "consent"})
    assert r.status_code == 201 and "9876543210" not in r.text
    assert client.get(f"/api/v1/assessments/{aid}/activities", headers=auth_b).status_code == 404


def test_report_pdf_and_html_escape(client, make_client_user, new_assessment):
    h = make_client_user('<script>alert(1)</script> Corp', "xss@corp.example.com")
    aid = new_assessment(h)
    fill_assessment(client, h, aid)
    client.post(f"/api/v1/assessments/{aid}/complete", headers=h)
    pdf = client.get(f"/api/v1/assessments/{aid}/report.pdf", headers=h)
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF") and len(pdf.content) > 3000
    html = client.get(f"/api/v1/assessments/{aid}/report.html", headers=h)
    assert html.status_code == 200 and "<script>alert(1)</script>" not in html.text and "&lt;script&gt;" in html.text
    assert "Executive summary" in html.text and "not a legal opinion" in html.text.lower()
    assert "default-src 'none'" in html.headers["content-security-policy"]
