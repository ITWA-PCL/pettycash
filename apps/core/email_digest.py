"""Saved SMTP configuration and an idempotent daily overview. Never sends on save."""
from collections import Counter
from datetime import datetime, timedelta
from decimal import Decimal
from email.utils import formataddr
import smtplib
import ssl
from zoneinfo import ZoneInfo

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.core.mail import EmailMultiAlternatives
from django.core.mail.backends.smtp import EmailBackend
from django.db import transaction
from django.db.models import Q
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone

from apps.claims.models import ClaimRequest
from apps.claims.pending_work import pending_recipients
from .audit import log_event
from .email_forms import recipient_addresses
from .integrations import public_base_url
from .models import EmailDigestDelivery, EmailDigestRun, SystemSettings
from .system_settings import get_system_settings

BANGKOK = ZoneInfo('Asia/Bangkok')
MAX_PREVIEW_ROWS = 100
ERROR_MESSAGES = {
    'AUTH': 'ยืนยันตัวตน SMTP ไม่สำเร็จ ตรวจ Username / Password หรือสิทธิ์ SMTP ของบัญชี',
    'TLS': 'เชื่อมต่อแบบเข้ารหัสไม่สำเร็จ ตรวจ Port / TLS และใบรับรองของ Mail Server',
    'CONNECTION': 'เชื่อมต่อ Mail Server ไม่สำเร็จ ตรวจ Host / Port และการเชื่อมต่อเครือข่าย',
    'SMTP': 'Mail Server ไม่รับข้อความ ตรวจอีเมลผู้ส่ง ผู้รับ และข้อจำกัดของ Server',
    'CONFIG': 'การตั้งค่า SMTP หรืออีเมลยังไม่ครบหรือไม่ถูกต้อง',
    'NO_DELIVERY': 'Mail Server ยังไม่ยืนยันรับข้อความ',
}


def bangkok_now():
    return timezone.localtime(timezone.now(), BANGKOK)


def smtp_ready(config):
    return bool(config.smtp_host and config.smtp_from_email
                and (not config.smtp_username or config.smtp_password))


def pending_claims():
    config = get_system_settings()
    candidates = ClaimRequest.objects.exclude(status__in=(ClaimRequest.Status.REJECTED, ClaimRequest.Status.CANCELLED)).filter(
        ~Q(status=ClaimRequest.Status.COMPLETED) |
        (Q(cfo__isnull=False, accounting_approved_at__isnull=False) &
         (Q(cfo_acknowledged_at__isnull=True) | Q(cfo_excess_acknowledged_at__isnull=True)))
    ).select_related('requester', 'supervisor', 'executive', 'accounting_manager', 'accountant', 'cfo').prefetch_related(
        'approval_records', 'budget_approvals__approver', 'items').order_by('created_at', 'pk')
    claims = []
    for claim in candidates:
        # Display/routing only; avoid reading settings again for each legacy claim.
        if claim.approval_threshold is None:
            claim.approval_threshold = config.executive_approval_threshold
        claim._email_task_owners = pending_recipients(claim)
        if claim.status != ClaimRequest.Status.COMPLETED or claim._email_task_owners:
            claims.append(claim)
    return claims


def digest_context(user=None, *, claims=None):
    claims = pending_claims() if claims is None else claims
    counts = Counter()
    rows = []
    total = 0
    base = public_base_url().rstrip('/')
    for claim in claims:
        owners = claim._email_task_owners if hasattr(claim, '_email_task_owners') else pending_recipients(claim)
        if user:
            status = next((label for actor, label in owners if actor.pk == user.pk), None)
            if not status:
                continue
        else:
            status = ' · '.join(label for actor, label in owners) if claim.status == ClaimRequest.Status.COMPLETED else claim.workflow_status_display
        total += 1
        counts[status] += 1
        if len(rows) < MAX_PREVIEW_ROWS:
            amount = claim.requested_total
            if user and claim.status == ClaimRequest.Status.PENDING_BUDGET_APPROVAL:
                departments = {approval.department for approval in claim.budget_approvals.all()
                               if approval.approver_id == user.pk and approval.approved_at is None}
                amount = sum((item.requested_amount for item in claim.items.all()
                              if item.budget_approver_id == user.pk and item.department in departments), Decimal('0'))
            rows.append({
                'document': claim.document_number or f'แบบร่าง #{claim.pk}',
                'requester': claim.requester.get_full_name() or claim.requester.username,
                'purpose': claim.purpose, 'amount': f'{amount:,.2f}',
                'status': status, 'date': claim.request_date,
                'url': base + reverse('claim_detail', kwargs={'claim_id': claim.pk}) if base.startswith('https://') else '',
            })
    return {'generated_at': bangkok_now(), 'total': total, 'rows': rows,
            'personal': bool(user), 'recipient_name': user.get_full_name() or user.username if user else '',
            'counts': list(counts.items()), 'remaining': max(0, total - len(rows)),
            'list_url': base + reverse('dashboard' if user else 'claim_list') if base.startswith('https://') else ''}


def render_digest(context, *, test=False):
    context = {**context, 'is_test': test}
    heading = 'งานค้างของคุณ' if context.get('personal') else 'สรุปงานค้าง'
    subject = f'{"[ทดสอบ] " if test else ""}WA Petty Cash · {heading} {context["generated_at"]:%d/%m/%Y} ({context["total"]} รายการ)'
    return subject, render_to_string('core/email/digest.txt', context), render_to_string('core/email/digest.html', context)


