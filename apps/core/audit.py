import json
from typing import Any, Optional
from .models import AdminAuditLog, TransactionLog


def log_event(actor, action: str, target: str = "", detail: str = ""):
    """Store an administrator-visible record of a key business event."""
    return AdminAuditLog.objects.create(actor=actor, action=action, target=target, detail=detail)


def record_transaction_log(
    category: str,
    action: str,
    status: str = "success",
    message: str = "",
    details: Optional[Any] = None,
    records_count: int = 0,
    duration_ms: int = 0,
    triggered_by: str = "system",
    *,
    request=None,
    ip_address: Optional[str] = None,
) -> TransactionLog:
    """
    Standardized ISO 27001 Security Audit Log (v2.15.0 Section 2.2 & Section 4).
    """
    if isinstance(ip_address, str) and ip_address.strip():
        resolved_ip = ip_address.strip()
    elif request is not None:
        from apps.accounts.bot_defense import extract_client_ip
        resolved_ip = extract_client_ip(request) or "127.0.0.1"
    else:
        resolved_ip = "127.0.0.1 (SYSTEM)"

    if details is not None and not isinstance(details, str):
        try:
            details_str = json.dumps(details, ensure_ascii=False)
        except Exception:
            details_str = str(details)
    else:
        details_str = details or ""

    return TransactionLog.objects.create(
        category=category,
        action=action,
        status=status,
        ip_address=resolved_ip[:50],
        message=message[:500],
        details=details_str,
        records_count=records_count,
        duration_ms=duration_ms,
        triggered_by=triggered_by[:100],
    )
