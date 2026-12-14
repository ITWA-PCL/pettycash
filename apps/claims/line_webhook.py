"""Signed, idempotent private-chat LINE actions using the existing claim flow."""
import base64
import hashlib
import hmac
import json
from uuid import UUID

from django.contrib.auth.decorators import login_required
from django.core import signing
from django.db import transaction
from django.http import HttpResponse, JsonResponse
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from apps.accounts.models import User
from apps.accounts.rate_limit import rate_limit
from apps.core import line
from apps.core.audit import log_event
from apps.core.system_settings import get_system_settings
from .models import ClaimRequest, LineApprovalPrompt, LineWebhookReceipt


def process_demo(identity, data):
    try:
        token, action = data.removeprefix('ld:').rsplit(':', 1)
        if action != 'approve':
            raise ValueError
        payload = signing.loads(token, salt='line-interaction-demo-v1', max_age=3600)
        if not isinstance(payload, dict) or payload.get('l') != identity or not isinstance(payload.get('n'), str) or len(payload['n']) != 32:
            raise ValueError
        actor = User.objects.get(pk=payload.get('u'), line_user_id=identity, notification_channel='LINE', is_active=True)
    except (signing.BadSignature, User.DoesNotExist, ValueError, TypeError):
        return 'ปุ่มตัวอย่างหมดอายุหรือไม่ใช่บัญชีที่ได้รับแจ้ง'
    _, first = LineWebhookReceipt.objects.get_or_create(event_id='demo:' + payload['n'])
    if not first:
        return 'ตัวอย่างนี้ทดสอบไปแล้ว ไม่ได้ทำรายการซ้ำครับ'
    line.show_loading(identity)
    now = timezone.localtime()
    log_event(actor, 'LINE_DEMO', 'DEMO-LINE', 'ทดสอบปุ่มและข้อความตอบรับ ไม่เปลี่ยนข้อมูลคำขอ')
    return line.flex_message('ทดสอบปุ่มสำเร็จ',
        'รับคำสั่งอนุมัติใน LINE แล้ว\n\n'
        'คำขอ: DEMO-LINE (ตัวอย่าง)\n'
        f'ผู้ดำเนินการ: {actor.get_full_name() or actor.username}\n'
        f'วันที่ {now:%d/%m/%Y} เวลา {now:%H:%M:%S} น.\n\n'
        'นี่คือรูปแบบการตอบรับหลังกดปุ่ม\nไม่มีคำขอจริงถูกสร้างหรือแก้ไข และไม่ต้องเปิดเว็บ', [])


def process_event(event):
    from .views import (TELEGRAM_REJECTION_REASONS, TELEGRAM_RETURN_REASONS, acknowledge_cfo,
        process_telegram_approval, telegram_action_keyboard, telegram_approval_context, telegram_rejection_keyboard)
    source = event.get('source')
    if not isinstance(source, dict) or source.get('type') != 'user' or not line.USER_ID.fullmatch(str(source.get('userId', ''))):
        return None
    identity = source['userId']
    kind = event.get('type')
    from apps.core.line_contacts import record_contact
    record_contact(event, identity)
    if kind == 'follow':
        return 'เพิ่มเพื่อนแล้วครับ ไม่ต้องส่งรหัส ผู้ดูแลระบบจะเลือกผูกบัญชี LINE ของคุณให้ เมื่อผูกแล้วจะได้รับแจ้งเตือนเฉพาะงานของคุณ'
    if kind == 'message':
        message = event.get('message')
        if isinstance(message, dict) and message.get('type') == 'text' and isinstance(message.get('text'), str) and message['text'].strip().lower() in ('รหัสผู้ใช้', 'user id', '/id'):
            return f'LINE User ID ของคุณ:\n{identity}\n\nส่งรหัสนี้ให้ผู้ดูแลระบบกรอกในบัญชีผู้ใช้งาน แล้วเลือกช่องทาง LINE'
        return None
    if kind != 'postback' or not isinstance(event.get('postback'), dict):
        return None
    data = event['postback'].get('data', '')
    if not isinstance(data, str) or len(data) > 300:
        return 'ปุ่มไม่ถูกต้อง กรุณาเปิดรายละเอียดคำขอบนเว็บ'
    if data.startswith('ld:'):
        return process_demo(identity, data)
    try:
        prefix, token, action = data.split(':', 2)
        if prefix != 'la':
            raise ValueError
        prompt = LineApprovalPrompt.objects.select_related('actor').get(token=UUID(token))
    except (ValueError, LineApprovalPrompt.DoesNotExist):
        return 'ไม่พบคำขอหรือปุ่มนี้หมดอายุแล้ว'
    # Lock the claim before reading its context, exactly as other channels do.
    claim = ClaimRequest.objects.select_for_update(of=('self',)).select_related('requester').get(pk=prompt.claim_request_id)
    actor = User.objects.select_for_update().get(pk=prompt.actor_id)
    if not actor.is_active or actor.notification_channel != 'LINE' or actor.line_user_id != identity or prompt.line_user_id != identity:
        return 'ปุ่มนี้สำหรับผู้อนุมัติที่ได้รับแจ้งเท่านั้น'
    if prompt.context != telegram_approval_context(claim):
        return 'คำขอนี้ดำเนินการแล้วหรือมีการแก้ไข กรุณาใช้ข้อความล่าสุดหรือเปิดหน้าเว็บ'
    allowed = {'approve', 'reject-menu', 'return-menu', 'approval-menu', *TELEGRAM_REJECTION_REASONS, *TELEGRAM_RETURN_REASONS}
    if action in allowed:
        if not claim.can_approve(actor) or claim.requester_id == actor.pk:
            return 'คุณไม่มีสิทธิ์อนุมัติในขั้นตอนนี้ หรือรายการนี้ดำเนินการแล้ว'
        line.show_loading(identity)
        if action in ('reject-menu', 'return-menu', 'approval-menu'):
            keyboard = telegram_action_keyboard(claim, actor) if action == 'approval-menu' else telegram_rejection_keyboard(claim, returning=action == 'return-menu', actor=actor)
            title = 'เลือกการอนุมัติ' if action == 'approval-menu' else ('เลือกเหตุผลส่งกลับแก้ไข' if action == 'return-menu' else 'เลือกเหตุผลไม่อนุมัติ')
            actions = line.line_actions(claim, actor, keyboard, reverse('claim_detail', kwargs={'claim_id': claim.pk}), include_details=False)
            return line.flex_message(title, f'คำขอ {claim.document_number or claim.pk}', actions)
        outcome = process_telegram_approval(claim, actor, action)
    elif action in ('ack-initial', 'ack-excess'):
        line.show_loading(identity)
        outcome = 'บันทึกรับทราบแล้ว' if acknowledge_cfo(claim, actor, action.removeprefix('ack-')) else 'รายการนี้รับทราบแล้วหรือคุณไม่มีสิทธิ์'
    elif action == 'receive' or (action.startswith('receive-') and action.removeprefix('receive-').isdigit()):
        if actor.pk != claim.requester_id:
            return 'ปุ่มนี้สำหรับผู้ขอเบิกเท่านั้น'
        line.show_loading(identity)
        payment_id = action.removeprefix('receive-') if action != 'receive' else None
        outcome = process_telegram_approval(claim, actor, 'receive', payment_id)
    else:
        return 'ปุ่มไม่ถูกต้อง กรุณาเปิดรายละเอียดคำขอบนเว็บ'
    log_event(actor, 'LINE_ACTION', claim.document_number or f'คำขอ #{claim.pk}', f'{action}: {outcome}')
    claim.refresh_from_db()
    return line.action_result(claim, actor, outcome)


