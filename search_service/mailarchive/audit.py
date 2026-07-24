from __future__ import annotations

from typing import Any

from .models import MailSearchAudit


def client_ip(request) -> str | None:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if forwarded:
        return forwarded.split(",", 1)[0].strip() or None
    return request.META.get("REMOTE_ADDR") or None


def write_audit(
    request,
    action: str,
    *,
    message_id: int | None = None,
    attachment_id: int | None = None,
    params: dict[str, Any] | None = None,
    result: str = "SUCCESS",
    detail: dict[str, Any] | None = None,
    username: str | None = None,
) -> None:
    """Best-effort audit logging. An audit failure must not block mail access."""
    try:
        resolved_username = username
        if resolved_username is None:
            user = getattr(request, "user", None)
            resolved_username = user.get_username() if user and user.is_authenticated else "anonymous"
        MailSearchAudit.objects.create(
            username=resolved_username or "anonymous",
            action=action[:32],
            message_metadata_id=message_id,
            attachment_id=attachment_id,
            query_params=params or {},
            client_ip=client_ip(request),
            user_agent=(request.META.get("HTTP_USER_AGENT") or "")[:2000],
            http_method=(request.method or "")[:10],
            request_path=(request.path or "")[:4000],
            result=(result or "SUCCESS")[:16],
            detail=detail or {},
        )
    except Exception:
        # Avoid breaking the archive if the audit table is temporarily unavailable.
        return
