import json
import secrets
import time
from urllib.parse import urlencode, urlsplit

from django.conf import settings

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout as auth_logout, update_session_auth_hash
from django.contrib.auth.models import Group
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db import transaction
from django.db.models import Q
from django.db.models.deletion import ProtectedError
from django.http import HttpResponseNotAllowed, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.csrf import csrf_exempt

from .forms import ForcedPasswordChangeForm, ProfileDetailsForm, ProfilePasswordForm, SignatureSetupForm, UserManagementForm
from .models import User
from .return_target import consume_setup_target, consume_sso_target, safe_target
from .password_policy import invalidate_user_sessions
from .roles import AUDITOR, SUPER_ADMIN
from .ad_auth import ADGatewayError, verify_ad_credentials
from .bot_defense import create_login_challenge, extract_client_ip, verify_bot_defense
from .rate_limit import rate_limit
from .ciam_sso import (
    SSO_FORCE_REAUTH_SESSION_KEY,
    build_ciam_idle_logout_url,
    build_ciam_manual_logout_url,
    build_sso_authorize_url,
    exchange_code_and_login,
)
from apps.core.telegram import build_telegram_text, send_telegram_message, telegram_is_configured
from apps.core.audit import log_event, record_transaction_log
from apps.core.ciam_agent import CIAM_FRAMEWORK_VERSION, PROTECTED_ACCOUNTS, fetch_local_accounts, provision_ciam_user
from apps.core.integrations import public_base_url
from apps.core.pagination import paginate
from apps.core.system_settings import get_system_settings


def can_manage_users(user):
    return user.is_superuser or user.has_role(SUPER_ADMIN)


def can_view_audit_and_blueprint(user):
    return can_manage_users(user) or user.has_role(AUDITOR)


manage_users_required = user_passes_test(can_manage_users)


@login_required
def signature_image(request):
    from .signatures import signature_response
    return signature_response(request.user)


def is_last_active_admin(user):
    if not (user.is_superuser or user.has_role(SUPER_ADMIN)):
        return False
    return not User.objects.filter(is_active=True).filter(
        Q(is_superuser=True) | Q(groups__name=SUPER_ADMIN)
    ).exclude(pk=user.pk).exists()


@rate_limit("login_challenge", limit=30, window=60, methods=("GET",))
def login_challenge_view(request):
    """GET /api/v1/auth/login-challenge : Clock-Skew-Proof HMAC Login Challenge (v2.16.0 Section F.4)."""
    if request.method != "GET":
        return HttpResponseNotAllowed(["GET"])
    response = JsonResponse(create_login_challenge())
    response["Cache-Control"] = "no-store"
    return response


def _build_sso_login_href(next_url: str, force_reauth: bool) -> str:
    params = {}
    if next_url:
        params["next"] = next_url
    if force_reauth:
        params["prompt"] = "login"
        params["reason"] = "idle_timeout"
    base = reverse("sso_login_redirect")
    return f"{base}?{urlencode(params)}" if params else base


def _extract_reauth_flags(request, body=None):
    payload = body if isinstance(body, dict) else {}
    raw_prompt = payload.get("prompt") or request.POST.get("prompt") or request.GET.get("prompt") or ""
    raw_reason = (
        payload.get("reason")
        or request.POST.get("reason")
        or request.GET.get("reason")
        or request.session.get(SSO_FORCE_REAUTH_SESSION_KEY)
        or ""
    )
    clean_reason = "idle_timeout" if str(raw_reason).strip() == "idle_timeout" else ""
    force_reauth = (str(raw_prompt).strip() == "login") or (clean_reason == "idle_timeout")
    return force_reauth, clean_reason


