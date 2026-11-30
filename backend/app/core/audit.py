from typing import Any, Dict, Optional
from fastapi import Request
from sqlalchemy.orm import Session

SENSITIVE_KEY_FRAGMENTS = (
    "password",
    "secret",
    "token",
    "cookie",
    "authorization",
    "hash",
    "credential",
    "api_key",
    "private_key",
)


def sanitize_metadata(data: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not data:
        return None
    sanitized: Dict[str, Any] = {}
    for key, value in data.items():
        low_key = str(key).lower()
        if any(frag in low_key for frag in SENSITIVE_KEY_FRAGMENTS):
            sanitized[key] = "[REDACTED]"
        elif isinstance(value, dict):
            sanitized[key] = sanitize_metadata(value)
        elif isinstance(value, list):
            sanitized[key] = [
                sanitize_metadata(item) if isinstance(item, dict) else item
                for item in value
            ]
        else:
            sanitized[key] = value
    return sanitized


def get_client_ip(request: Optional[Request]) -> Optional[str]:
    if request is None:
        return None
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    if request.client:
        return request.client.host[:64]
    return None


def record_audit_log(
    db: Session,
    *,
    action: str,
    entity_type: str,
    entity_id: Optional[str] = None,
    actor_user_id: Optional[int] = None,
    actor_role: Optional[str] = None,
    status: str = "success",
    details: Optional[Dict[str, Any]] = None,
    request: Optional[Request] = None,
) -> None:
    from app.models.engagement import AuditLog

    log = AuditLog(
        actor_user_id=actor_user_id,
        actor_role=actor_role,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        status=status,
        ip_address=get_client_ip(request),
        user_agent=(request.headers.get("user-agent", "")[:255] if request else None),
        details=sanitize_metadata(details),
    )
    db.add(log)
