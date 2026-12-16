"""LINE Messaging API transport. Credentials stay in encrypted system settings."""
import logging
import re
from uuid import uuid4

import requests
from django.utils import timezone

from .integrations import public_base_url
from .system_settings import get_system_settings
from .notification_formatting import heading_parts, line_body_component, message_chunks

logger = logging.getLogger(__name__)
USER_ID = re.compile(r'^U[0-9a-f]{32}$')
API_BASE = 'https://api.line.me/v2/bot'


def configured():
    config = get_system_settings()
    return bool(config.line_enabled and config.line_channel_access_token and config.line_channel_secret)


def api_request(method, payload, *, retry_key=None, timeout=8):
    config = get_system_settings()
    if not configured():
        return False
    headers = {'Authorization': f'Bearer {config.line_channel_access_token}'}
    if retry_key:
        headers['X-Line-Retry-Key'] = retry_key
    try:
        response = requests.post(f'{API_BASE}/{method}', json=payload, headers=headers, timeout=timeout, allow_redirects=False)
        # A retry of an already accepted push is also successful.
        success = (response.status_code == 200
                   or (method == 'chat/loading/start' and response.status_code == 202)
                   or (bool(retry_key) and response.status_code == 409))
        if not success:
            logger.warning('LINE Messaging API returned HTTP %s (%s)', response.status_code, method)
        return success
    except requests.RequestException:
        # Do not log headers, payloads, URLs from exceptions, or credentials.
        logger.warning('LINE Messaging API unavailable (%s)', method)
        return False


def detail_url(link):
    base = public_base_url().rstrip('/')
    return base + link if base.startswith('https://') and link.startswith('/') and not link.startswith('//') else ''


def flex_message(title, text, actions, *, stamp=None):
    buttons = [{'type': 'button', 'height': 'sm', 'style': 'primary' if i == 0 else 'secondary',
                'color': '#1264BD' if i == 0 else '#EEF4FC', 'action': action}
               for i, action in enumerate(actions)]
    contents = [{'type': 'text', 'text': 'WA Petty Cash', 'size': 'sm', 'weight': 'bold', 'color': '#1264BD'}]
    if stamp:
        contents.append({'type': 'text', 'text': stamp, 'size': 'sm', 'color': '#253650', 'wrap': True})
    if title:
        contents.append({'type': 'text', 'text': title[:150], 'weight': 'bold', 'size': 'lg', 'wrap': True})
    contents.append(line_body_component(text))
    bubble = {'type': 'bubble', 'body': {'type': 'box', 'layout': 'vertical', 'spacing': 'md', 'contents': contents}}
    if buttons:
        bubble['footer'] = {'type': 'box', 'layout': 'vertical', 'spacing': 'sm', 'contents': buttons}
    return {'type': 'flex', 'altText': ('WA Petty Cash · ' + (title or text))[:400], 'contents': bubble}


def line_actions(claim, actor, keyboard, link, *, include_details=True):
    from apps.claims.models import LineApprovalPrompt
    from apps.claims.views import telegram_approval_context
    actions = []
    for row in (keyboard or {}).get('inline_keyboard', []):
        for button in row:
            data = button.get('callback_data', '')
            if data:
                action = data.split(':', 2)[-1]
                prompt, _ = LineApprovalPrompt.objects.get_or_create(
                    claim_request=claim, actor=actor, line_user_id=actor.line_user_id,
                    context=telegram_approval_context(claim),
                )
                caption = {
                    'approve': 'ส่งคำสั่งอนุมัติ', 'reject-menu': 'เลือกไม่อนุมัติ',
                    'return-menu': 'เลือกส่งกลับแก้ไข', 'approval-menu': 'กลับไปเลือกการอนุมัติ',
                }.get(action)
                if not caption:
                    caption = ('ส่งคำสั่งไม่อนุมัติ' if action.startswith('reject-') else
                               'ส่งคำสั่งส่งกลับแก้ไข' if action.startswith('return-') else
                               'ส่งคำสั่งยืนยันรับเงิน' if action.startswith('receive') else 'ส่งคำสั่งรับทราบ')
                label = {
                    'approve': '✅ อนุมัติ', 'reject-menu': '❌ ไม่อนุมัติ',
                    'return-menu': '↩️ ส่งกลับแก้ไข', 'approval-menu': 'ย้อนกลับ',
                }.get(action)
                if not label:
                    reason = action.split('-', 1)[-1]
                    label = {'incomplete': 'ข้อมูล/เอกสารไม่ครบ', 'budget': 'ไม่เป็นไปตามงบประมาณ',
                             'contact-accounting': 'ติดต่อฝ่ายบัญชี'}.get(reason, button['text'][:20])
                actions.append({'type': 'postback', 'label': label,
                    'data': f'la:{prompt.token.hex}:{action}',
                    'displayText': f'{caption} · {claim.document_number or f"คำขอ #{claim.pk}"}'})
            elif include_details and button.get('url', '').startswith('https://'):
                actions.append({'type': 'uri', 'label': button['text'][:20], 'uri': button['url']})
    url = detail_url(link)
    if url and include_details:
        actions.append({'type': 'uri', 'label': 'เปิดรายละเอียดคำขอ', 'uri': url})
    return actions


