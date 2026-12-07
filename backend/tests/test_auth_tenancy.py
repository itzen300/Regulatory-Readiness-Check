from tests.conftest import PW, fill_assessment


def test_register_login_me_and_weak_password(client):
    bad = client.post("/api/v1/auth/register", json={"organization_name": "X Co", "full_name": "Xa", "email": "x@x.example.com", "password": "short"})
    assert bad.status_code == 422
    r = client.post("/api/v1/auth/register", json={"organization_name": "X Co", "full_name": "Xa", "email": "x@x.example.com", "password": PW})
    assert r.status_code == 201
    dup = client.post("/api/v1/auth/register", json={"organization_name": "X Co", "full_name": "Xa", "email": "X@x.example.com", "password": PW})
    assert dup.status_code == 409
    tok = client.post("/api/v1/auth/login", json={"email": "x@x.example.com", "password": PW}).json()["access_token"]
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tok}"})
    assert me.json()["role"] == "org_admin" and "password" not in me.text


def test_login_lockout_after_repeated_failures(client, make_client_user):
    make_client_user()
    for _ in range(5):
        assert client.post("/api/v1/auth/login", json={"email": "admin@acme.example.com", "password": "wrong-Password-1"}).status_code == 401
    assert client.post("/api/v1/auth/login", json={"email": "admin@acme.example.com", "password": PW}).status_code == 429


def test_unauthenticated_and_tampered_tokens_rejected(client):
    assert client.get("/api/v1/assessments").status_code == 401
    assert client.get("/api/v1/assessments", headers={"Authorization": "Bearer abc.def.ghi"}).status_code == 401


def test_tenant_isolation_assessments_reports_assistant_leads(client, auth_a, auth_b, new_assessment):
    aid = new_assessment(auth_a)
    fill_assessment(client, auth_a, aid)
    for method, path, kw in [
        ("get", f"/api/v1/assessments/{aid}", {}),
        ("get", f"/api/v1/assessments/{aid}/questionnaire", {}),
        ("get", f"/api/v1/assessments/{aid}/results", {}),
        ("get", f"/api/v1/assessments/{aid}/report.pdf", {}),
        ("put", f"/api/v1/assessments/{aid}/responses/P-01", {"json": {"answer": "bfsi"}}),
        ("post", f"/api/v1/assessments/{aid}/complete", {}),
        ("post", f"/api/v1/assessments/{aid}/clone", {}),
        ("get", f"/api/v1/assessments/{aid}/activities", {}),
        ("post", "/api/v1/assistant/ask", {"json": {"question": "What are reasonable security safeguards?", "assessment_id": aid}}),
        ("post", "/api/v1/consultations", {"json": {"contact_name": "Bob", "business_email": "b@beta.example.com", "assistance_areas": ["gap_remediation"],
                                                     "consent_to_share": True, "share_assessment_summary": True, "assessment_id": aid}}),
    ]:
        r = getattr(client, method)(path, headers=auth_b, **kw)
        assert r.status_code == 404, (method, path, r.status_code, r.text)
    assert client.get("/api/v1/assessments", headers=auth_b).json() == []
    assert len(client.get("/api/v1/assessments", headers=auth_a).json()) == 1


def test_client_cannot_use_internal_endpoints(client, auth_a):
    assert client.get("/api/v1/internal/leads", headers=auth_a).status_code == 403
    assert client.post("/api/v1/internal/users", headers=auth_a, json={"email": "e@e.example.com", "full_name": "Eve E", "password": PW}).status_code == 403


def test_internal_user_cannot_use_client_endpoints(client, internal_headers):
    h = internal_headers()
    assert client.post("/api/v1/assessments", headers=h, json={"name": "nope"}).status_code == 403


def test_security_headers_present(client):
    r = client.get("/healthz")
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["x-frame-options"] == "DENY"
