from datetime import date, datetime, time
from decimal import Decimal
from io import StringIO
import smtplib
from unittest.mock import patch

from django.core.management import call_command
from django.db import connection
from django.test import Client, TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.claims.models import ClaimRequest
from .email_digest import BANGKOK, digest_context, render_digest, run_daily_digest, send_digest_email
from .email_forms import EmailSettingsForm
from .models import AdminAuditLog, DailyReminderRun, EmailDigestRun, SystemSettings


class EmailDigestFixture:
    def setUp(self):
        self.admin = User.objects.create_superuser('email-admin', email='admin@example.com')
        self.user = User.objects.create_user('requester', first_name='ผู้ขอ')
        self.config, _ = SystemSettings.objects.get_or_create(pk=1)
        self.config.email_digest_enabled = True
        self.config.email_digest_personal_enabled = False
        self.config.email_digest_recipients = 'one@example.com, two@example.com'
        self.config.smtp_host = 'smtp.example.com'
        self.config.smtp_port = 587
        self.config.smtp_security = 'STARTTLS'
        self.config.smtp_username = 'sender@example.com'
        self.config.smtp_password = 'smtp-test-secret'
        self.config.smtp_from_email = 'alerts@example.com'
        self.config.smtp_from_name = 'WA Petty Cash'
        self.config.daily_reminder_time = time(8)
        self.config.public_base_url = 'https://pettycash.example'
        self.config.require_signature_on_first_login = False
        self.config.save()
        self.now = datetime(2026, 12, 10, 8, 3, tzinfo=BANGKOK)
        self.enterContext(patch('apps.core.email_digest.bangkok_now', return_value=self.now))
        self.client.force_login(self.admin)

    def claim(self, status=ClaimRequest.Status.PENDING_SUPERVISOR, **kwargs):
        return ClaimRequest.objects.create(requester=kwargs.pop('requester', self.user), supervisor=kwargs.pop('supervisor', self.admin),
            purpose=kwargs.pop('purpose', 'ค่าเดินทาง'), status=status,
            request_date=date(2026, 12, 9), requested_total=Decimal('2000'), **kwargs)

    def settings_data(self, **changes):
        data = {name: getattr(self.config, name) for name in EmailSettingsForm.Meta.fields}
        data['daily_reminder_time'] = '08:00'
        data['smtp_password'] = ''
        data.update(changes)
        return data

