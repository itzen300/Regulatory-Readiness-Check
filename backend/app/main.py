"""FastAPI entry point."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select

from app.api.v1 import assessments, assistant, auth, knowledge, leads, reports
from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine
from app import models  # noqa: F401  (register tables)
from app.models.knowledge import RegulatoryDocument
from app.services.knowledge.service import seed_all

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    if not settings.is_production:           # production schema is managed by Alembic
        Base.metadata.create_all(engine)
    with SessionLocal() as db:
        if db.scalar(select(RegulatoryDocument.document_id).limit(1)) is None:
            seed_all(db)
    yield


app = FastAPI(title="DPDPA Compliance Enablement & Privacy Readiness Platform", version="1.0.0", lifespan=lifespan,
              docs_url=None if settings.is_production else "/docs",
              redoc_url=None, openapi_url=None if settings.is_production else "/openapi.json")

app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origin_list, allow_credentials=False,
                   allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"], allow_headers=["Authorization", "Content-Type"])


@app.middleware("http")
async def security_headers(request: Request, call_next):
    resp = await call_next(request)
    h = resp.headers
    h.setdefault("X-Content-Type-Options", "nosniff")
    h.setdefault("X-Frame-Options", "DENY")
    h.setdefault("Referrer-Policy", "no-referrer")
    h.setdefault("Permissions-Policy", "geolocation=(), camera=(), microphone=()")
    if settings.is_production:
        h.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    if not request.url.path.startswith(("/docs", "/openapi")):
        h.setdefault("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
    if request.url.path.startswith("/api/v1/auth"):
        h.setdefault("Cache-Control", "no-store")
    return resp


@app.get("/healthz", include_in_schema=False)
def healthz():
    return {"status": "ok"}


for r in (auth.router, knowledge.router, assessments.router, reports.router, assistant.router, leads.router):
    app.include_router(r, prefix="/api/v1")