@csrf_exempt
@require_POST
def webhook(request):
    config = get_system_settings()
    if not line.configured():
        return HttpResponse(status=503)
    if len(request.body) > 1024 * 1024:
        return HttpResponse(status=413)
    signature = request.headers.get('X-Line-Signature', '')
    expected = base64.b64encode(hmac.new(config.line_channel_secret.encode(), request.body, hashlib.sha256).digest()).decode()
    if not hmac.compare_digest(signature.encode(), expected.encode()):
        return HttpResponse(status=403)
    try:
        data = json.loads(request.body)
        events = data.get('events') if isinstance(data, dict) else None
        if not isinstance(events, list) or len(events) > 100 or any(not isinstance(event, dict) for event in events):
            raise ValueError
    except (ValueError, TypeError):
        return HttpResponse(status=400)
    for event in events:
        event_id = event.get('webhookEventId')
        if not isinstance(event_id, str) or not event_id or len(event_id) > 200:
            continue
        with transaction.atomic():
            _, first = LineWebhookReceipt.objects.get_or_create(event_id=event_id)
            if not first:
                continue
            result = process_event(event)
        if result:
            line.reply(event.get('replyToken'), message=result if isinstance(result, dict) else None, text=result if isinstance(result, str) else None)
    # LINE's Verify button sends an empty events array; no workflow is changed.
    return HttpResponse(status=200)


@login_required
@require_POST
@rate_limit('line_test', limit=10, window=60, methods=('POST',), per_user=True)
def test_message(request):
    from apps.accounts.views import can_manage_users
    if not can_manage_users(request.user):
        return JsonResponse({'ok': False, 'message': 'ไม่มีสิทธิ์ทดสอบ LINE'}, status=403)
    identity = request.POST.get('line_user_id', '').strip()
    if not line.USER_ID.fullmatch(identity):
        return JsonResponse({'ok': False, 'message': 'กรุณาระบุ LINE User ID รูปแบบ U ตามด้วยอักขระ 32 ตัว'}, status=400)
    if not line.configured():
        return JsonResponse({'ok': False, 'message': 'กรุณาบันทึก Channel Access Token, Channel Secret และเปิดใช้งาน LINE ก่อน'}, status=503)
    ok = line.api_request('message/push', {'to': identity, 'messages': [{'type': 'text', 'text': 'ทดสอบ Petty Cash: บัญชี LINE นี้รับการแจ้งเตือนได้แล้ว'}]})
    log_event(request.user, 'TEST_LINE', 'LINE', 'ส่งข้อความทดสอบสำเร็จ' if ok else 'ส่งข้อความทดสอบไม่สำเร็จ')
    return JsonResponse({'ok': ok, 'message': 'ส่งแล้ว กรุณาตรวจสอบ LINE' if ok else 'ส่งไม่สำเร็จ กรุณาตรวจค่าการเชื่อมต่อ การเพิ่มเพื่อน และโควต้าข้อความ'}, status=200 if ok else 502)