class EmailDigestTests(EmailDigestFixture, TestCase):
    @patch('apps.core.email_digest.send_digest_email', return_value=(True, ''))
    def test_once_per_bangkok_day_and_never_chat_or_personal_email(self, send):
        self.claim()
        self.claim(ClaimRequest.Status.PENDING_BUDGET_APPROVAL)
        self.claim(ClaimRequest.Status.COMPLETED)
        with patch('apps.core.telegram.send_telegram_notification') as telegram, patch('apps.core.line.send_summary') as line:
            self.assertEqual(run_daily_digest(), 'SUCCESS')
            self.assertEqual(run_daily_digest(), 'ALREADY_SENT')
        self.assertEqual(send.call_count, 2)
        self.assertEqual({call.args[1] for call in send.call_args_list}, {'one@example.com', 'two@example.com'})
        telegram.assert_not_called()
        line.assert_not_called()
        run = EmailDigestRun.objects.get()
        self.assertEqual(run.pending_count, 2)
        self.assertEqual(run.sent_count, 2)
        self.assertEqual(run.deliveries.filter(sent_at__isnull=False).count(), 2)

    @patch('apps.core.email_digest.send_digest_email', return_value=(True, ''))
    def test_failed_recipients_retry_without_resending_successful_recipients(self, send):
        send.side_effect = [(True, ''), (False, 'CONNECTION')]
        self.assertEqual(run_daily_digest(), 'PARTIAL')
        self.assertEqual(EmailDigestRun.objects.get().failed_count, 1)
        send.reset_mock(side_effect=True)
        send.return_value = (True, '')
        self.assertEqual(run_daily_digest(), 'SUCCESS')
        send.assert_called_once()
        self.assertEqual(send.call_args.args[1], 'two@example.com')
        self.assertEqual(EmailDigestRun.objects.get().sent_count, 2)

    @patch('apps.core.email_digest.send_digest_email', return_value=(True, ''))
    def test_disabled_and_before_schedule_do_not_send_or_consume_day(self, send):
        self.config.email_digest_enabled = False
        self.config.save()
        self.assertEqual(run_daily_digest(force=True), 'DISABLED')
        self.config.email_digest_enabled = True
        self.config.daily_reminder_time = time(9)
        self.config.save()
        self.assertEqual(run_daily_digest(), 'NOT_DUE')
        send.assert_not_called()
        self.assertFalse(EmailDigestRun.objects.exists())
        self.config.refresh_from_db()
        self.assertEqual(self.config.email_scheduler_checked_at, self.now)

    @patch('apps.core.email_digest.send_digest_email', return_value=(True, ''))
    def test_legacy_chat_marker_does_not_skip_email_and_force_does_not_duplicate(self, send):
        DailyReminderRun.objects.create(run_date=self.now.date())
        call_command('send_daily_pending_reminders', '--if-due', stdout=StringIO())
        call_command('send_daily_pending_reminders', '--force', stdout=StringIO())
        self.assertEqual(send.call_count, 2)
        self.assertEqual(EmailDigestRun.objects.count(), 1)

    def test_missing_recipients_or_smtp_is_failed_not_success(self):
        self.config.email_digest_recipients = ''
        self.config.save()
        with patch('apps.core.email_digest.send_digest_email') as send:
            self.assertEqual(run_daily_digest(), 'FAILED')
        send.assert_not_called()
        self.assertEqual(EmailDigestRun.objects.get().sent_count, 0)

    def test_template_is_escaped_and_links_to_exact_claim_and_uses_ddmmyyyy(self):
        claim = self.claim(document_number='HO-69120002', purpose='<script>alert(1)</script>')
        self.claim(ClaimRequest.Status.REJECTED, document_number='HIDDEN-REJECTED')
        context = digest_context()
        subject, text, html = render_digest(context, test=True)
        self.assertEqual(context['total'], 1)
        self.assertIn('[ทดสอบ]', subject)
        self.assertIn('10/12/2026', subject)
        self.assertIn('09/12/2026', html)
        self.assertIn(f'https://pettycash.example/claims/{claim.pk}/', html)
        self.assertIn('&lt;script&gt;', html)
        self.assertNotIn('<script>', html)
        self.assertNotIn('HIDDEN-REJECTED', text)
        self.assertNotIn(self.config.smtp_password, text + html)

    def test_empty_digest_and_more_than_preview_limit_are_explicit(self):
        self.assertEqual(digest_context()['total'], 0)
        self.assertIn('ไม่มีงานค้าง', render_digest(digest_context())[2])
        with patch('apps.core.email_digest.MAX_PREVIEW_ROWS', 1):
            self.claim()
            self.claim(ClaimRequest.Status.PENDING_BUDGET_APPROVAL)
            context = digest_context()
        self.assertEqual(context['remaining'], 1)
        self.assertIn('ยังมีอีก 1 รายการ', render_digest(context)[2])

    def test_password_is_encrypted_not_echoed_and_blank_preserves_it(self):
        with connection.cursor() as cursor:
            cursor.execute('SELECT smtp_password FROM core_systemsettings WHERE id = 1')
            raw = cursor.fetchone()[0]
        self.assertTrue(raw.startswith('encrypted:v1:'))
        self.assertNotIn('smtp-test-secret', raw)
        form = EmailSettingsForm(self.settings_data(), instance=self.config)
        self.assertTrue(form.is_valid(), form.errors)
        form.save()
        self.assertEqual(SystemSettings.objects.get(pk=1).smtp_password, 'smtp-test-secret')
        response = self.client.get(reverse('email_settings'))
        self.assertNotContains(response, 'smtp-test-secret')
        self.assertContains(response, 'บันทึกรหัสผ่านไว้แล้ว')
        self.assertNotContains(response, 'smtp-test-secret', html=False)

    def test_email_form_validates_addresses_host_headers_and_required_fields(self):
        for change in ({'email_digest_recipients': 'not-an-email'}, {'smtp_host': 'smtp://smtp.example.com'},
                       {'smtp_from_name': 'Name\r\nBcc: bad@example.com'}, {'smtp_from_email': ''},
                       {'smtp_port': '70000'}, {'smtp_host': ''}):
            form = EmailSettingsForm(self.settings_data(**change), instance=SystemSettings.objects.get(pk=1))
            self.assertFalse(form.is_valid(), change)
        form = EmailSettingsForm(self.settings_data(email_digest_recipients='ONE@example.com; two@example.com\none@example.com'), instance=self.config)
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data['email_digest_recipients'], 'one@example.com, two@example.com')

    @patch('apps.core.email_digest.send_digest_email')
    def test_saving_or_preview_does_not_send_and_marks_no_store(self, send):
        response = self.client.post(reverse('email_settings'), self.settings_data())
        self.assertRedirects(response, reverse('email_settings'))
        response = self.client.get(reverse('email_preview'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Cache-Control'], 'no-store')
        self.assertFalse(EmailDigestRun.objects.exists())
        send.assert_not_called()

    @patch('apps.core.email_views.send_digest_email', return_value=(True, ''))
    def test_explicit_test_sends_only_one_recipient_and_does_not_mark_daily_run(self, send):
        response = self.client.post(reverse('email_test'), {'test_email': 'tester@example.com'})
        self.assertEqual(response.status_code, 302)
        send.assert_called_once()
        self.assertEqual(send.call_args.args[1], 'tester@example.com')
        self.assertIn('[ทดสอบ]', send.call_args.args[2][0])
        self.assertFalse(EmailDigestRun.objects.exists())
        self.assertTrue(AdminAuditLog.objects.filter(action='TEST_EMAIL').exists())

    @patch('apps.core.email_views.send_digest_email')
    def test_unauthorized_csrf_and_invalid_test_cannot_send(self, send):
        self.client.force_login(self.user)
        for name in ('email_settings', 'email_preview'):
            self.assertEqual(self.client.get(reverse(name)).status_code, 403)
        self.assertEqual(self.client.post(reverse('email_test'), {'test_email': 'x@example.com'}).status_code, 403)
        csrf = Client(enforce_csrf_checks=True)
        csrf.force_login(self.admin)
        self.assertEqual(csrf.post(reverse('email_test'), {'test_email': 'x@example.com'}).status_code, 403)
        self.client.force_login(self.admin)
        self.client.post(reverse('email_test'), {'test_email': 'bad\r\nBcc: x@example.com'})
        self.assertEqual(self.client.get(reverse('email_test')).status_code, 405)
        send.assert_not_called()

    @patch('apps.core.email_digest.EmailBackend')
    def test_transport_sets_tls_and_sends_html_and_text_without_exposing_other_recipients(self, backend):
        transport = backend.return_value.__enter__.return_value
        transport.send_messages.return_value = 1
        rendered = render_digest(digest_context())
        self.assertEqual(send_digest_email(self.config, 'one@example.com', rendered), (True, ''))
        self.assertTrue(backend.call_args.kwargs['use_tls'])
        self.assertFalse(backend.call_args.kwargs['use_ssl'])
        message = transport.send_messages.call_args.args[0][0]
        self.assertEqual(message.to, ['one@example.com'])
        self.assertEqual(message.alternatives[0].mimetype, 'text/html')
        self.assertNotIn('two@example.com', message.message().as_string())
        self.config.smtp_security = 'SSL'
        self.config.smtp_port = 465
        send_digest_email(self.config, 'one@example.com', rendered)
        self.assertTrue(backend.call_args.kwargs['use_ssl'])
        self.assertFalse(backend.call_args.kwargs['use_tls'])

    @patch('apps.core.email_digest.EmailBackend')
    def test_smtp_error_is_classified_without_leaking_credentials(self, backend):
        backend.return_value.__enter__.side_effect = smtplib.SMTPAuthenticationError(535, b'smtp-test-secret')
        success, code = send_digest_email(self.config, 'one@example.com', render_digest(digest_context()))
        self.assertFalse(success)
        self.assertEqual(code, 'AUTH')


class PersonalEmailDigestTests(EmailDigestFixture, TestCase):
    def setUp(self):
        super().setUp()
        self.config.email_digest_personal_enabled = True
        self.config.email_digest_recipients = ''
        self.config.save()
        self.user.email = 'requester@example.com'
        self.user.save()
        self.accounting = User.objects.create_user('accounting', email='manager@example.com')
        self.accountant = User.objects.create_user('accountant', email='payer@example.com')
        self.cfo = User.objects.create_user('cfo', email='cfo@example.com')
        self.other = User.objects.create_user('other', email='other@example.com')

    @patch('apps.core.email_digest.send_digest_email', return_value=(True, ''))
    def test_each_owner_receives_only_their_pending_work_once(self, send):
        self.claim(document_number='HEAD-ONLY')
        self.claim(ClaimRequest.Status.PENDING_CLEARANCE, document_number='REQUESTER-ONLY')
        self.claim(ClaimRequest.Status.DRAFT, document_number='OTHER-ONLY', requester=self.other)
        self.assertEqual(run_daily_digest(), 'SUCCESS')
        self.assertEqual(send.call_count, 3)
        expected = {'admin@example.com': 'HEAD-ONLY', 'requester@example.com': 'REQUESTER-ONLY', 'other@example.com': 'OTHER-ONLY'}
        for call in send.call_args_list:
            email, rendered = call.args[1:]
            self.assertIn('งานค้างของคุณ', rendered[0])
            self.assertIn(expected[email], rendered[1])
            for number in set(expected.values()) - {expected[email]}:
                self.assertNotIn(number, rendered[1] + rendered[2])
        self.assertEqual(run_daily_digest(), 'ALREADY_SENT')
        self.assertEqual(send.call_count, 3)

    def test_task_routing_covers_current_accounting_cfo_payment_and_requester_stages(self):
        from apps.claims.pending_work import pending_recipients
        from django.utils import timezone
        claim = self.claim(accounting_manager=self.accounting, accountant=self.accountant,
                           cfo=self.cfo, executive=self.other, daily_requested_total=Decimal('6000'))
        cases = [
            (ClaimRequest.Status.DRAFT, self.user, False),
            (ClaimRequest.Status.RETURNED, self.user, False),
            (ClaimRequest.Status.PENDING_SUPERVISOR, self.admin, False),
            (ClaimRequest.Status.PENDING_EXECUTIVE, self.other, False),
            (ClaimRequest.Status.PENDING_ACCOUNTING, self.accounting, False),
            (ClaimRequest.Status.PENDING_ACCOUNTING, self.cfo, True),
            (ClaimRequest.Status.PENDING_PAYMENT, self.accountant, True),
            (ClaimRequest.Status.PAID, self.user, True),
            (ClaimRequest.Status.PENDING_CLEARANCE, self.user, True),
            (ClaimRequest.Status.PENDING_ACCOUNTANT_REVIEW, self.accountant, True),
        ]
        for status, expected, accounting_done in cases:
            with self.subTest(status=status, accounting_done=accounting_done):
                claim.status = status
                claim.accounting_approved_at = timezone.now() if accounting_done else None
                self.assertEqual([owner.pk for owner, _ in pending_recipients(claim)], [expected.pk])
        claim.status = ClaimRequest.Status.PENDING_EXCESS_APPROVAL
        claim.actual_total = Decimal('7000')
        claim.excess_cfo_required = True
        self.assertEqual([owner.pk for owner, _ in pending_recipients(claim)], [self.accounting.pk])
        claim.excess_accounting_approved_at = timezone.now()
        self.assertEqual([owner.pk for owner, _ in pending_recipients(claim)], [self.cfo.pk])

    @patch('apps.core.email_digest.send_digest_email', return_value=(True, ''))
    def test_multiple_budget_owners_receive_only_unapproved_assignments_and_scoped_amount(self, send):
        from django.utils import timezone
        claim = self.claim(ClaimRequest.Status.PENDING_BUDGET_APPROVAL, document_number='BUDGET-ONLY')
        claim.budget_approvals.create(department='HR', approver=self.accounting)
        claim.budget_approvals.create(department='IT', approver=self.other)
        claim.budget_approvals.create(department='AC', approver=self.admin, approved_at=timezone.now())
        claim.items.create(description='HR', department='HR', budget_approver=self.accounting, requested_amount=Decimal('200'))
        claim.items.create(description='IT', department='IT', budget_approver=self.other, requested_amount=Decimal('1800'))
        self.assertEqual(run_daily_digest(), 'SUCCESS')
        messages = {call.args[1]: call.args[2][1] for call in send.call_args_list}
        self.assertEqual(set(messages), {'manager@example.com', 'other@example.com'})
        self.assertIn('200.00 บาท', messages['manager@example.com'])
        self.assertNotIn('1,800.00 บาท', messages['manager@example.com'])
        self.assertIn('1,800.00 บาท', messages['other@example.com'])

    @patch('apps.core.email_digest.send_digest_email', return_value=(True, ''))
    def test_cfo_not_notified_for_approval_before_accounting_manager(self, send):
        self.claim(ClaimRequest.Status.PENDING_ACCOUNTING, document_number='HIGH-AMOUNT',
                   accounting_manager=self.accounting, cfo=self.cfo, daily_requested_total=Decimal('6000'))
        self.assertEqual(run_daily_digest(), 'SUCCESS')
        send.assert_called_once()
        self.assertEqual(send.call_args.args[1], 'manager@example.com')

    @patch('apps.core.email_digest.send_digest_email', return_value=(True, ''))
    def test_cfo_acknowledgement_has_its_own_task_label_including_after_completion(self, send):
        from django.utils import timezone
        self.claim(ClaimRequest.Status.PENDING_PAYMENT, document_number='READY-TO-PAY',
                   accountant=self.accountant, cfo=self.cfo, accounting_approved_at=timezone.now())
        self.claim(ClaimRequest.Status.COMPLETED, document_number='ACK-STILL-DUE',
                   cfo=self.cfo, accounting_approved_at=timezone.now())
        self.assertEqual(run_daily_digest(), 'SUCCESS')
        messages = {call.args[1]: call.args[2][1] for call in send.call_args_list}
        self.assertEqual(set(messages), {'payer@example.com', 'cfo@example.com'})
        self.assertIn('รอ CFO รับทราบคำขอ', messages['cfo@example.com'])
        self.assertIn('ACK-STILL-DUE', messages['cfo@example.com'])
        self.assertNotIn('รอจ่ายเงิน', messages['cfo@example.com'])
        self.assertNotIn('ACK-STILL-DUE', messages['payer@example.com'])

    @patch('apps.core.email_digest.send_digest_email', return_value=(True, ''))
    def test_missing_email_is_visible_and_can_be_fixed_without_resending_others(self, send):
        self.user.email = ''
        self.user.save()
        self.claim(ClaimRequest.Status.PENDING_CLEARANCE, document_number='MISSING-MAIL')
        self.claim(document_number='HEAD-VALID')
        self.assertEqual(run_daily_digest(), 'PARTIAL')
        run = EmailDigestRun.objects.get()
        self.assertEqual(run.failed_count, 0)
        self.assertEqual(run.missing_email_users[0]['id'], self.user.pk)
        page = self.client.get(reverse('email_settings'))
        self.assertContains(page, 'ยังไม่มีอีเมลในโปรไฟล์')
        self.assertContains(page, reverse('user_edit', args=[self.user.pk]))
        self.user.email = 'fixed@example.com'
        self.user.save()
        send.reset_mock()
        self.assertEqual(run_daily_digest(), 'SUCCESS')
        send.assert_called_once()
        self.assertEqual(send.call_args.args[1], 'fixed@example.com')
        self.assertEqual(EmailDigestRun.objects.get().missing_email_users, [])

    @patch('apps.core.email_digest.send_digest_email', return_value=(True, ''))
    def test_no_work_closed_work_or_inactive_account_does_not_receive_personal_email(self, send):
        self.claim(ClaimRequest.Status.COMPLETED)
        self.claim(ClaimRequest.Status.REJECTED)
        self.claim(ClaimRequest.Status.CANCELLED)
        self.other.is_active = False
        self.other.save()
        self.claim(ClaimRequest.Status.DRAFT, requester=self.other)
        self.assertEqual(run_daily_digest(), 'SUCCESS')
        send.assert_not_called()
        self.assertEqual(EmailDigestRun.objects.get().missing_email_users, [])

    @patch('apps.core.email_digest.send_digest_email')
    def test_invalid_profile_email_is_skipped_without_falling_back_to_a_summary_recipient(self, send):
        self.user.email = 'bad@example.com, stranger@example.com'
        self.user.save()
        self.claim(ClaimRequest.Status.RETURNED)
        self.assertEqual(run_daily_digest(), 'FAILED')
        send.assert_not_called()
        self.assertEqual(EmailDigestRun.objects.get().missing_email_users[0]['reason'], 'อีเมลไม่ถูกต้อง')

    @patch('apps.core.email_digest.send_digest_email', return_value=(True, ''))
    def test_optional_overview_and_personal_mailbox_do_not_overwrite_each_other(self, send):
        self.config.email_digest_recipients = self.admin.email
        self.config.save()
        self.claim(document_number='ADMIN-TASK')
        self.claim(ClaimRequest.Status.DRAFT, document_number='OTHER-TASK', requester=self.other)
        self.assertEqual(run_daily_digest(), 'SUCCESS')
        admin_messages = [call.args[2] for call in send.call_args_list if call.args[1] == self.admin.email]
        self.assertEqual(len(admin_messages), 2)
        summary = next(mail for mail in admin_messages if 'สรุปงานค้าง' in mail[0])
        personal = next(mail for mail in admin_messages if 'งานค้างของคุณ' in mail[0])
        self.assertIn('OTHER-TASK', summary[1])
        self.assertNotIn('OTHER-TASK', personal[1])
        self.assertEqual(EmailDigestRun.objects.get().deliveries.filter(email=self.admin.email).count(), 2)

    @patch('apps.core.email_digest.send_digest_email', side_effect=[(True, ''), (False, 'CONNECTION')])
    def test_shared_profile_mailbox_keeps_user_scopes_and_retries_only_failed_delivery(self, send):
        self.other.email = self.user.email
        self.other.save()
        self.claim(ClaimRequest.Status.DRAFT, document_number='FIRST-PERSON')
        self.claim(ClaimRequest.Status.DRAFT, document_number='SECOND-PERSON', requester=self.other)
        self.assertEqual(run_daily_digest(), 'PARTIAL')
        send.reset_mock(side_effect=True)
        send.return_value = (True, '')
        self.assertEqual(run_daily_digest(), 'SUCCESS')
        send.assert_called_once()
        self.assertIn('SECOND-PERSON', send.call_args.args[2][1])
        self.assertNotIn('FIRST-PERSON', send.call_args.args[2][1])

    def test_summary_recipients_optional_only_when_personal_enabled(self):
        form = EmailSettingsForm(self.settings_data(), instance=self.config)
        self.assertTrue(form.is_valid(), form.errors)
        form = EmailSettingsForm(self.settings_data(email_digest_personal_enabled=False), instance=self.config)
        self.assertFalse(form.is_valid())
        self.assertIn('email_digest_recipients', form.errors)

    @patch('apps.core.email_digest.send_digest_email', side_effect=[(True, ''), (False, 'CONNECTION')])
    def test_profile_email_change_does_not_resend_an_already_delivered_personal_digest(self, send):
        self.claim(ClaimRequest.Status.DRAFT, document_number='DELIVERED')
        self.claim(ClaimRequest.Status.DRAFT, document_number='NEEDS-RETRY', requester=self.other)
        self.assertEqual(run_daily_digest(), 'PARTIAL')
        self.user.email = 'changed@example.com'
        self.user.save()
        send.reset_mock(side_effect=True)
        send.return_value = (True, '')
        self.assertEqual(run_daily_digest(), 'SUCCESS')
        send.assert_called_once()
        self.assertEqual(send.call_args.args[1], 'other@example.com')

    @patch('apps.core.email_views.send_digest_email', return_value=(True, ''))
    def test_personal_preview_and_test_use_selected_user_without_other_peoples_work(self, send):
        self.claim(document_number='HEAD-PRIVATE')
        self.claim(ClaimRequest.Status.RETURNED, document_number='MY-TASK')
        response = self.client.get(reverse('email_preview'), {'user': self.user.pk})
        self.assertContains(response, 'MY-TASK')
        self.assertNotContains(response, 'HEAD-PRIVATE')
        self.client.post(reverse('email_test'), {'user': self.user.pk, 'test_email': 'tester@example.com'})
        send.assert_called_once()
        self.assertEqual(send.call_args.args[1], 'tester@example.com')
        self.assertIn('MY-TASK', send.call_args.args[2][1])
        self.assertNotIn('HEAD-PRIVATE', send.call_args.args[2][1])
        self.assertFalse(EmailDigestRun.objects.exists())
        self.assertEqual(self.client.get(reverse('email_preview'), {'user': 'not-an-id'}).status_code, 404)