def login_view(request):
    error = None
    next_url = safe_target(
        request,
        request.POST.get("next")
        or request.GET.get("next")
        or request.GET.get("redirect_uri")
        or "",
    )
    idle_timeout_notice = request.GET.get("reason") == "idle_timeout"
    config = get_system_settings()

    # If already authenticated, redirect to next_url or dashboard
    if request.user.is_authenticated:
        if next_url and url_has_allowed_host_and_scheme(next_url, {request.get_host()}):
            return redirect(next_url)
        return redirect("dashboard")

    # If incoming request is a callback with SSO code / state, bounce to callback view
    if (request.GET.get("code") or request.POST.get("code")) and (request.GET.get("state") or request.POST.get("state")):
        return sso_callback_view(request)

    if idle_timeout_notice:
        request.session[SSO_FORCE_REAUTH_SESSION_KEY] = "idle_timeout"
    sso_force_reauth = idle_timeout_notice or (request.session.get(SSO_FORCE_REAUTH_SESSION_KEY) == "idle_timeout")
    sso_login_href = _build_sso_login_href(next_url, sso_force_reauth)

    if request.method == "POST":
        # Enterprise Bot Defense (Layer 1, 2, 3 - Section 12 v2.16.0)
        passed, bot_error, status_code = verify_bot_defense(request)
        if not passed:
            meta = getattr(request, "_bot_defense_meta", {}) or {}
            event_code = meta.get("event_code") or "blocked_request"
            record_transaction_log(
                category="bot_defense",
                action=event_code,
                status="warning",
                message=bot_error,
                details={
                    "ip": meta.get("client_ip") or extract_client_ip(request),
                    "status_code": status_code,
                    "reason": meta.get("reason", ""),
                },
                triggered_by="system:bot_defense",
                request=request,
            )
            response = render(
                request,
                "registration/login.html",
                {
                    "login_error": bot_error,
                    "next": next_url,
                    "sso_enabled": config.ciam_sso_enabled,
                    "break_glass_active": config.ciam_break_glass_active,
                    "idle_timeout_notice": idle_timeout_notice,
                    "sso_force_reauth": sso_force_reauth,
                    "sso_login_href": sso_login_href,
                    "login_challenge": create_login_challenge()["challenge_token"],
                },
                status=status_code,
            )
            if status_code == 429 and meta.get("retry_after"):
                response["Retry-After"] = str(meta["retry_after"])
            if meta.get("challenge_expired"):
                response["X-Challenge-Expired"] = "1"
            response["Cache-Control"] = "no-store"
            return response

        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        login_mode = request.POST.get("login_mode", "local")
        user = None

        if login_mode == "ad":
            try:
                candidate = User.objects.get(username__iexact=username, is_active=True, is_ad_auth=True)
                if verify_ad_credentials(candidate.username, password):
                    user = candidate
                else:
                    error = "ชื่อผู้ใช้หรือรหัสผ่าน Active Directory ไม่ถูกต้อง"
            except User.DoesNotExist:
                error = "บัญชีนี้ไม่ได้รับอนุญาตให้ใช้ Active Directory"
            except ADGatewayError as exc:
                error = str(exc)
        else:
            if User.objects.filter(username__iexact=username, is_active=True, is_ad_auth=True).exists():
                error = "บัญชีนี้ถูกกำหนดให้เข้าสู่ระบบด้วย Active Directory เท่านั้น"
            else:
                user = authenticate(request, username=username, password=password)
            if user is None:
                error = error or "ชื่อผู้ใช้หรือรหัสผ่านไม่ถูกต้อง"

        if user is not None:
            login(request, user)
            request.session.pop(SSO_FORCE_REAUTH_SESSION_KEY, None)
            now_ts = int(time.time())
            request.session["session_started_at"] = now_ts
            request.session["last_activity_at"] = now_ts
            request.session["auth_provider"] = "local"
            request.session["sso_launch_origin"] = "direct"
            log_event(user, "LOGIN_AD" if login_mode == "ad" else "LOGIN_LOCAL", user.username)
            if login_mode == "ad" and config.ciam_break_glass_active:
                gateway_url = config.ad_gateway_url or ""
                record_transaction_log(
                    category="security_break_glass",
                    action="fallback_ad_login",
                    status="success",
                    message=f"เข้าสู่ระบบผ่าน AD Gateway สำรองในช่วง Break-Glass: '{user.username}'",
                    details={"username": user.username, "gateway": gateway_url, "mode": "ad"},
                    triggered_by=f"user:{user.username}",
                    request=request,
                )
            else:
                record_transaction_log(
                    category="authentication",
                    action="login_success",
                    status="success",
                    message=f"เข้าสู่ระบบสำเร็จ ({login_mode.upper()}): {user.username}",
                    details={"username": user.username, "mode": login_mode},
                    triggered_by=f"user:{user.username}",
                    request=request,
                )
            if next_url and url_has_allowed_host_and_scheme(next_url, {request.get_host()}):
                return redirect(next_url)
            return redirect("dashboard")
        else:
            record_transaction_log(
                category="authentication",
                action="login_failed",
                status="failed",
                message=f"เข้าสู่ระบบไม่สำเร็จ ({login_mode.upper()}): {username or '(empty)'}",
                details={"username": username, "mode": login_mode, "error": error or ""},
                triggered_by=f"user:{username or 'anonymous'}",
                request=request,
                actor_username=username or "anonymous",
                target_username=username,
            )

    response = render(
        request,
        "registration/login.html",
        {
            "login_error": error,
            "next": next_url,
            "sso_enabled": config.ciam_sso_enabled,
            "break_glass_active": config.ciam_break_glass_active,
            "idle_timeout_notice": idle_timeout_notice,
            "sso_force_reauth": sso_force_reauth,
            "sso_login_href": sso_login_href,
            "login_challenge": create_login_challenge()["challenge_token"],
        },
    )
    response["Cache-Control"] = "no-store"
    return response


