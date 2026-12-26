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
    event_id: Optional[int] = None,
    severity: Optional[str] = None,
    actor_username: Optional[str] = None,
    target_username: Optional[str] = None,
    ship_to_ciam: bool = True,
) -> TransactionLog:
    """
    Standardized ISO 27001 Security Audit Log (v2.20.0 Section 2.2, 4 & 17.2-17.3).
    Automatically resolves Windows-aligned event_id & severity and schedules
    non-blocking best-effort shipping to Central IAM when enabled.
    """
    from .ciam_event_taxonomy import resolve_event_metadata

    if isinstance(ip_address, str) and ip_address.strip():
        resolved_ip = ip_address.strip()
    elif request is not None:
        from apps.accounts.bot_defense import extract_client_ip
        resolved_ip = extract_client_ip(request) or "127.0.0.1"
    else:
        resolved_ip = "127.0.0.1 (SYSTEM)"

    resolved_event_id, resolved_severity, _, _ = resolve_event_metadata(category, action, status, details)
    final_event_id = int(event_id) if event_id is not None else resolved_event_id
    final_severity = str(severity).strip().upper() if severity else resolved_severity

    if details is not None and not isinstance(details, str):
        try:
            details_str = json.dumps(details, ensure_ascii=False)
        except Exception:
            details_str = str(details)
    else:
        details_str = details or ""

    tx = TransactionLog.objects.create(
        category=category,
        action=action,
        event_id=final_event_id,
        severity=final_severity[:16],
        status=status,
        ip_address=resolved_ip[:50],
        message=message[:500],
        details=details_str,
        records_count=records_count,
        duration_ms=duration_ms,
        triggered_by=triggered_by[:100],
    )
    if ship_to_ciam:
        from .ciam_log_shipper import schedule_log_shipping
        schedule_log_shipping(tx, actor_username=actor_username, target_username=target_username)
    return tx
