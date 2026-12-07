import os

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["ENVIRONMENT"] = "test"
os.environ["SECRET_KEY"] = "test-secret-key-test-secret-key-0123456789"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import models  # noqa: E402,F401
from app.core import security  # noqa: E402
from app.core.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models.tenancy import User  # noqa: E402
from app.services.ai import rag  # noqa: E402
from app.services.knowledge.service import seed_all  # noqa: E402

PW = "Str0ng-Password-123"


@pytest.fixture(autouse=True)
def fresh_db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    rag._INDEX_CACHE.clear()
    security.reset_throttle()
    with SessionLocal() as db:
        seed_all(db)
    yield


@pytest.fixture
def db():
    with SessionLocal() as s:
        yield s


@pytest.fixture
def client():
    return TestClient(app)


def _register(client, org="Acme Pvt Ltd", email="admin@acme.example.com"):
    r = client.post("/api/v1/auth/register", json={"organization_name": org, "full_name": "Ada Admin", "email": email, "password": PW})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def make_client_user(client):
    return lambda org="Acme Pvt Ltd", email="admin@acme.example.com": _register(client, org, email)


@pytest.fixture
def auth_a(make_client_user):
    return make_client_user()


@pytest.fixture
def auth_b(make_client_user):
    return make_client_user("Beta LLP", "admin@beta.example.com")


@pytest.fixture
def internal_headers(client, db):
    def make(role="consultant", email="consultant@firm.example.com"):
        db.add(User(org_id=None, email=email, full_name="Con Sultant", password_hash=security.hash_password(PW), role=role))
        db.commit()
        r = client.post("/api/v1/auth/login", json={"email": email, "password": PW})
        assert r.status_code == 200
        return {"Authorization": f"Bearer {r.json()['access_token']}"}
    return make


PROFILE = {"P-01": "healthcare", "P-02": "51-250", "P-03": "yes", "P-04": "yes", "P-05": "fiduciary",
           "P-07": ["contact", "health"], "P-08": "10k-1M", "P-09": "yes", "P-10": "yes", "P-11": "no"}


def fill_assessment(client, headers, aid, control_answer="not_implemented", evidence=None, profile=None):
    for qid, ans in (profile or PROFILE).items():
        r = client.put(f"/api/v1/assessments/{aid}/responses/{qid}", json={"answer": ans}, headers=headers)
        assert r.status_code == 200, (qid, r.text)
    qn = client.get(f"/api/v1/assessments/{aid}/questionnaire", headers=headers).json()
    for q in qn["questions"]:
        if q["kind"] == "control":
            body = {"answer": control_answer}
            if evidence:
                body["evidence"] = evidence
            r = client.put(f"/api/v1/assessments/{aid}/responses/{q['id']}", json=body, headers=headers)
            assert r.status_code == 200, r.text
    return qn


@pytest.fixture
def new_assessment(client):
    def make(headers, name="Q1 readiness"):
        r = client.post("/api/v1/assessments", json={"name": name, "as_of_date": "2026-12-07"}, headers=headers)
        assert r.status_code == 201, r.text
        return r.json()["id"]
    return make