def notification_messages(title, message, actions, icon='🔔', *, compact=False):
    now = timezone.localtime()
    stamp = f'{now:%d/%m/%Y} เวลา {now:%H:%M} น.'
    body = stamp + '\n\n' + message
    if len(body) <= 1800:
        if compact:
            return [flex_message(title, message, actions, stamp=stamp)]
        return [flex_message(icon + ' ' + title, body, actions)]
    # Structured long messages keep bold headings across cards, with actions only last.
    if any(bold for _, bold in heading_parts(message)):
        chunks = message_chunks(message)
        return [flex_message(f'{icon} {title} ({index}/{len(chunks)})', chunk,
                    actions if index == len(chunks) else [], stamp=stamp if index == 1 else None)
                for index, chunk in enumerate(chunks, 1)]
    # Keep all request lines and totals; never silently cut an unstructured summary.
    texts = [body[i:i + 4000] for i in range(0, len(body), 4000)]
    return [{'type': 'text', 'text': text} for text in texts] + [flex_message(icon + ' ' + title, 'เลือกดำเนินการกับคำขอนี้', actions)]


def claim_summary(claim, *, amount_label, amount):
    """The executive's LINE approval card; Telegram keeps its full summary."""
    requester = claim.requester
    name = requester.get_full_name() or requester.username
    if not name.startswith('คุณ'):
        name = 'คุณ' + name
    position = requester.job_title.strip() or requester.get_position_level_display()
    return (
        f'ขออนุมัติจาก: {name} ({position})\n'
        f'เลขที่ขอ: {claim.document_number or "รอออกเลขเอกสาร"}\n'
        f'วัตถุประสงค์: {claim.purpose}\n'
        f'{amount_label}: {amount:,.2f} บาท\n'
        f'ประเภท: {claim.get_request_type_display()}'
    )


def send_notification(user, title, message, claim, link, keyboard=None, icon='🔔', *, compact=False):
    if user.notification_channel != 'LINE' or not user.is_active or not USER_ID.fullmatch(user.line_user_id or '') or not configured():
        return False
    actions = line_actions(claim, user, keyboard, link, include_details=not compact)
    messages = notification_messages(title, message, actions, icon, compact=compact)
    for start in range(0, len(messages), 5):
        if not api_request('message/push', {'to': user.line_user_id, 'messages': messages[start:start + 5]}, retry_key=str(uuid4())):
            return False
    return True


def reply(reply_token, text=None, message=None):
    if not isinstance(reply_token, str) or not reply_token:
        return False
    return api_request('message/reply', {'replyToken': reply_token, 'messages': [message or {'type': 'text', 'text': text}]})


def show_loading(identity):
    if not USER_ID.fullmatch(identity or ''):
        return False
    return api_request('chat/loading/start', {'chatId': identity, 'loadingSeconds': 20}, timeout=2)


def action_result(claim, actor, outcome):
    now = timezone.localtime()
    result = 'ได้ทำการอนุมัติเรียบร้อยแล้ว' if outcome == 'อนุมัติคำขอเรียบร้อยแล้ว' else outcome
    text = f'คำขอ: {claim.document_number or claim.pk}\n{result}'
    return flex_message('', text, [], stamp=f'{now:%d/%m/%Y} เวลา {now:%H:%M} น.')


def demo_message(user):
    """A signed preview button; never references or mutates a real claim."""
    from django.core import signing
    token = signing.dumps({'u': user.pk, 'l': user.line_user_id, 'n': uuid4().hex},
                          salt='line-interaction-demo-v1', compress=True)
    data = f'ld:{token}:approve'
    if len(data) > 300:
        raise ValueError('ข้อมูลปุ่มทดสอบยาวเกินกำหนด')
    return flex_message('ทดสอบปุ่มอนุมัติ',
        'กดปุ่มด้านล่างเพื่อดูการตอบรับใน LINE\n\nตัวอย่าง DEMO-LINE นี้ไม่สร้างหรือแก้ไขคำขอเบิกจริง',
        [{'type': 'postback', 'label': 'กดทดสอบอนุมัติ', 'data': data,
          'displayText': 'กำลังทดสอบปุ่มอนุมัติ · DEMO-LINE'}])


def send_summary(user, title, message, link='/'):
    if user.notification_channel != 'LINE' or not user.is_active or not USER_ID.fullmatch(user.line_user_id or '') or not configured():
        return False
    url = detail_url(link)
    actions = [{'type': 'uri', 'label': 'เปิดรายการในระบบ', 'uri': url}] if url else []
    return api_request('message/push', {'to': user.line_user_id, 'messages': notification_messages(title, message, actions)}, retry_key=str(uuid4()))
