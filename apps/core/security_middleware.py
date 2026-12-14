"""Middleware for JSON payload limits and Admin login rate limiting (API4, API6)."""
from django.http import HttpResponse, JsonResponse
from django.urls import reverse

from apps.accounts.bot_defense import extract_client_ip, spoke_rate_limiter
from apps.core.audit import record_transaction_log

MAX_JSON_PAYLOAD_BYTES = 2 * 1024 * 1024  # 2 MB (OWASP API4:2023)
PAYLOAD_LIMITED_PREFIXES = ("/api/", "/telegram/webhook/", "/line/webhook/")


class JsonPayloadLimitMiddleware:
    """Reject oversized JSON/webhook bodies (> 2 MB) with HTTP 413 without affecting file uploads."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if (
            request.method in ("POST", "PUT", "PATCH")
            and request.path.startswith(PAYLOAD_LIMITED_PREFIXES)
        ):
            content_length = request.META.get("CONTENT_LENGTH")
            size = None
            if content_length:
                try:
                    size = int(content_length)
                except (TypeError, ValueError):
                    res = JsonResponse({"ok": False, "detail": "Invalid Content-Length header."}, status=400)
                    res["Cache-Control"] = "no-store"
                    return res
            if size is not None and size > MAX_JSON_PAYLOAD_BYTES:
                res = JsonResponse(
                    {"ok": False, "detail": "Request payload too large (max 2 MB)."},
                    status=413,
                )
                res["Cache-Control"] = "no-store"
                return res
            if size is None and len(request.body) > MAX_JSON_PAYLOAD_BYTES:
                res = JsonResponse(
                    {"ok": False, "detail": "Request payload too large (max 2 MB)."},
                    status=413,
                )
                res["Cache-Control"] = "no-store"
                return res
        return self.get_response(request)


class AdminLoginRateLimitMiddleware:
    """Apply SpokeRateLimiter (10 req / 60s) to Django Admin POST /admin/login/."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.method == "POST":
            try:
                admin_login_path = reverse("admin:login")
            except Exception:
                admin_login_path = "/admin/login/"
            if request.path == admin_login_path:
                client_ip = extract_client_ip(request)
                allowed, retry_after = spoke_rate_limiter.is_allowed(client_ip)
                if not allowed:
                    record_transaction_log(
                        category="bot_defense",
                        action="IP_RATE_LIMITED",
                        status="warning",
                        message=f"คำขอเข้าสู่ระบบ Admin ถี่เกินกำหนด ({client_ip})",
                        details={"ip": client_ip, "path": request.path, "retry_after": retry_after},
                        triggered_by="system:bot_defense",
                        request=request,
                    )
                    res = HttpResponse(
                        f"คำขอเข้าสู่ระบบถี่เกินกำหนด กรุณารอ {retry_after} วินาที แล้วลองใหม่อีกครั้ง",
                        status=429,
                        content_type="text/plain; charset=utf-8",
                    )
                    res["Retry-After"] = str(retry_after)
                    res["Cache-Control"] = "no-store"
                    return res
        return self.get_response(request)
