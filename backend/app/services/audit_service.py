import uuid
from typing import Any, Optional
from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog


def record_audit_event(
    db: Session,
    *,
    action: str,
    resource_type: str,
    resource_id: Optional[str] = None,
    actor_user_id: Optional[uuid.UUID] = None,
    actor_role: Optional[str] = None,
    status: str = "success",
    ip_address: Optional[str] = None,
    details: Optional[dict[str, Any]] = None,
    error_message: Optional[str] = None,
) -> AuditLog:
    """Persist an audit log entry. Never include passwords, secrets, or JWT tokens."""
    entry = AuditLog(
        actor_user_id=actor_user_id,
        actor_role=actor_role,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        status=status,
        ip_address=ip_address,
        details=details,
        error_message=error_message,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry
