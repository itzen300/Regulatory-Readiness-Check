"""Bootstrap an internal user: python -m app.scripts.create_internal_user EMAIL "Full Name" ROLE
The password is read from the INTERNAL_USER_PASSWORD env var (never from argv/shell history)."""
import os
import sys

from sqlalchemy import select

from app import models  # noqa: F401
from app.core.database import Base, SessionLocal, engine
from app.core.security import hash_password, validate_password_strength
from app.models.tenancy import User

if __name__ == "__main__":
    if len(sys.argv) != 4 or sys.argv[3] not in ("consultant", "platform_admin"):
        sys.exit('usage: INTERNAL_USER_PASSWORD=... python -m app.scripts.create_internal_user EMAIL "Name" consultant|platform_admin')
    email, name, role = sys.argv[1].lower(), sys.argv[2], sys.argv[3]
    pw = os.environ.get("INTERNAL_USER_PASSWORD", "")
    validate_password_strength(pw)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        if db.scalar(select(User).where(User.email == email)):
            sys.exit("user exists")
        db.add(User(org_id=None, email=email, full_name=name, password_hash=hash_password(pw), role=role))
        db.commit()
        print("created", email, role)
