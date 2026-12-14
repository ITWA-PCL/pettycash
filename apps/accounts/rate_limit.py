"""Scoped sliding-window rate limiter for SSO, outbound messaging, and export endpoints (API4, API6)."""
from functools import wraps
import threading
import time
from typing import Dict, List, Tuple

from django.http import HttpResponse, JsonResponse

from apps.accounts.bot_defense import extract_client_ip, spoke_rate_limiter
from apps.core.audit import record_transaction_log


class ScopedRateLimiter:
    def __init__(self):
        self.records: Dict[str, List[float]] = {}
        self.lock = threading.Lock()

    def is_allowed(self, key: str, limit: int, window: int) -> Tuple[bool, int]:
        now = time.time()
        with self.lock:
            timestamps = [t for t in self.records.get(key, []) if t > (now - window)]
            if len(timestamps) >= limit:
                retry_after = max(1, int(timestamps[0] + window - now))
                self.records[key] = timestamps
                return False, retry_after
            timestamps.append(now)
            self.records[key] = timestamps
            return True, 0

    def reset(self):
        with self.lock:
            self.records.clear()


scoped_rate_limiter = ScopedRateLimiter()


def reset_all_rate_limits():
    """Clear both login and scoped rate limit buckets (intended for tests)."""
    scoped_rate_limiter.reset()
    with spoke_rate_limiter.lock:
        spoke_rate_limiter.records.clear()


def _wants_json_429(request) -> bool:
    if request.path.startswith("/api/"):
        return True
    accept = (request.headers.get("Accept") or "").lower()
    if "application/json" in accept:
        return True
    return request.headers.get("X-Requested-With") == "XMLHttpRequest"


def rate_limit(
    scope: str,
    limit: int = 15,
    window: int = 60,
    *,
    methods: Tuple[str, ...] = ("POST",),
    respect_ip_whitelist: bool = True,
    per_user: bool = False,
):
    """Enforce a sliding-window rate limit on sensitive endpoints without breaking whitelisted local calls."""

    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            if methods and request.method not in methods:
                return view_func(request, *args, **kwargs)

            client_ip = extract_client_ip(request)
            if respect_ip_whitelist and client_ip in spoke_rate_limiter.whitelist:
                return view_func(request, *args, **kwargs)

            if per_user and getattr(request, "user", None) and request.user.is_authenticated:
                key = f"{scope}:u:{request.user.pk}:{client_ip}"
            else:
                key = f"{scope}:ip:{client_ip}"

            allowed, retry_after = scoped_rate_limiter.is_allowed(key, limit=limit, window=window)
            if not allowed:
                record_transaction_log(
                    category="rate_limit",
                    action="API_RATE_LIMITED",
                    status="warning",
                    message=f"Rate limit exceeded on {scope} ({client_ip})",
                    details={"scope": scope, "ip": client_ip, "retry_after": retry_after, "path": request.path},
                    triggered_by=(
                        f"user:{request.user.username}"
                        if getattr(request, "user", None) and request.user.is_authenticated
                        else "system:rate_limit"
                    ),
                    request=request,
                )
                msg = f"ส่งคำขอถี่เกินกำหนด กรุณารอ {retry_after} วินาที แล้วลองใหม่อีกครั้ง"
                if _wants_json_429(request):
                    response = JsonResponse({"ok": False, "status": "error", "detail": msg}, status=429)
                else:
                    response = HttpResponse(msg, status=429, content_type="text/plain; charset=utf-8")
                response["Retry-After"] = str(retry_after)
                response["Cache-Control"] = "no-store"
                return response

            return view_func(request, *args, **kwargs)

        return _wrapped

    return decorator
