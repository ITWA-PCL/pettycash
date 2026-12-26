"""
Central IAM v2.20.0 — Non-Blocking Best-Effort Spoke Log Shipper (Sections 17.3–17.4).

- Redacts sensitive keys in details before transmitting or displaying.
- Uses transaction.on_commit + bounded daemon worker pool so shipping never blocks
  or breaks primary authentication / claim / admin workflows.
- Enforces SSRF validation (allow_private=True for corporate LAN/Docker), timeout=2.5s,
  and allow_redirects=False.
- Falls back gracefully: unshipped rows remain with ciam_shipped_at=NULL and are
  automatically picked up by Mode C Heartbeat (logs[]) on the next sync cycle.
"""
from concurrent.futures import ThreadPoolExecutor
import json
import logging
import sys
import threading
from typing import Any, Dict, Iterable, List, Optional

import requests
from django.conf import settings
from django.db import close_old_connections, transaction
from django.utils import timezone

from apps.core.ciam_event_taxonomy import resolve_event_metadata
from apps.core.url_safety import validate_outbound_url

logger = logging.getLogger("ciam_log_shipper")

CIAM_LOG_BATCH_LIMIT = 100
CIAM_LOG_TIMEOUT_SECONDS = 2.5
_REDACTED_VALUE = "***REDACTED***"
_SENSITIVE_KEY_MARKERS = (
    "password",
    "passwd",
    "secret",
    "token",
    "api_key",
    "apikey",
    "authorization",
    "cookie",
    "private_key",
    "credential",
)

_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="ciam-log-shipper")
_queue_semaphore = threading.BoundedSemaphore(64)


def _is_sensitive_key(key: Any) -> bool:
    lowered = str(key).strip().lower()
    return any(marker in lowered for marker in _SENSITIVE_KEY_MARKERS)


