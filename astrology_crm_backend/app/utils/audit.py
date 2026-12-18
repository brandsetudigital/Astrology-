"""Audit logging helper for recording security and CRM state changes."""

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.users.models import AuditLog


async def record_audit_log(
    db: AsyncSession,
    *,
    action: str,
    resource_type: str,
    actor_user_id: uuid.UUID | None = None,
    resource_id: uuid.UUID | str | None = None,
    ip_address: str | None = None,
    details: dict[str, Any] | None = None,
    description: str | None = None,
) -> AuditLog:
    """Append an immutable audit log entry to the current database session."""
    entry = AuditLog(
        actor_user_id=actor_user_id,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id is not None else None,
        ip_address=ip_address,
        details=details,
        description=description,
    )
    db.add(entry)
    return entry