@login_required
def forced_password_change(request):
    """
    Forced 90-Day Password Rotation & Complexity Interception (Section 13).
    Restricted strictly to local accounts.
    """
    if not request.user.is_local_account:
        return redirect(consume_setup_target(request) or 'dashboard')

    form = ForcedPasswordChangeForm(request.user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        update_session_auth_hash(request, user)
        invalidate_user_sessions(user, exclude_session_key=request.session.session_key)
        record_transaction_log(
            category="password_policy",
            action="change_password",
            status="success",
            message=f"ผู้ใช้ '{user.username}' เปลี่ยนรหัสผ่านใหม่เรียบร้อยแล้ว (มีอายุการใช้งาน 90 วัน)",
            details={"username": user.username, "policy": "90_day_rotation"},
            triggered_by=f"user:{user.username}",
            request=request,
        )
        log_event(user, "CHANGE_PASSWORD_ROTATION", user.username)
        messages.success(request, "เปลี่ยนรหัสผ่านเรียบร้อยแล้ว (มีอายุการใช้งาน 90 วัน)")
        if not user.has_signature and get_system_settings().require_signature_on_first_login:
            return redirect("signature_setup")
        return redirect(consume_setup_target(request) or 'dashboard')

    is_expired, days_left = request.user.check_password_expired()
    return render(
        request,
        "registration/forced_password_change.html",
        {
            "form": form,
            "is_expired": is_expired,
            "must_change": request.user.must_change_password,
            "days_left": days_left,
        },
    )


def sso_config_view(request):
    """GET /api/auth/sso/config (Section B.1)"""
    config = get_system_settings()
    return JsonResponse({
        "sso_enabled": config.ciam_sso_enabled,
        "break_glass_active": config.ciam_break_glass_active,
        "ciam_base_url": config.ciam_base_url,
        "client_id": config.ciam_client_id,
        "framework_version": CIAM_FRAMEWORK_VERSION,
        "login_button_label": "เข้าสู่ระบบด้วย Window Asia SSO ✨",
        "fallback_ad_available": config.ad_enabled,
    })


def _is_allowed_sso_redirect_uri(request, redirect_uri: str) -> bool:
    if not redirect_uri or any(ch in redirect_uri for ch in ("\r", "\n", "\x00")):
        return False
    try:
        parsed = urlsplit(redirect_uri)
    except ValueError:
        return False
    if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password:
        return False
    allowed_hosts = {request.get_host().split(":")[0].lower(), "pettycash.windowasia.com"}
    for host in getattr(settings, "ALLOWED_HOSTS", []):
        if host and host != "*":
            allowed_hosts.add(str(host).split(":")[0].lower())
    pub = public_base_url()
    if pub:
        pub_host = urlsplit(pub).hostname
        if pub_host:
            allowed_hosts.add(pub_host.lower())
    return parsed.hostname.lower() in allowed_hosts


@rate_limit("sso_authorize_url", limit=30, window=60, methods=("POST",))
def sso_authorize_url_view(request):
    """POST /api/auth/sso/authorize-url (Section B.2)"""
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    config = get_system_settings()
    if not config.ciam_sso_enabled or config.ciam_break_glass_active:
        response = JsonResponse(
            {"detail": "Single Sign-On is currently disabled on this application."},
            status=503,
        )
        response["Cache-Control"] = "no-store"
        return response

    redirect_uri = request.POST.get("redirect_uri")
    body = None
    if request.body:
        try:
            parsed = json.loads(request.body)
            if isinstance(parsed, dict):
                body = parsed
                if not redirect_uri:
                    redirect_uri = body.get("redirect_uri")
        except (ValueError, TypeError):
            body = None
    if redirect_uri:
        if not isinstance(redirect_uri, str) or not _is_allowed_sso_redirect_uri(request, redirect_uri.strip()):
            response = JsonResponse({"detail": "Invalid redirect_uri"}, status=400)
            response["Cache-Control"] = "no-store"
            return response
        redirect_uri = redirect_uri.strip()
    else:
        redirect_uri = request.build_absolute_uri(reverse("sso_callback"))
    force_reauth, clean_reason = _extract_reauth_flags(request, body=body)
    auth_url, verifier, state = build_sso_authorize_url(
        request,
        redirect_uri,
        force_reauth=force_reauth,
        reason=clean_reason,
    )
    response = JsonResponse({
        "authorize_url": auth_url,
        "code_verifier": verifier,
        "state": state,
    })
    response["Cache-Control"] = "no-store"
    return response


@rate_limit("sso_login", limit=30, window=60, methods=("GET", "POST"))
def sso_login_redirect(request):
    """Browser initiation for SSO login."""
    redirect_uri = request.build_absolute_uri(reverse("sso_callback"))
    force_reauth, clean_reason = _extract_reauth_flags(request)
    auth_url, _, _ = build_sso_authorize_url(
        request,
        redirect_uri,
        force_reauth=force_reauth,
        reason=clean_reason,
        launch_origin="direct",
    )
    return redirect(auth_url)


@rate_limit("sso_start", limit=30, window=60, methods=("GET", "POST"))
def sso_start_view(request):
    """RFC 9700 Seamless SSO Initiation Bounce Endpoint (Section B.3)."""
    redirect_uri = request.build_absolute_uri(reverse("sso_callback"))
    force_reauth, clean_reason = _extract_reauth_flags(request)
    launch_origin = "portal" if request.GET.get("launch") == "portal" else "direct"
    auth_url, _, _ = build_sso_authorize_url(
        request,
        redirect_uri,
        force_reauth=force_reauth,
        reason=clean_reason,
        launch_origin=launch_origin,
    )
    return redirect(auth_url)


@rate_limit("sso_callback", limit=30, window=60, methods=("GET", "POST"))
def sso_callback_view(request):
    """GET/POST /auth/sso/callback (Section B.3)"""
    code = request.GET.get("code") or request.POST.get("code")
    state = request.GET.get("state") or request.POST.get("state")
    redirect_uri = request.build_absolute_uri(reverse("sso_callback"))

    if not code:
        messages.error(request, "ไม่พบ Authorization Code จาก Central IAM")
        return redirect("login")

    target = consume_sso_target(request, state)
    user, error = exchange_code_and_login(request, code, None, redirect_uri, state)
    if error:
        messages.error(request, error)
        if target:
            return redirect(reverse('login') + '?' + urlencode({'next': target}))
        return redirect("login")

    return redirect(target or 'dashboard')


def sso_break_glass_toggle(request):
    """POST /api/auth/sso/break-glass-toggle (Section B.4)"""
    if not request.user.is_authenticated:
        res = JsonResponse({"status": "error", "detail": "Authentication required"}, status=401)
        res["Cache-Control"] = "no-store"
        return res
    if not can_manage_users(request.user):
        res = JsonResponse({"status": "error", "detail": "Admin only"}, status=403)
        res["Cache-Control"] = "no-store"
        return res
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])

    body = {}
    if request.body and "application/json" in (request.content_type or "").lower():
        try:
            parsed = json.loads(request.body)
            if isinstance(parsed, dict):
                body = parsed
        except (ValueError, TypeError):
            body = {}

    config = get_system_settings()
    prev_state = config.ciam_break_glass_active
    if "break_glass_active" in body:
        new_state = bool(body["break_glass_active"])
    elif "break_glass_active" in request.POST:
        new_state = request.POST.get("break_glass_active", "").strip().lower() in ("1", "true", "yes", "on")
    else:
        new_state = not prev_state

    reason = str(body.get("reason") or request.POST.get("reason") or "Emergency Break-Glass Toggle").strip()
    config.ciam_break_glass_active = new_state
    config.save(update_fields=["ciam_break_glass_active"])

    status_str = "ENABLED" if new_state else "DISABLED"
    record_transaction_log(
        category="security_break_glass",
        action="toggle_break_glass",
        status="warning" if new_state else "success",
        message=f"สลับสถานะระบบ Break-Glass: {status_str}",
        details={
            "break_glass_active": new_state,
            "prev_state": prev_state,
            "reason": reason,
            "ip": extract_client_ip(request),
            "admin": request.user.username,
        },
        triggered_by=f"user:{request.user.username}",
        request=request,
    )
    if config.telegram_enabled and config.telegram_group_chat_id and telegram_is_configured():
        send_telegram_message(
            config.telegram_group_chat_id,
            build_telegram_text(
                f"Break-Glass Mode {status_str}",
                f"ผู้ดำเนินการ: {request.user.username}\nเหตุผล: {reason}",
                icon="🚨",
            ),
        )

    accept = (request.headers.get("Accept") or "").lower()
    if "application/json" in accept or "application/json" in (request.content_type or "").lower():
        return JsonResponse({
            "status": "success",
            "break_glass_active": new_state,
            "reason": reason,
        })

    messages.warning(request, f"ระบบ Break-Glass ถูก {'เปิดใช้งาน' if new_state else 'ปิดใช้งาน'}")
    return redirect("system_settings")