def redact_sensitive_data(value: Any) -> Any:
    """Recursively mask sensitive keys inside dict/list/JSON string payloads."""
    if isinstance(value, dict):
        return {
            k: (_REDACTED_VALUE if _is_sensitive_key(k) else redact_sensitive_data(v))
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [redact_sensitive_data(item) for item in value]
    if isinstance(value, tuple):
        return [redact_sensitive_data(item) for item in value]
    if isinstance(value, str):
        stripped = value.strip()
        if stripped.startswith(("{", "[")):
            try:
                parsed = json.loads(stripped)
            except (ValueError, TypeError):
                return value
            return redact_sensitive_data(parsed)
        return value
    return value


def _parse_details(raw_details: Any) -> Dict[str, Any]:
    if isinstance(raw_details, dict):
        return redact_sensitive_data(raw_details)
    if not raw_details:
        return {}
    if isinstance(raw_details, str):
        try:
            parsed = json.loads(raw_details)
            if isinstance(parsed, dict):
                return redact_sensitive_data(parsed)
            return {"value": redact_sensitive_data(parsed)}
        except (ValueError, TypeError):
            return {"message": raw_details}
    return {"value": str(raw_details)}


def _map_ingest_status(status: str) -> str:
    lowered = (status or "").strip().lower()
    if lowered in ("success", "info"):
        return "SUCCESS"
    if lowered == "warning":
        return "WARNING"
    return "FAILED"


def build_ciam_ingest_event(
    tx,
    *,
    actor_username: Optional[str] = None,
    target_username: Optional[str] = None,
) -> Dict[str, Any]:
    """Build a Central IAM v2.20.0 log ingestion event dict from a TransactionLog row."""
    resolved_event_id, resolved_severity, action_type, event_category = resolve_event_metadata(
        tx.category, tx.action, tx.status
    )
    safe_details = _parse_details(tx.details)

    triggered = (tx.triggered_by or "").strip()
    if actor_username is not None and actor_username.strip():
        actor = actor_username.strip()
    elif triggered.startswith("user:"):
        actor = triggered.removeprefix("user:").strip()
    else:
        actor = triggered or "system"

    if target_username is not None and target_username.strip():
        target = target_username.strip()
    else:
        raw_target = (
            safe_details.get("username")
            or safe_details.get("user")
            or safe_details.get("target")
            or ""
        )
        target = str(raw_target).strip() if not isinstance(raw_target, (dict, list)) else ""

    occurred_at = (tx.created_at or timezone.now()).isoformat()
    return {
        "event_id": int(tx.event_id or resolved_event_id),
        "action_type": action_type,
        "category": event_category,
        "severity": (tx.severity or resolved_severity).upper(),
        "actor_username": actor[:100],
        "target_username": target[:100],
        "status": _map_ingest_status(tx.status),
        "reason": (tx.message or "")[:500],
        "ip_address": (tx.ip_address or "127.0.0.1 (SYSTEM)")[:50],
        "external_event_id": f"pettycash-tx-{tx.pk}",
        "occurred_at": occurred_at,
        "details": safe_details,
    }


def is_auto_shipping_enabled() -> bool:
    """
    Disabled automatically during Django test runs unless explicitly overridden via
    CIAM_LOG_SHIPPING_ENABLED=True, so unit tests never issue unexpected HTTP calls.
    """
    explicit = getattr(settings, "CIAM_LOG_SHIPPING_ENABLED", None)
    if isinstance(explicit, bool):
        return explicit
    return "test" not in sys.argv


def ship_logs_batch(
    tx_logs: Iterable[Any],
    *,
    config=None,
    timeout: float = CIAM_LOG_TIMEOUT_SECONDS,
    actor_username: Optional[str] = None,
    target_username: Optional[str] = None,
) -> bool:
    """
    Send up to 100 TransactionLog records to POST {ciam_base_url}/api/v1/logs/ingest.
    Marks ciam_shipped_at on 2xx response. Always fails silently (never raises).
    """
    from apps.core.ciam_agent import CIAM_FRAMEWORK_VERSION
    from apps.core.models import TransactionLog
    from apps.core.system_settings import get_system_settings

    batch = [tx for tx in list(tx_logs)[:CIAM_LOG_BATCH_LIMIT] if tx is not None and getattr(tx, "pk", None)]
    if not batch:
        return False

    try:
        cfg = config or get_system_settings()
        if not (getattr(cfg, "ciam_sso_enabled", False) or getattr(cfg, "ciam_enabled", False)):
            return False
        raw_base = (getattr(cfg, "ciam_base_url", "") or "").strip().rstrip("/")
        api_key = (getattr(cfg, "ciam_m2m_key", "") or getattr(cfg, "ciam_client_secret", "") or "").strip()
        if not raw_base or not api_key:
            return False

        try:
            base_url = validate_outbound_url(raw_base, allow_private=True)
        except ValueError as exc:
            logger.warning("Skipping CIAM log shipping: invalid base URL (%s)", exc)
            return False

        events = [
            build_ciam_ingest_event(
                tx,
                actor_username=actor_username if len(batch) == 1 else None,
                target_username=target_username if len(batch) == 1 else None,
            )
            for tx in batch
        ]
        headers = {
            "Content-Type": "application/json",
            "X-Spoke-App-Code": "pettycash",
            "X-Management-API-Key": api_key,
            "X-CIAM-Framework-Version": CIAM_FRAMEWORK_VERSION,
        }
        payload = {"app_code": "pettycash", "events": events}
        res = requests.post(
            f"{base_url}/api/v1/logs/ingest",
            headers=headers,
            json=payload,
            timeout=timeout,
            allow_redirects=False,
        )
        if 200 <= res.status_code < 300:
            pks = [tx.pk for tx in batch]
            TransactionLog.objects.filter(pk__in=pks).update(ciam_shipped_at=timezone.now())
            return True
        logger.warning("CIAM log ingest returned HTTP %s", res.status_code)
        return False
    except Exception as exc:
        logger.warning("CIAM log ingest failed (%s)", type(exc).__name__)
        return False


def _run_background_ship(tx_pk: int, actor_username: Optional[str], target_username: Optional[str]) -> None:
    try:
        close_old_connections()
        from apps.core.models import TransactionLog

        tx = TransactionLog.objects.filter(pk=tx_pk, ciam_shipped_at__isnull=True).first()
        if tx is not None:
            ship_logs_batch([tx], actor_username=actor_username, target_username=target_username)
    except Exception as exc:
        logger.warning("Background CIAM log ship failed (%s)", type(exc).__name__)
    finally:
        close_old_connections()
        _queue_semaphore.release()


def schedule_log_shipping(
    tx,
    *,
    actor_username: Optional[str] = None,
    target_username: Optional[str] = None,
) -> None:
    """Enqueue a non-blocking log ship after the current DB transaction commits."""
    if tx is None or not getattr(tx, "pk", None) or not is_auto_shipping_enabled():
        return

    tx_pk = tx.pk

    def _submit() -> None:
        if not _queue_semaphore.acquire(blocking=False):
            return
        try:
            _executor.submit(_run_background_ship, tx_pk, actor_username, target_username)
        except Exception:
            _queue_semaphore.release()

    transaction.on_commit(_submit)
