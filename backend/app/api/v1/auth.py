from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import audit
from app.core.database import get_db
from app.core.security import (ROLE_ORG_ADMIN, check_login_allowed, clear_login_failures, create_access_token, get_current_user,
                               hash_password, record_login_failure, require_roles, verify_password)
from app.models.audit import AuditLog
from app.models.tenancy import Organization, User
from app.schemas.common import InternalUserIn, LoginIn, RegisterIn, TokenOut, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])
_DUMMY_HASH = hash_password("Dummy-password-for-timing-1")


@router.post("/register", response_model=TokenOut, status_code=201)
def register(body: RegisterIn, request: Request, db: Session = Depends(get_db)):
    email = body.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "An account with these details already exists")
    org = Organization(name=body.organization_name.strip(), industry=body.industry)
    db.add(org)
    db.flush()
    user = User(org_id=org.id, email=email, full_name=body.full_name.strip(),
                password_hash=hash_password(body.password), role=ROLE_ORG_ADMIN)
    db.add(user)
    db.commit()
    audit(db, "auth.register", request=request, user=user, resource_type="organization", resource_id=org.id)
    return TokenOut(access_token=create_access_token(user.id, org.id, user.role))


@router.post("/login", response_model=TokenOut)
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    email = body.email.lower()
    check_login_allowed(request, email)
    user = db.scalar(select(User).where(User.email == email))
    ok = verify_password(body.password, user.password_hash if user else _DUMMY_HASH)  # constant-ish time
    if not (user and ok and user.is_active):
        record_login_failure(request, email)
        audit(db, "auth.login_failed", request=request)
        raise HTTPException(401, "Invalid credentials")
    clear_login_failures(request, email)
    audit(db, "auth.login", request=request, user=user)
    return TokenOut(access_token=create_access_token(user.id, user.org_id, user.role))


@router.get("/me", response_model=UserOut)
def me(user=Depends(get_current_user)):
    return user


@router.get("/audit", tags=["audit"])
def audit_trail(limit: int = 100, user=Depends(require_roles(ROLE_ORG_ADMIN)), db: Session = Depends(get_db)):
    """Organisation admins can review their own organisation's audit events."""
    rows = db.scalars(select(AuditLog).where(AuditLog.org_id == user.org_id).order_by(AuditLog.at.desc()).limit(min(limit, 500)))
    return [{"at": r.at, "action": r.action, "actor_id": r.actor_id, "resource_type": r.resource_type,
             "resource_id": r.resource_id} for r in rows]