def session_keepalive_view(request):
    """POST /api/auth/session/keepalive/ : Reset sliding idle timeout window (Section 14.3)."""
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    if not request.user.is_authenticated:
        response = JsonResponse(
            {"ok": False, "code": "SESSION_EXPIRED", "detail": "เซสชันหมดอายุ กรุณาเข้าสู่ระบบใหม่"},
            status=401,
        )
        response["X-Session-Expired"] = "idle_timeout"
        response["Cache-Control"] = "no-store"
        return response

    request.session["last_activity_at"] = int(time.time())
    config = get_system_settings()
    response = JsonResponse({
        "ok": True,
        "idle_timeout_minutes": config.ciam_idle_timeout_minutes,
        "warning_seconds": config.ciam_idle_warning_seconds,
        "session_ttl_minutes": config.ciam_session_ttl_minutes,
    })
    response["Cache-Control"] = "no-store"
    return response


def logout_view(request):
    """
    Entry-Origin-Aware & Coordinated Logout (Section 5.3, v2.17.0 & v2.19.0):
    - Idle timeout logout: revokes Spoke session, sets re-auth flag, logs TO-01 if needed,
      and routes SSO users through CIAM Coordinated Logout (or returns JSON logout_redirect_url);
      local users return directly to /login/?reason=idle_timeout.
    - Manual logout:
      * Local -> /login/
      * Direct SSO -> CIAM /api/v1/oauth/logout?full_logout=1&post_logout_redirect_uri=<spoke_/login/>
      * Portal SSO (?launch=portal) -> CIAM /api/v1/oauth/logout?return_to_portal=1&post_logout_redirect_uri=<spoke_/login/>
    """
    is_sso = request.session.get("auth_provider") == "ciam_sso"
    launch_origin = request.session.get("sso_launch_origin") or "direct"
    was_authenticated = request.user.is_authenticated
    username = request.user.username if was_authenticated else ""
    reason = (request.POST.get("reason") or request.GET.get("reason") or "").strip()
    next_raw = request.POST.get("next") or request.GET.get("next") or ""

    if was_authenticated and reason != "idle_timeout":
        record_transaction_log(
            category="ciam_sso" if is_sso else "authentication",
            action="logout",
            status="info",
            message=f"ออกจากระบบ: {username}",
            details={
                "username": username,
                "auth_provider": "sso" if is_sso else "local",
                "launch_origin": launch_origin,
            },
            triggered_by=f"user:{username}",
            request=request,
            actor_username=username,
            target_username=username,
        )

    auth_logout(request)

    if reason == "idle_timeout":
        request.session[SSO_FORCE_REAUTH_SESSION_KEY] = "idle_timeout"
        config = get_system_settings()
        if was_authenticated:
            idle_minutes = max(5, int(getattr(config, "ciam_idle_timeout_minutes", 30) or 30))
            record_transaction_log(
                category="ciam_sso",
                action="session_idle_timeout",
                status="info",
                message=f"ระบบตัดเซสชันและออกจากระบบอัตโนมัติเนื่องจากไม่มีการใช้งานเกิน {idle_minutes} นาที (Idle Timeout)",
                details={
                    "idle_minutes": idle_minutes,
                    "reason": "idle_timeout",
                    "source": "client_countdown",
                    "user": username,
                },
                triggered_by="system:idle_timeout",
                request=request,
            )
        next_path = safe_target(request, next_raw)
        logout_redirect_url = build_ciam_idle_logout_url(
            request,
            next_path=next_path,
            is_sso_session=is_sso,
            config=config,
        )
        accept = (request.headers.get("Accept") or "").lower()
        if "application/json" in accept or request.headers.get("X-Requested-With") == "XMLHttpRequest":
            response = JsonResponse({
                "ok": True,
                "reason": "idle_timeout",
                "logout_redirect_url": logout_redirect_url,
            })
            response["Cache-Control"] = "no-store"
            return response
        return redirect(logout_redirect_url)

    if is_sso:
        manual_url = build_ciam_manual_logout_url(
            request,
            launch_origin=launch_origin,
            is_sso_session=True,
            config=get_system_settings(),
        )
        return redirect(manual_url)
    return redirect("login")


