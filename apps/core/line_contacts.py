"""Observe signed private LINE contacts; only an administrator can bind users."""
import hashlib

import requests
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from . import line
from .models import LineContact
from .system_settings import get_system_settings


def bot_key():
    secret = get_system_settings().line_channel_secret
    return hashlib.sha256(secret.encode()).hexdigest() if secret else ''


def record_contact(event, identity):
    """Called only after webhook signature validation and event deduplication."""
    kind = event.get('type')
    stamp = event.get('timestamp')
    if kind not in ('follow', 'unfollow', 'message', 'postback') or type(stamp) is not int or not 0 < stamp <= 9223372036854775807:
        return
    key = bot_key()
    if not key:
        return
    contact, _ = LineContact.objects.get_or_create(bot_key=key, line_user_id=identity)
    contact = LineContact.objects.select_for_update().get(pk=contact.pk)
    if stamp < contact.last_event_timestamp or (stamp == contact.last_event_timestamp and not contact.is_friend and kind != 'unfollow'):
        return
    contact.last_event_timestamp = stamp
    contact.last_seen_at = timezone.now()
    contact.is_friend = kind != 'unfollow'
    if kind == 'follow':
        # Profile failure never prevents collecting the user ID or receiving events.
        config = get_system_settings()
        try:
            response = requests.get(f'{line.API_BASE}/profile/{identity}',
                headers={'Authorization': f'Bearer {config.line_channel_access_token}'}, timeout=3, allow_redirects=False)
            if response.status_code == 200:
                name = response.json().get('displayName')
                if isinstance(name, str):
                    contact.display_name = name[:200]
        except (requests.RequestException, ValueError, TypeError, AttributeError):
            pass
    contact.save(update_fields=['display_name', 'is_friend', 'last_event_timestamp', 'last_seen_at'])


def available_contacts(user_id=None):
    from apps.accounts.models import User
    taken = User.objects.exclude(line_user_id__isnull=True).exclude(line_user_id='')
    if user_id:
        taken = taken.exclude(pk=user_id)
    return LineContact.objects.filter(bot_key=bot_key(), is_friend=True).exclude(
        line_user_id__in=taken.values('line_user_id'))


@login_required
@require_GET
@never_cache
def contacts_list(request):
    from apps.accounts.views import can_manage_users
    if not can_manage_users(request.user):
        return JsonResponse({'ok': False, 'message': 'เฉพาะผู้ดูแลระบบเท่านั้น'}, status=403)
    user_id = request.GET.get('user_id', '')
    if user_id and (not user_id.isdecimal() or len(user_id) > 15):
        return JsonResponse({'ok': False, 'message': 'บัญชีผู้ใช้ไม่ถูกต้อง'}, status=400)
    raw_limit = (request.GET.get('limit') or '').strip()
    if raw_limit:
        if not raw_limit.isdecimal() or not (1 <= int(raw_limit) <= 100):
            return JsonResponse({'ok': False, 'message': 'จำนวนที่ขอไม่ถูกต้อง (1-100)'}, status=400)
        limit = int(raw_limit)
    else:
        limit = 100
    contacts = available_contacts(int(user_id) if user_id else None)
    return JsonResponse({'ok': True, 'contacts': [
        {'id': contact.pk, 'label': str(contact), 'line_user_id': contact.line_user_id}
        for contact in contacts[:limit]
    ]})
