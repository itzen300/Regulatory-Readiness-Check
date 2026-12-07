"""Append-only audit trail for security-relevant events."""
from __future__ import annotations

from fastapi import Request
from sqlalchemy.orm import Session

from app.models.audit import AuditLog


def audit(db: Session, action: str, *, request: Request | None = None, user=None, org_id: str | None = None,
          resource_type: str | None = None, resource_id: str | None = None, detail: dict | None = None,
          commit: bool = True) -> None:
    db.add(AuditLog(
        action=action, actor_id=getattr(user, "id", None),
        org_id=org_id or getattr(user, "org_id", None),
        resource_type=resource_type, resource_id=resource_id,
        ip=(request.client.host if request and request.client else None), detail=detail,
    ))
    if commit:
        db.commit()