def send_digest_email(config, recipient, rendered):
    if not smtp_ready(config):
        return False, 'CONFIG'
    try:
        addresses = recipient_addresses(recipient)
        if len(addresses) != 1:
            return False, 'CONFIG'
        recipient = addresses[0]
        subject, text, html = rendered
        with EmailBackend(host=config.smtp_host, port=config.smtp_port,
                username=config.smtp_username or '', password=config.smtp_password or '',
                use_tls=config.smtp_security == 'STARTTLS', use_ssl=config.smtp_security == 'SSL',
                timeout=10, fail_silently=False) as connection:
            mail = EmailMultiAlternatives(subject=subject, body=text,
                from_email=formataddr((config.smtp_from_name or 'WA Petty Cash', config.smtp_from_email)),
                to=[recipient], connection=connection)
            mail.attach_alternative(html, 'text/html')
            return (True, '') if mail.send() == 1 else (False, 'NO_DELIVERY')
    except smtplib.SMTPAuthenticationError:
        return False, 'AUTH'
    except ssl.SSLError:
        return False, 'TLS'
    except smtplib.SMTPException:
        return False, 'SMTP'
    except OSError:
        return False, 'CONNECTION'
    except (ValueError, ValidationError):
        return False, 'CONFIG'


def run_daily_digest(*, force=False):
    config = get_system_settings()
    now = bangkok_now()
    SystemSettings.objects.filter(pk=config.pk).update(email_scheduler_checked_at=now)
    if not config.email_digest_enabled:
        return 'DISABLED'
    if not force and now.time() < config.daily_reminder_time:
        return 'NOT_DUE'
    try:
        recipients = recipient_addresses(config.email_digest_recipients)
    except ValidationError:
        recipients = []
        recipient_config_error = True
    else:
        recipient_config_error = not recipients and not config.email_digest_personal_enabled
    with transaction.atomic():
        run, _ = EmailDigestRun.objects.get_or_create(run_date=now.date())
        run = EmailDigestRun.objects.select_for_update().get(pk=run.pk)
        # A second scheduler waits on this lock, then skips the completed run.
        if run.status == EmailDigestRun.Status.SUCCESS:
            return 'ALREADY_SENT'
        run.status = EmailDigestRun.Status.RUNNING
        run.last_attempt_at = now
        run.finished_at = None
        claims = pending_claims()
        context = digest_context(claims=claims)
        run.pending_count = context['total']
        jobs = [('SUMMARY', recipient, context) for recipient in recipients]
        run.missing_email_users = []
        if config.email_digest_personal_enabled:
            users = {}
            for claim in claims:
                for actor, _ in claim._email_task_owners:
                    users[actor.pk] = actor
            sent_user_scopes = set(run.deliveries.filter(sent_at__isnull=False).values_list('scope', flat=True))
            for actor in users.values():
                scope = f'USER:{actor.pk}'
                if scope in sent_user_scopes:
                    continue
                address = actor.email.strip().lower()
                try:
                    validate_email(address)
                except ValidationError:
                    run.missing_email_users.append({'id': actor.pk,
                        'name': actor.get_full_name() or actor.username,
                        'reason': 'อีเมลไม่ถูกต้อง' if address else 'ยังไม่มีอีเมลในโปรไฟล์'})
                    continue
                jobs.append((scope, address, digest_context(actor, claims=claims)))
        failed = int(recipient_config_error)
        if not smtp_ready(config):
            failed = max(1, len(jobs))
        else:
            for scope, recipient, recipient_context in jobs:
                delivery, _ = EmailDigestDelivery.objects.get_or_create(run=run, email=recipient, scope=scope)
                if delivery.sent_at:
                    continue
                success, code = send_digest_email(config, recipient, render_digest(recipient_context))
                delivery.sent_at = timezone.now() if success else None
                delivery.error_code = code
                delivery.save(update_fields=['sent_at', 'error_code'])
                failed += not success
        run.sent_count = run.deliveries.filter(sent_at__isnull=False).count()
        run.failed_count = failed
        incomplete = failed or run.missing_email_users
        run.status = (EmailDigestRun.Status.PARTIAL if incomplete and run.sent_count else
                      EmailDigestRun.Status.FAILED if incomplete else EmailDigestRun.Status.SUCCESS)
        run.finished_at = timezone.now()
        run.save()
        log_event(None, 'DAILY_EMAIL_DIGEST', str(run.run_date),
                  f'{run.status}; ค้าง {run.pending_count} รายการ; สำเร็จ {run.sent_count}; ไม่สำเร็จ {failed}; ไม่มีอีเมล/อีเมลไม่ถูกต้อง {len(run.missing_email_users)} คน')
        return run.status


def next_schedule(config, latest):
    now = bangkok_now()
    if not config.email_digest_enabled:
        return None
    day = now.date()
    if latest and latest.run_date == day and latest.status == EmailDigestRun.Status.SUCCESS:
        day += timedelta(days=1)
    return datetime.combine(day, config.daily_reminder_time, tzinfo=BANGKOK)
