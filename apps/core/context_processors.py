def notifications(request):
    if not request.user.is_authenticated:
        return {
            "unread_notifications": [],
            "unread_notification_count": 0,
            "idle_timeout_config": None,
        }
    from .models import Notification
    from .system_settings import get_system_settings

    unread = Notification.objects.filter(recipient=request.user, is_read=False)
    try:
        cfg = get_system_settings()
        idle_minutes = max(5, int(getattr(cfg, "ciam_idle_timeout_minutes", 30) or 30))
        warning_seconds = max(10, int(getattr(cfg, "ciam_idle_warning_seconds", 60) or 60))
        sso_enabled = bool(getattr(cfg, "ciam_sso_enabled", False))
        break_glass_active = bool(getattr(cfg, "ciam_break_glass_active", False))
        ciam_base_url = (
            (getattr(cfg, "ciam_base_url", "") or "").strip().rstrip("/")
            if (sso_enabled and not break_glass_active)
            else ""
        )
    except Exception:
        idle_minutes = 30
        warning_seconds = 60
        ciam_base_url = ""

    return {
        "unread_notifications": unread[:5],
        "unread_notification_count": unread.count(),
        "idle_timeout_config": {
            "idle_minutes": idle_minutes,
            "warning_seconds": warning_seconds,
            "is_sso_session": request.session.get("auth_provider") == "ciam_sso",
            "ciam_base_url": ciam_base_url,
        },
    }
