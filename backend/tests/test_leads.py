from tests.conftest import fill_assessment


def body(aid=None, **kw):
    b = {"contact_name": "Ada Admin", "business_email": "ada@acme.example.com", "assistance_areas": ["gap_remediation"],
         "preferred_contact": "email", "consent_to_share": True, "assessment_id": aid}
    b.update(kw)
    return b


def test_consent_required(client, auth_a):
    assert client.post("/api/v1/consultations", headers=auth_a, json=body(consent_to_share=False)).status_code == 422


def test_lead_summary_only_when_shared(client, auth_a, auth_b, new_assessment, internal_headers):
    a1 = new_assessment(auth_a, "shared")
    fill_assessment(client, auth_a, a1)
    r1 = client.post("/api/v1/consultations", headers=auth_a, json=body(a1, share_assessment_summary=True, message="call 9876543210"))
    assert r1.status_code == 201
    a2 = new_assessment(auth_b, "private")
    fill_assessment(client, auth_b, a2)
    r2 = client.post("/api/v1/consultations", headers=auth_b, json=body(a2, share_assessment_summary=False, business_email="b@beta.example.com"))
    h = internal_headers()
    leads = client.get("/api/v1/internal/leads", headers=h).json()
    assert len(leads) == 2
    d1 = client.get(f"/api/v1/internal/leads/{r1.json()['lead_id']}", headers=h).json()
    d2 = client.get(f"/api/v1/internal/leads/{r2.json()['lead_id']}", headers=h).json()
    assert d1["assessment_summary"]["potential_gaps"] >= 1 and d1["assessment_reference"] == a1
    assert d2["assessment_summary"] is None and d2["assessment_reference"] is None
    assert "9876543210" not in str(d1)
    assert "responses" not in d1 and "controls" not in str(d1.get("assessment_summary", {}))   # no raw answers / control detail


def test_status_workflow_history_and_rbac(client, auth_a, internal_headers):
    lid = client.post("/api/v1/consultations", headers=auth_a, json=body()).json()["lead_id"]
    c = internal_headers("consultant", "c1@firm.example.com")
    admin = internal_headers("platform_admin", "admin@firm.example.com")
    assert client.patch(f"/api/v1/internal/leads/{lid}/status", headers=c, json={"status": "bogus"}).status_code == 422
    assert client.patch(f"/api/v1/internal/leads/{lid}/status", headers=c, json={"status": "contacted"}).status_code == 200
    assert client.post(f"/api/v1/internal/leads/{lid}/notes", headers=c, json={"note": "Spoke to ravi@x.in"}).status_code == 201
    assert client.patch(f"/api/v1/internal/leads/{lid}/assign", headers=c, json={"assigned_to": None}).status_code == 403   # admin only
    assert client.patch(f"/api/v1/internal/leads/{lid}/assign", headers=admin, json={"assigned_to": None}).status_code == 200
    d = client.get(f"/api/v1/internal/leads/{lid}", headers=admin).json()
    assert [h["to"] for h in d["history"]] == ["new", "contacted"]
    assert any(a["action"] == "viewed" for a in d["activity"]) and "ravi@x.in" not in str(d["activity"])
    assert client.get("/api/v1/consultations", headers=auth_a).json()[0]["status"] == "contacted"
    # internal dashboard is not reachable by client tokens
    assert client.get(f"/api/v1/internal/leads/{lid}", headers=auth_a).status_code == 403
