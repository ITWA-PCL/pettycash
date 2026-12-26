from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django import forms
from django.http import Http404, HttpResponse, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods

from apps.accounts.rate_limit import rate_limit
from apps.accounts.views import can_manage_users
from apps.accounts.models import User
from .audit import log_event, record_transaction_log
from .email_digest import ERROR_MESSAGES, digest_context, next_schedule, render_digest, send_digest_email, smtp_ready
from .email_forms import EmailSettingsForm
from .models import EmailDigestRun
from .system_settings import get_system_settings


@sensitive_post_parameters('smtp_password')
@login_required
@require_http_methods(['GET', 'POST'])
def email_settings(request):
    if not can_manage_users(request.user):
        return HttpResponseForbidden('ไม่มีสิทธิ์ตั้งค่าอีเมล')
    config = get_system_settings()
    form = EmailSettingsForm(request.POST if request.method == 'POST' else None, instance=config)
    if request.method == 'POST' and form.is_valid():
        form.save()
        log_event(request.user, 'UPDATE_EMAIL_SETTINGS', 'SMTP', 'บันทึกการตั้งค่าอีเมล ไม่มีการส่งข้อความ')
        record_transaction_log(
            category="system_setting",
            action="update_email_settings",
            status="success",
            message=f"ผู้ดูแล '{request.user.username}' แก้ไขการตั้งค่าอีเมล SMTP",
            details={"changed_fields": list(form.changed_data)},
            triggered_by=f"user:{request.user.username}",
            request=request,
            actor_username=request.user.username,
        )
        messages.success(request, 'บันทึกการตั้งค่าอีเมลแล้ว')
        return redirect('email_settings')
    latest = EmailDigestRun.objects.first()
    heartbeat = config.email_scheduler_checked_at
    next_run = next_schedule(config, latest)
    last_failure = latest.deliveries.exclude(error_code='').first() if latest and latest.failed_count else None
    response = render(request, 'core/email_settings.html', {
        'form': form, 'config': config, 'latest': latest,
        'smtp_ready': smtp_ready(config), 'password_saved': bool(config.smtp_password),
        'scheduler_recent': bool(heartbeat and heartbeat >= timezone.now() - timedelta(minutes=12)),
        'next_run': next_run, 'run_is_due': bool(next_run and next_run <= timezone.now()),
        'last_error': ERROR_MESSAGES.get(last_failure.error_code, '') if last_failure else '',
        'test_email': request.user.email,
        'preview_users': User.objects.filter(is_active=True).only('pk', 'first_name', 'last_name', 'username', 'email').order_by('first_name', 'username'),
    })
    response['Cache-Control'] = 'no-store'
    return response


def selected_user(raw):
    if not raw:
        return None
    try:
        user_id = forms.IntegerField(min_value=1, max_value=9223372036854775807).clean(raw)
    except forms.ValidationError:
        raise Http404('ไม่พบผู้ใช้') from None
    return get_object_or_404(User, pk=user_id, is_active=True)


@login_required
@require_http_methods(['GET'])
def email_preview(request):
    if not can_manage_users(request.user):
        return HttpResponseForbidden('ไม่มีสิทธิ์ดูสรุปงานทั้งหมด')
    _, _, html = render_digest(digest_context(selected_user(request.GET.get('user'))), test=True)
    response = HttpResponse(html)
    response['Cache-Control'] = 'no-store'
    response['X-Frame-Options'] = 'SAMEORIGIN'
    response['Content-Security-Policy'] = "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"
    return response


@login_required
@require_http_methods(['POST'])
@rate_limit('email_test', limit=10, window=60, methods=('POST',), per_user=True)
def email_test(request):
    if not can_manage_users(request.user):
        return HttpResponseForbidden('ไม่มีสิทธิ์ทดสอบอีเมล')
    try:
        recipient = forms.EmailField().clean(request.POST.get('test_email', ''))
    except forms.ValidationError:
        messages.error(request, 'กรุณากรอกอีเมลผู้รับทดสอบให้ถูกต้อง')
        return redirect('email_settings')
    # Only the explicit recipient receives a test, never every configured address.
    # This does not consume the day's scheduled digest or change claims.
    user = selected_user(request.POST.get('user'))
    success, code = send_digest_email(get_system_settings(), recipient, render_digest(digest_context(user), test=True))
    log_event(request.user, 'TEST_EMAIL', 'SMTP', 'Mail Server รับข้อความทดสอบแล้ว' if success else f'ส่งทดสอบไม่สำเร็จ: {code}')
    if success:
        messages.success(request, 'Mail Server รับข้อความทดสอบแล้ว กรุณาตรวจกล่องจดหมายและ Spam ของผู้รับ')
    else:
        messages.error(request, ERROR_MESSAGES[code])
    return redirect('email_settings')
