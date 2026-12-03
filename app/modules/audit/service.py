
from sqlalchemy.orm import Session

from app.infrastructure.database.models import AuditLog


def record_audit_event(
    db: Session,
    actor_id: int,
    action: str,
    entity_type: str,
    entity_id: str,
    details: dict | None = None,
) -> AuditLog:
    """Add an audit event to the current database transaction."""

    audit_log = AuditLog(
        actor_id=actor_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=details,
    )

    db.add(audit_log)

    return audit_log