@login_required
def theme_preference(request):
    """Persist the display mode on the signed-in user, across browsers."""
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    mode = request.POST.get("mode", "")
    valid_modes = {User.ThemePreference.LIGHT, User.ThemePreference.DARK}
    if mode not in valid_modes:
        return JsonResponse({"ok": False, "message": "รูปแบบหน้าจอไม่ถูกต้อง"}, status=400)
    if request.user.theme_preference != mode:
        request.user.theme_preference = mode
        request.user.save(update_fields=["theme_preference"])
    return JsonResponse({"ok": True, "mode": mode})


@login_required
def signature_setup(request):
    is_update = request.user.has_signature
    action = request.POST.get("action")
    profile_form = ProfileDetailsForm(request.POST if action == "profile" else None, instance=request.user)
    password_form = ProfilePasswordForm(request.user, request.POST if action == "password" else None) if request.user.is_local_account else None
    signature_form = SignatureSetupForm(
        request.POST if action == "signature" else None,
        request.FILES if action == "signature" else None,
        instance=request.user,
    )
    if action == "profile" and profile_form.is_valid():
        profile_form.save()
        messages.success(request, "บันทึกข้อมูลโปรไฟล์เรียบร้อยแล้ว")
        return redirect("signature_setup")
    if action == "password":
        if not request.user.is_local_account:
            messages.error(request, "บัญชี Active Directory ไม่สามารถเปลี่ยนรหัสผ่านจากระบบนี้ได้")
            return redirect("signature_setup")
        if password_form.is_valid():
            user = password_form.save()
            update_session_auth_hash(request, user)
            invalidate_user_sessions(user, exclude_session_key=request.session.session_key)
            log_event(user, "CHANGE_PASSWORD", user.username)
            record_transaction_log(
                category="password_policy",
                action="change_password",
                status="success",
                message=f"ผู้ใช้ '{user.username}' เปลี่ยนรหัสผ่านจากหน้าโปรไฟล์เรียบร้อยแล้ว",
                details={"username": user.username, "source": "profile"},
                triggered_by=f"user:{user.username}",
                request=request,
            )
            messages.success(request, "เปลี่ยนรหัสผ่านเรียบร้อยแล้ว")
            return redirect("signature_setup")
    if action == "signature" and signature_form.is_valid():
        signature_form.save()
        messages.success(request, "บันทึกลายเซ็นเรียบร้อยแล้ว")
        return redirect(consume_setup_target(request) or 'dashboard')
    return render(request, "accounts/signature_setup.html", {
        "form": signature_form,
        "profile_form": profile_form,
        "password_form": password_form,
        "is_update": is_update,
    })


@manage_users_required
def user_list(request):
    users = User.objects.prefetch_related("groups").order_by("username")
    search_query = request.GET.get("q", "").strip()
    role = request.GET.get("role", "")
    active = request.GET.get("active", "")
    if search_query:
        users = users.filter(
            Q(username__icontains=search_query)
            | Q(first_name__icontains=search_query)
            | Q(last_name__icontains=search_query)
            | Q(email__icontains=search_query)
            | Q(department__icontains=search_query)
        )
    role_names = set(Group.objects.values_list("name", flat=True))
    if role in role_names:
        users = users.filter(groups__name=role)
    else:
        role = ""
    if active == "active":
        users = users.filter(is_active=True)
    elif active == "inactive":
        users = users.filter(is_active=False)
    else:
        active = ""
    users, page_obj, page_size, query_params = paginate(request, users.distinct())
    return render(request, "accounts/user_list.html", {
        "users": users,
        "page_obj": page_obj, "page_size": page_size, "query_params": query_params,
        "claims": [], "audit_logs": [],
        "search_query": search_query,
        "selected_role": role,
        "selected_active": active,
        "roles": Group.objects.order_by("name"),
    })


@manage_users_required
def user_create(request):
    form = UserManagementForm(request.POST or None, creating=True)
    if request.method == "POST" and form.is_valid():
        managed_user = form.save()
        log_event(request.user, "CREATE_USER", managed_user.username)
        record_transaction_log(
            category="identity",
            action="create_user",
            status="info",
            message=f"สร้างบัญชีผู้ใช้ '{managed_user.username}'",
            details={
                "username": managed_user.username,
                "roles": managed_user.role_names,
                "is_ad_auth": managed_user.is_ad_auth,
            },
            triggered_by=f"user:{request.user.username}",
            request=request,
            actor_username=request.user.username,
            target_username=managed_user.username,
        )
        if managed_user.notification_channel == 'LINE' and managed_user.line_user_id:
            log_event(request.user, 'LINK_LINE_ACCOUNT', managed_user.username, 'ผู้ดูแลเลือกผูกบัญชี LINE')
        messages.success(request, "สร้างผู้ใช้เรียบร้อยแล้ว")
        return redirect("user_list")
    return render(request, "accounts/user_form.html", {"form": form, "page_title": "เพิ่มผู้ใช้", "executive_approval_threshold": get_system_settings().executive_approval_threshold})


