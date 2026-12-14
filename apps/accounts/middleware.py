import time

from django.contrib.auth import logout as auth_logout
from django.http import JsonResponse
from django.shortcuts import redirect
from django.urls import reverse
from apps.core.audit import record_transaction_log
from apps.core.system_settings import get_system_settings
from .ciam_sso import SSO_FORCE_REAUTH_SESSION_KEY, build_ciam_idle_logout_url
from .return_target import remember_setup_target, safe_target


def _is_m2m_directory_request(request) -> bool:
    has_m2m_key = bool(
        request.headers.get("X-Management-API-Key")
        or request.META.get("HTTP_X_MANAGEMENT_API_KEY")
    )
    clean_path = request.path.rstrip("/")
    return has_m2m_key and (
        clean_path in ("/api/v1/directory/accounts", "/api/directory/accounts")
        or clean_path.startswith(("/api/v1/directory/accounts/", "/api/directory/accounts/"))
    )


def _is_api_request(request) -> bool:
    if request.path.startswith("/api/"):
        return True
    api_named_paths = {
        reverse("notification_feed"),
        reverse("system_web_health"),
        reverse("theme_preference"),
        reverse("telegram_test_message"),
    }
    if request.path in api_named_paths:
        return True
    accept = request.headers.get("Accept", "").lower()
    if "application/json" in accept:
        return True
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return True
    return False


class IdleTimeoutMiddleware:
    """
    Enterprise ISO 27001 Dual-Timer Session Governance (Section 14 / v2.14.0-v2.15.0):
    - Hard Limit: ciam_session_ttl_minutes (default 480 mins)
    - Sliding Inactivity Limit: ciam_idle_timeout_minutes (default 30 mins)
    Background polling endpoints (notification_feed, system_web_health, telegram_check_connection)
    are checked for expiration but NEVER reset last_activity_at.
    """
    EXEMPT_PREFIXES = (
        "/static/",
        "/media/",
        "/login/",
        "/logout/",
        "/auth/",
        "/api/auth/sso/",
        "/api/v1/auth/login-challenge",
        "/api/v1/directory/",
        "/api/directory/",
        "/telegram/webhook/",
        "/line/webhook/",
    )

    def __init__(self, get_response):
        self.get_response = get_response

    def _is_exempt(self, request) -> bool:
        if _is_m2m_directory_request(request):
            return True
        return request.path.startswith(self.EXEMPT_PREFIXES)

    def _is_background_poll(self, path: str) -> bool:
        return path in {
            reverse("notification_feed"),
            reverse("system_web_health"),
            reverse("telegram_check_connection"),
        }

    def __call__(self, request):
        user = request.user
        if not user.is_authenticated or self._is_exempt(request):
            return self.get_response(request)

        try:
            config = get_system_settings()
            idle_minutes = max(5, int(getattr(config, "ciam_idle_timeout_minutes", 30) or 30))
            ttl_minutes = max(15, int(getattr(config, "ciam_session_ttl_minutes", 480) or 480))
        except Exception:
            idle_minutes = 30
            ttl_minutes = 480

        now = int(time.time())
        session_started_at = request.session.get("session_started_at")
        last_activity_at = request.session.get("last_activity_at")

        if session_started_at is None:
            session_started_at = now
            request.session["session_started_at"] = now
        if last_activity_at is None:
            last_activity_at = now
            request.session["last_activity_at"] = now

        idle_exceeded = (now - int(last_activity_at)) > (idle_minutes * 60)
        ttl_exceeded = (now - int(session_started_at)) > (ttl_minutes * 60)

        if idle_exceeded or ttl_exceeded:
            reason = "idle_timeout" if idle_exceeded else "session_ttl"
            username = user.username
            target = safe_target(request, request.get_full_path())
            is_sso_session = request.session.get("auth_provider") == "ciam_sso"
            auth_logout(request)
            request.session[SSO_FORCE_REAUTH_SESSION_KEY] = "idle_timeout"

            msg = (
                f"ระบบตัดเซสชันและออกจากระบบอัตโนมัติเนื่องจากไม่มีการใช้งานเกิน {idle_minutes} นาที (Idle Timeout)"
                if idle_exceeded
                else f"ระบบตัดเซสชันและออกจากระบบอัตโนมัติเนื่องจากครบอายุเซสชันสูงสุด {ttl_minutes} นาที"
            )
            record_transaction_log(
                category="ciam_sso",
                action="session_idle_timeout",
                status="info",
                message=msg,
                details={
                    "idle_minutes": idle_minutes,
                    "ttl_minutes": ttl_minutes,
                    "reason": reason,
                    "user": username,
                },
                triggered_by="system:idle_timeout",
                request=request,
            )

            logout_redirect_url = build_ciam_idle_logout_url(
                request,
                next_path=target,
                is_sso_session=is_sso_session,
                config=config,
            )

            if _is_api_request(request):
                response = JsonResponse(
                    {
                        "ok": False,
                        "status": "error",
                        "code": "SESSION_EXPIRED",
                        "reason": reason,
                        "logout_redirect_url": logout_redirect_url,
                        "detail": (
                            f"เซสชันหมดอายุเนื่องจากไม่มีการใช้งานเกิน {idle_minutes} นาที กรุณาเข้าสู่ระบบใหม่"
                            if idle_exceeded
                            else "เซสชันหมดอายุตามกำหนดเวลาสูงสุด กรุณาเข้าสู่ระบบใหม่"
                        ),
                    },
                    status=401,
                )
                response["X-Session-Expired"] = reason
                response["Cache-Control"] = "no-store"
                return response

            return redirect(logout_redirect_url)

        if not self._is_background_poll(request.path):
            request.session["last_activity_at"] = now

        return self.get_response(request)


