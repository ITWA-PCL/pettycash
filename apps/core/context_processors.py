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
    except Exception:
        idle_minutes = 30
        warning_seconds = 60

    return {
        "unread_notifications": unread[:5],
        "unread_notification_count": unread.count(),
        "idle_timeout_config": {
            "idle_minutes": idle_minutes,
            "warning_seconds": warning_seconds,
        },
    }