@manage_users_required
def user_edit(request, user_id):
    managed_user = get_object_or_404(User, pk=user_id)
    previous_line = (managed_user.notification_channel, managed_user.line_user_id)
    previous_roles = sorted(managed_user.groups.values_list("name", flat=True))
    form = UserManagementForm(request.POST or None, instance=managed_user)
    if request.method == "POST" and form.is_valid():
        managed_user = form.save()
        new_roles = sorted(managed_user.groups.values_list("name", flat=True))
        if getattr(form, "password_was_reset", False):
            exclude_key = None
            if managed_user.pk == request.user.pk:
                update_session_auth_hash(request, managed_user)
                exclude_key = request.session.session_key
            invalidate_user_sessions(managed_user, exclude_session_key=exclude_key)
            log_event(
                request.user,
                "RESET_USER_PASSWORD",
                managed_user.username,
                "ตั้งรหัสผ่านชั่วคราวและบังคับเปลี่ยนเมื่อเข้าใช้",
            )
            record_transaction_log(
                category="password_policy",
                action="admin_reset_password",
                status="success",
                message=f"ผู้ดูแล '{request.user.username}' รีเซ็ตรหัสผ่านชั่วคราวให้ '{managed_user.username}'",
                details={
                    "username": managed_user.username,
                    "admin": request.user.username,
                    "must_change_password": managed_user.must_change_password,
                    "source": "user_management",
                },
                triggered_by=f"user:{request.user.username}",
                request=request,
            )
        log_event(request.user, "UPDATE_USER", managed_user.username)
        if new_roles != previous_roles:
            record_transaction_log(
                category="identity",
                action="update_user_roles",
                status="warning",
                message=f"เปลี่ยนแปลงบทบาทผู้ใช้ '{managed_user.username}'",
                details={
                    "username": managed_user.username,
                    "previous_roles": previous_roles,
                    "new_roles": new_roles,
                },
                triggered_by=f"user:{request.user.username}",
                request=request,
                actor_username=request.user.username,
                target_username=managed_user.username,
            )
        else:
            record_transaction_log(
                category="identity",
                action="update_user",
                status="info",
                message=f"แก้ไขข้อมูลบัญชีผู้ใช้ '{managed_user.username}'",
                details={"username": managed_user.username, "roles": new_roles},
                triggered_by=f"user:{request.user.username}",
                request=request,
                actor_username=request.user.username,
                target_username=managed_user.username,
            )
        if managed_user.notification_channel == 'LINE' and managed_user.line_user_id and previous_line != (managed_user.notification_channel, managed_user.line_user_id):
            log_event(request.user, 'LINK_LINE_ACCOUNT', managed_user.username, 'ผู้ดูแลเลือกผูกบัญชี LINE')
        messages.success(request, "บันทึกข้อมูลผู้ใช้เรียบร้อยแล้ว")
        return redirect("user_list")
    return render(request, "accounts/user_form.html", {"form": form, "page_title": "แก้ไขผู้ใช้", "managed_user": managed_user, "executive_approval_threshold": get_system_settings().executive_approval_threshold})


@manage_users_required
def user_toggle_active(request, user_id):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    managed_user = get_object_or_404(User, pk=user_id)
    if managed_user.pk == request.user.pk:
        messages.error(request, "ไม่สามารถปิดหรือเปิดใช้งานบัญชีของตัวเองจากหน้านี้ได้")
    elif managed_user.is_active and is_last_active_admin(managed_user):
        messages.error(request, "ไม่สามารถปิดใช้งานผู้ดูแลระบบคนสุดท้ายได้")
    else:
        managed_user.is_active = not managed_user.is_active
        managed_user.save(update_fields=["is_active"])
        log_event(request.user, "ENABLE_USER" if managed_user.is_active else "DISABLE_USER", managed_user.username)
        record_transaction_log(
            category="identity",
            action="enable_user" if managed_user.is_active else "disable_user",
            status="info" if managed_user.is_active else "warning",
            message=f"{'เปิด' if managed_user.is_active else 'ปิด'}ใช้งานบัญชีผู้ใช้ '{managed_user.username}'",
            details={"username": managed_user.username, "is_active": managed_user.is_active},
            triggered_by=f"user:{request.user.username}",
            request=request,
            actor_username=request.user.username,
            target_username=managed_user.username,
        )
        messages.success(request, f"{'เปิด' if managed_user.is_active else 'ปิด'}ใช้งานผู้ใช้ {managed_user.username} เรียบร้อยแล้ว")
    return redirect("user_list")


@manage_users_required
def user_delete(request, user_id):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    managed_user = get_object_or_404(User, pk=user_id)
    if managed_user.pk == request.user.pk:
        messages.error(request, "ไม่สามารถลบบัญชีของตัวเองได้")
        return redirect("user_list")
    if is_last_active_admin(managed_user):
        messages.error(request, "ไม่สามารถลบผู้ดูแลระบบคนสุดท้ายได้")
        return redirect("user_list")
    try:
        target = managed_user.username
        managed_user.signature.delete(save=False)
        managed_user.delete()
    except ProtectedError:
        messages.error(request, "ลบผู้ใช้นี้ไม่ได้ เพราะมีคำขอหรือประวัติการดำเนินการอยู่แล้ว กรุณาปิดใช้งานแทน")
    else:
        log_event(request.user, "DELETE_USER", target)
        record_transaction_log(
            category="identity",
            action="delete_user",
            status="warning",
            message=f"ลบบัญชีผู้ใช้ '{target}'",
            details={"username": target},
            triggered_by=f"user:{request.user.username}",
            request=request,
            actor_username=request.user.username,
            target_username=target,
        )
        messages.success(request, f"ลบผู้ใช้ {managed_user.username} เรียบร้อยแล้ว")
    if request.headers.get("X-History-Replace") == "1":
        return JsonResponse({"redirect": reverse("user_list")})
    return redirect("user_list")


