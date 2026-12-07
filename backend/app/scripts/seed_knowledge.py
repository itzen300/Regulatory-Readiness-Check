"""Idempotent loader: python -m app.scripts.seed_knowledge"""
from app import models  # noqa: F401
from app.core.database import Base, SessionLocal, engine
from app.services.knowledge.service import seed_all

if __name__ == "__main__":
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        print(seed_all(db))
