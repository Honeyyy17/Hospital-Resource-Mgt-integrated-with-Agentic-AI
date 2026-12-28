"""Append-only audit logging helper."""

from typing import Any

from sqlalchemy.orm import Session

from database.models import AuditLog


def record_audit(
    db: Session,
    *,
    actor_id: str | None,
    actor_type: str,
    action: str,
    entity_type: str,
    entity_id: str | None = None,
    details: dict[str, Any] | None = None,
) -> AuditLog:
    entry = AuditLog(
        actor_id=actor_id,
        actor_type=actor_type,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=details or {},
    )
    db.add(entry)
    return entry