@manage_users_required
@rate_limit("telegram_test", limit=10, window=60, methods=("POST",), per_user=True)
def telegram_test_message(request):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    chat_id = request.POST.get("telegram_user_id", "").strip()
    if not chat_id:
        return JsonResponse({"ok": False, "message": "กรุณาระบุ Telegram User ID ก่อนทดสอบ"}, status=400)
    if not telegram_is_configured():
        return JsonResponse({"ok": False, "message": "ยังไม่ได้ตั้งค่า TELEGRAM_BOT_TOKEN ใน .env"}, status=503)
    text = "✅ ทดสอบการแจ้งเตือนจาก Petty Cash\nหากเห็นข้อความนี้ แปลว่าการผูก Telegram ใช้งานได้แล้ว"
    if not send_telegram_message(chat_id, text):
        return JsonResponse({"ok": False, "message": "ส่งไม่สำเร็จ: กรุณาตรวจการเชื่อมต่อ Telegram User ID และให้ผู้ใช้กด Start หรือปลดบล็อก Bot"}, status=502)
    from apps.core.telegram_connection import mark_delivery
    mark_delivery(chat_id, True)
    return JsonResponse({"ok": True, "message": "ส่งข้อความทดสอบแล้ว กรุณาตรวจสอบ Telegram ของผู้ใช้นี้"})


CIAM_ALLOWED_MANAGEMENT_IPS = {
    "157.173.219.153",
    "127.0.0.1",
    "localhost",
    "::1",
    "172.18.0.1",
    "49.231.185.245",
    "58.8.190.63",
}


def _extract_ciam_origin_ip(request) -> str:
    raw_ip = (
        request.headers.get("X-CIAM-Origin-IP")
        or request.META.get("HTTP_X_CIAM_ORIGIN_IP")
        or request.headers.get("X-Origin-IP")
        or request.META.get("HTTP_X_ORIGIN_IP")
        or request.headers.get("X-Forwarded-For")
        or request.META.get("HTTP_X_FORWARDED_FOR")
        or request.META.get("REMOTE_ADDR")
        or "127.0.0.1"
    )
    first_ip = str(raw_ip).split(",")[0].strip()
    return first_ip.removeprefix("::ffff:") or "127.0.0.1"


def _verify_ciam_management_access(request):
    config = get_system_settings()
    expected_key = config.ciam_m2m_key or config.ciam_client_secret or ""
    provided_key = request.headers.get("X-Management-API-Key") or request.META.get("HTTP_X_MANAGEMENT_API_KEY", "")
    if not expected_key or not secrets.compare_digest(provided_key, expected_key):
        res = JsonResponse(
            {"status": "FAILED", "error": "Unauthorized: Invalid or missing X-Management-API-Key"},
            status=401,
        )
        res["Cache-Control"] = "no-store"
        return res

    raw_ts = (
        request.headers.get("X-Request-Timestamp")
        or request.META.get("HTTP_X_REQUEST_TIMESTAMP")
        or ""
    ).strip()
    if raw_ts:
        try:
            req_ts = float(raw_ts)
        except ValueError:
            req_ts = None
        if req_ts is None or abs(time.time() - req_ts) > 300:
            res = JsonResponse(
                {"status": "FAILED", "error": "invalid_or_expired_timestamp"},
                status=401,
            )
            res["Cache-Control"] = "no-store"
            return res

    client_ip = _extract_ciam_origin_ip(request)
    whitelist = set(CIAM_ALLOWED_MANAGEMENT_IPS)
    if config.ad_origin_ip:
        whitelist.add(str(config.ad_origin_ip).strip())
    if client_ip not in whitelist:
        res = JsonResponse(
            {"status": "FAILED", "detail": f"IP {client_ip} not allowed"},
            status=403,
        )
        res["Cache-Control"] = "no-store"
        return res
    return None


def _parse_json_object(request):
    try:
        payload = json.loads(request.body) if request.body else {}
    except (ValueError, TypeError):
        return None
    return payload if isinstance(payload, dict) else None


