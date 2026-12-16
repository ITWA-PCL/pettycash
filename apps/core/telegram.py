import logging
from html import escape

import requests
from django.conf import settings
from django.utils import timezone
from .system_settings import get_system_settings
from .integrations import public_base_url, telegram_token, telegram_group
from .notification_formatting import telegram_body_html


logger = logging.getLogger(__name__)


def telegram_is_configured() -> bool:
    return get_system_settings().telegram_enabled and bool(telegram_token())


def build_telegram_text(title: str, message: str, link: str = "", icon: str = "🔔") -> str:
    sent_at = timezone.localtime()
    date_time = f"วันที่ {sent_at:%d/%m/%Y} เวลา {sent_at:%H:%M} น."
    text = f"<b>WA Petty Cash</b>\n{date_time}\n\n{icon} <b>{escape(title)}</b>\n{telegram_body_html(message)}".strip()
    base_url = public_base_url()
    if link and base_url.startswith("https://"):
        # Absolute links from a previous host are rewritten onto the current site too.
        from urllib.parse import urlsplit
        parts = urlsplit(link)
        path = parts.path + (('?' + parts.query) if parts.query else '')
        detail_url = f"{base_url}/{path.lstrip('/')}"
        text += f'\n\n📄 <a href="{escape(detail_url, quote=True)}">เปิดรายละเอียดคำขอ</a>'
    return text


def telegram_api_request(method: str, payload: dict) -> bool:
    if not telegram_is_configured():
        return False
    response = None
    try:
        response = requests.post(
            f"{settings.TELEGRAM_API_BASE_URL.rstrip('/')}/bot{telegram_token()}/{method}",
            json=payload,
            timeout=8,
            allow_redirects=False,
        )
        response.raise_for_status()
    except requests.RequestException:
        if method == 'sendMessage' and response is not None:
            from .telegram_connection import definitive_delivery_failure, mark_delivery
            try:
                if definitive_delivery_failure(response.json()):
                    mark_delivery(payload.get('chat_id'), False)
            except (ValueError, TypeError, AttributeError):
                pass
        # Request exceptions include the URL containing the bot token. Never log it.
        logger.warning("Unable to call Telegram method %s", method)
        return False
    # Telegram errors can also be returned in a JSON envelope. Only proven
    # delivery affects onboarding; transport/server failures never mean no Start.
    try:
        data = response.json()
    except (ValueError, TypeError, AttributeError):
        data = None
    if isinstance(data, dict):
        if method == 'sendMessage':
            from .telegram_connection import definitive_delivery_failure, mark_delivery
            if data.get('ok') is True:
                mark_delivery(payload.get('chat_id'), True)
            elif definitive_delivery_failure(data):
                mark_delivery(payload.get('chat_id'), False)
        return data.get('ok') is True
    return False


def send_telegram_message(chat_id: str, text: str, reply_markup: dict | None = None) -> bool:
    """Send a Telegram message without letting a remote failure stop the web workflow."""
    if not telegram_is_configured() or not chat_id:
        return False

    payload = {"chat_id": chat_id, "text": text, "parse_mode": "HTML"}
    if reply_markup:
        payload["reply_markup"] = reply_markup
    return telegram_api_request("sendMessage", payload)


def send_telegram_notification(user, title: str, message: str, link: str = "", reply_markup: dict | None = None, icon: str = "🔔") -> bool:
    """Send a direct Telegram notification when the user has enabled it."""
    if getattr(user, 'notification_channel', 'TELEGRAM') == 'LINE' or not (user.telegram_notifications_enabled and user.telegram_user_id):
        return False
    return send_telegram_message(user.telegram_user_id, build_telegram_text(title, message, link, icon), reply_markup)


def send_telegram_group_notification(title: str, message: str, link: str = "", icon: str = "🔔") -> bool:
    """Send every workflow event to the optional overview group."""
    return send_telegram_message(telegram_group(), build_telegram_text(title, message, link, icon))


def answer_telegram_callback(callback_id: str, text: str) -> bool:
    return telegram_api_request("answerCallbackQuery", {"callback_query_id": callback_id, "text": text})


def replace_telegram_callback_keyboard(callback: dict, reply_markup: dict) -> bool:
    """Change a callback message's buttons while keeping its request details."""
    message = callback.get("message") or {}
    chat_id = (message.get("chat") or {}).get("id")
    message_id = message.get("message_id")
    if not chat_id or not message_id:
        return False
    return telegram_api_request("editMessageReplyMarkup", {
        "chat_id": chat_id, "message_id": message_id, "reply_markup": reply_markup,
    })


def remove_telegram_callback_keyboard(callback: dict) -> bool:
    """Remove buttons from the Telegram message that originated a callback.

    A callback can be delivered after the same request was handled on the web,
    so removing its keyboard also makes stale approval messages unambiguous.
    """
    message = callback.get("message") or {}
    chat_id = (message.get("chat") or {}).get("id")
    message_id = message.get("message_id")
    if not chat_id or not message_id:
        return False
    return telegram_api_request(
        "editMessageReplyMarkup",
        {
            "chat_id": chat_id,
            "message_id": message_id,
            "reply_markup": {"inline_keyboard": []},
        },
    )