class PasswordRotationMiddleware:
    """
    Enterprise ISO 27001 90-Day Forced Password Rotation Policy (Section 13).
    Enforced strictly for local accounts only (non-AD).
    Blocks access to web views and session-authenticated APIs when password has
    expired (>= 90 days), has no recorded password_changed_at, or must_change_password is true.
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = request.user
        if user.is_authenticated and getattr(user, "is_local_account", False):
            is_expired, _ = user.check_password_expired()
            if is_expired:
                allowed_paths = {
                    reverse("forced_password_change"),
                    reverse("logout"),
                    reverse("telegram_webhook"),
                    reverse("line_webhook"),
                }
                if (
                    request.path not in allowed_paths
                    and not request.path.startswith(("/static/", "/media/"))
                    and not _is_m2m_directory_request(request)
                ):
                    if _is_api_request(request):
                        reason = (
                            "must_change_password"
                            if user.must_change_password
                            else ("password_changed_at_missing" if user.password_changed_at is None else "password_expired")
                        )
                        response = JsonResponse(
                            {
                                "ok": False,
                                "status": "error",
                                "code": "PASSWORD_CHANGE_REQUIRED",
                                "error_code": "PASSWORD_CHANGE_REQUIRED",
                                "reason": reason,
                                "detail": "รหัสผ่านหมดอายุหรือต้องเปลี่ยนรหัสผ่านก่อนใช้งาน กรุณาเปลี่ยนรหัสผ่านใหม่",
                                "message": "รหัสผ่านหมดอายุหรือต้องเปลี่ยนรหัสผ่านก่อนใช้งาน กรุณาเปลี่ยนรหัสผ่านใหม่",
                                "redirect_url": reverse("forced_password_change"),
                            },
                            status=403,
                        )
                        response["Cache-Control"] = "no-store"
                        return response
                    remember_setup_target(request)
                    return redirect("forced_password_change")

        return self.get_response(request)


class SignatureOnboardingMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = request.user
        allowed_paths = {
            reverse("login"),
            reverse("logout"),
            reverse("signature_setup"),
            reverse("signature_image"),
            reverse("theme_preference"),
            reverse("forced_password_change"),
        }
        if (
            user.is_authenticated
            and not user.has_signature
            and request.path not in allowed_paths
            and not request.path.startswith(("/static/", "/media/", "/api/"))
            and get_system_settings().require_signature_on_first_login
        ):
            remember_setup_target(request)
            return redirect("signature_setup")
        return self.get_response(request)