@csrf_exempt
def ciam_directory_accounts_api(request):
    """
    Central IAM Spoke M2M REST API (v2.13.0 Section C.1 & C.2):
    - GET  /api/v1/directory/accounts/ : Directory Inventory & Framework Handshake
    - POST /api/v1/directory/accounts/ : Remote User Provisioning (AD & Local)
    Secured by X-Management-API-Key and Origin IP Whitelist.
    """
    auth_error = _verify_ciam_management_access(request)
    if auth_error is not None:
        return auth_error

    if request.method == "GET":
        accounts = fetch_local_accounts()
        status_filter = (request.GET.get("status") or "all").strip().lower()
        department_filter = (request.GET.get("department") or "").strip().lower()
        search_filter = (request.GET.get("search") or "").strip().lower()

        if status_filter == "active":
            accounts = [a for a in accounts if a.get("is_active")]
        elif status_filter == "inactive":
            accounts = [a for a in accounts if not a.get("is_active")]

        if department_filter:
            accounts = [
                a for a in accounts
                if (a.get("department") or "").strip().lower() == department_filter
            ]

        if search_filter:
            accounts = [
                a for a in accounts
                if search_filter in (a.get("username") or "").lower()
                or search_filter in (a.get("full_name") or "").lower()
                or search_filter in (a.get("email") or "").lower()
            ]

        total_accounts = len(accounts)
        active_accounts = sum(1 for a in accounts if a.get("is_active"))
        inactive_accounts = total_accounts - active_accounts
        payload_data = {
            "status": "success",
            "application_name": "Petty Cash",
            "framework_version": CIAM_FRAMEWORK_VERSION,
            "count": total_accounts,
            "total_accounts": total_accounts,
            "active_accounts": active_accounts,
            "inactive_accounts": inactive_accounts,
        }
        raw_limit = (request.GET.get("limit") or "").strip()
        raw_offset = (request.GET.get("offset") or "").strip()
        if raw_limit or raw_offset:
            try:
                offset = max(0, int(raw_offset)) if raw_offset else 0
                limit = max(1, min(500, int(raw_limit))) if raw_limit else 500
            except ValueError:
                err_res = JsonResponse({"status": "FAILED", "error": "invalid_pagination", "detail": "limit and offset must be integers"}, status=400)
                err_res["Cache-Control"] = "no-store"
                return err_res
            accounts = accounts[offset:offset + limit]
            payload_data["limit"] = limit
            payload_data["offset"] = offset
            payload_data["count"] = len(accounts)
        payload_data["accounts"] = accounts
        response = JsonResponse(payload_data)
        response["X-CIAM-Framework-Version"] = CIAM_FRAMEWORK_VERSION
        response["Cache-Control"] = "no-store"
        return response

    if request.method == "POST":
        payload = _parse_json_object(request)
        if payload is None:
            return JsonResponse({"status": "FAILED", "error": "invalid_json", "detail": "Invalid JSON payload"}, status=400)

        username = str(payload.get("username") or "").strip()
        if not username:
            return JsonResponse({"status": "FAILED", "error": "username_required", "detail": "username is required"}, status=400)

        existing = User.objects.filter(username__iexact=username).first()
        if existing:
            return JsonResponse(
                {
                    "status": "FAILED",
                    "error": "account_exists",
                    "detail": f"User '{username}' already exists",
                    "username": existing.username,
                },
                status=409,
            )

        use_ad_auth = bool(payload.get("use_ad_auth", True))
        meta = {
            "full_name": str(payload.get("full_name") or username).strip(),
            "email": str(payload.get("email") or "").strip(),
            "department": str(payload.get("department") or "").strip(),
            "group_name": str(payload.get("group_name") or payload.get("role") or "").strip(),
            "use_ad_auth": use_ad_auth,
            "password": payload.get("password"),
            "must_change_password": bool(payload.get("must_change_password", True)) if not use_ad_auth else False,
        }
        created_by = str(payload.get("created_by") or "Central-IAM-Service").strip()
        new_user, grp = provision_ciam_user(
            username,
            account_meta=meta,
            reason=f"Remote provisioning by {created_by}",
            triggered_by="system:ciam",
            ip_address=_extract_ciam_origin_ip(request),
        )

        response = JsonResponse(
            {
                "success": True,
                "id": new_user.pk,
                "username": new_user.username,
                "message": f"Account '{new_user.username}' created successfully.",
                "group_name": grp.name if grp else "Standard User",
                "use_ad_auth": new_user.is_ad_auth,
                "is_active": new_user.is_active,
                "must_change_password": new_user.must_change_password,
                "created_at": new_user.date_joined.isoformat() if new_user.date_joined else timezone.now().isoformat(),
            },
            status=201,
        )
        response["X-CIAM-Framework-Version"] = CIAM_FRAMEWORK_VERSION
        response["Cache-Control"] = "no-store"
        return response

    return HttpResponseNotAllowed(["GET", "POST"])


@csrf_exempt
def ciam_directory_account_status_api(request, username: str):
    """
    Central IAM Spoke M2M REST API (v2.13.0 Section C.3):
    PATCH /api/v1/directory/accounts/<username>/status : 1-Click Offboarding & Reactivate.
    """
    auth_error = _verify_ciam_management_access(request)
    if auth_error is not None:
        return auth_error

    if request.method not in ("PATCH", "POST", "PUT"):
        return HttpResponseNotAllowed(["PATCH", "POST", "PUT"])

    payload = _parse_json_object(request)
    if payload is None or not isinstance(payload.get("is_active"), bool):
        return JsonResponse(
            {"status": "FAILED", "error": "is_active_required", "detail": "Boolean is_active field is required"},
            status=400,
        )

    target_user = User.objects.filter(username__iexact=username.strip()).first()
    if target_user is None:
        return JsonResponse(
            {"status": "FAILED", "error": "not_found", "detail": f"User '{username}' not found"},
            status=404,
        )

    is_active = payload["is_active"]
    reason = str(payload.get("reason") or "Status updated via Central Management API").strip()
    updated_by = str(payload.get("updated_by") or "Central-IAM-Service").strip()

    origin_ip = _extract_ciam_origin_ip(request)
    if not is_active:
        if (
            target_user.username.lower() in PROTECTED_ACCOUNTS
            or target_user.is_superuser
            or is_last_active_admin(target_user)
        ):
            return JsonResponse(
                {
                    "status": "FAILED",
                    "detail": f"Protected account: Cannot disable administrator '{target_user.username}'",
                },
                status=403,
            )

        with transaction.atomic():
            target_user.is_active = False
            target_user.save(update_fields=["is_active"])
            invalidate_user_sessions(target_user)
            record_transaction_log(
                category="ciam_sso",
                action="account_deactivated",
                status="warning",
                message=f"ระงับสิทธิ์บัญชีพนักงาน '{target_user.username}' ผ่าน M2M Directory API: {reason}",
                details={"username": target_user.username, "reason": reason, "updated_by": updated_by},
                triggered_by="system:ciam",
                ip_address=origin_ip,
            )
    else:
        with transaction.atomic():
            target_user.is_active = True
            target_user.save(update_fields=["is_active"])
            record_transaction_log(
                category="ciam_sso",
                action="account_reactivated",
                status="info",
                message=f"คืนสิทธิ์บัญชีพนักงาน '{target_user.username}' ผ่าน M2M Directory API: {reason}",
                details={"username": target_user.username, "reason": reason, "updated_by": updated_by},
                triggered_by="system:ciam",
                ip_address=origin_ip,
            )

    response = JsonResponse({
        "username": target_user.username,
        "is_active": target_user.is_active,
        "message": "Account status updated successfully",
        "updated_at": timezone.now().isoformat(),
    })
    response["X-CIAM-Framework-Version"] = CIAM_FRAMEWORK_VERSION
    response["Cache-Control"] = "no-store"
    return response
