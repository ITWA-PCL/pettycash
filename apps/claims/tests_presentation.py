from datetime import date, datetime, timezone as dt_timezone
from unittest.mock import patch

from django.contrib.auth.models import Group
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from apps.accounts.models import User
from apps.accounts.roles import SUPERVISOR_APPROVER
from apps.claims.forms import ClaimRequestForm
from apps.claims.models import ClaimApproval, ClaimRequest
from apps.core.dates import display_date, parse_user_date
from apps.core.models import AdminAuditLog, Notification, SystemSettings


class DayFirstDateTests(SimpleTestCase):
    def test_date_input_is_day_first_and_legacy_urls_keep_the_same_date(self):
        for value in ('09/12/2026', '09122026', '2026-12-09', date(2026, 12, 9)):
            self.assertEqual(parse_user_date(value), date(2026, 12, 9))
            self.assertEqual(display_date(value), '09/12/2026')
        self.assertEqual(parse_user_date('01/02/2026'), date(2026, 2, 1))
        self.assertEqual(parse_user_date('29/02/2028'), date(2028, 2, 29))

    def test_invalid_calendar_days_are_never_reinterpreted_as_us_dates(self):
        for value in ('31/02/2026', '29/02/2026', '12/31/2026', '09/13/2026', '9/12/26', 'bad', None, ''):
            self.assertIsNone(parse_user_date(value))
            self.assertEqual(display_date(value), '')


@override_settings(TELEGRAM_BOT_TOKEN='')
class ClaimPresentationTests(TestCase):
    def setUp(self):
        self.config, _ = SystemSettings.objects.get_or_create(pk=1)
        self.config.require_signature_on_first_login = False
        self.config.telegram_enabled = False
        self.config.save()
        self.requester = User.objects.create_user('presentation-requester', password='InitialPass12@', first_name='ผู้ขอ', position_level=User.PositionLevel.EMPLOYEE)
        self.supervisor = User.objects.create_user('presentation-supervisor', password='InitialPass12@', first_name='หัวหน้าทดสอบ', position_level=User.PositionLevel.MANAGER)
        self.supervisor.groups.add(Group.objects.get(name=SUPERVISOR_APPROVER))
        self.accounting = User.objects.create_user('presentation-accounting', password='InitialPass12@', first_name='บัญชีทดสอบ', position_level=User.PositionLevel.MANAGER)
        self.cfo = User.objects.create_user('presentation-cfo', password='InitialPass12@', first_name='ผู้บริหารทดสอบ', position_level=User.PositionLevel.EXECUTIVE)
        self.claim = ClaimRequest.objects.create(requester=self.requester, supervisor=self.supervisor,
            accounting_manager=self.accounting, accountant=self.accounting, cfo=self.cfo,
            request_date=date(2026, 12, 9), purpose='ทดสอบหน้าจอ', status=ClaimRequest.Status.PENDING_SUPERVISOR)
        self.client.force_login(self.requester)

    def test_detail_shows_created_position_level_for_each_person(self):
        response = self.client.get(reverse('claim_detail', args=[self.claim.pk]))
        for text in ('ผู้ขอ (พนักงาน)', 'หัวหน้าทดสอบ (ผู้จัดการ)', 'บัญชีทดสอบ (ผู้จัดการ)', 'ผู้บริหารทดสอบ (ผู้บริหาร)'):
            self.assertContains(response, text)
        self.assertNotContains(response, '(Manager)')

    def test_approver_dropdown_includes_the_position_without_changing_eligibility(self):
        form = ClaimRequestForm(requester=self.requester)
        html = str(form['supervisor'])
        self.assertIn('หัวหน้าทดสอบ (ผู้จัดการ)', html)
        self.assertNotIn('presentation-requester', html)
        self.assertNotIn('ผู้บริหารทดสอบ', html)
        self.supervisor.first_name = ''
        self.assertEqual(self.supervisor.name_with_position, 'presentation-supervisor (ผู้จัดการ)')

    def test_operation_history_is_newest_first_and_deterministic_when_times_match(self):
        records = [ClaimApproval.objects.create(claim_request=self.claim, actor=self.supervisor,
            action=ClaimApproval.Action.APPROVED, status_before='PENDING_SUPERVISOR', status_after='PENDING_ACCOUNTING',
            comment=comment) for comment in ('old-action-marker', 'middle-action-marker', 'latest-action-marker')]
        stamp = datetime(2026, 12, 9, 3, 4, tzinfo=dt_timezone.utc)
        ClaimApproval.objects.filter(pk__in=[record.pk for record in records]).update(created_at=stamp)
        response = self.client.get(reverse('claim_detail', args=[self.claim.pk]))
        history = response.context['claim'].display_history
        self.assertEqual([record.pk for record in history], [record.pk for record in records[::-1]])
        html = response.content.decode()
        self.assertLess(html.index('latest-action-marker'), html.index('middle-action-marker'))
        self.assertLess(html.index('middle-action-marker'), html.index('old-action-marker'))
        self.assertContains(response, '09/12/2026 10:04')
        # Business code still uses the original chronological model ordering.
        self.assertEqual(ClaimApproval._meta.ordering, ('created_at',))

    def test_claim_filters_accept_day_first_and_keep_iso_bookmarks(self):
        other = ClaimRequest.objects.create(requester=self.requester, request_date=date(2026, 9, 12), purpose='different-date')
        for value in ('09/12/2026', '2026-12-09'):
            response = self.client.get(reverse('claim_list'), {'date_from': value, 'date_to': value})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.context['date_from'], '09/12/2026')
            claims = response.context['claims']
            self.assertIn(self.claim, claims)
            self.assertNotIn(other, claims)
            self.assertNotContains(response, 'type="date"')
        self.assertEqual(self.client.get(reverse('claim_list'), {'date_from': '31/02/2026'}).status_code, 200)

    def test_approval_queue_accepts_day_first_filters(self):
        self.client.force_login(self.supervisor)
        response = self.client.get(reverse('approval_queue'), {'date_from': '09/12/2026', 'date_to': '09/12/2026'})
        self.assertEqual(response.status_code, 200)
        self.assertIn(self.claim, response.context['claims'])
        self.assertEqual(response.context['date_from'], '09/12/2026')

    def test_monitor_and_audit_dates_are_day_first(self):
        admin = User.objects.create_superuser('presentation-admin', password='InitialPass12@')
        self.client.force_login(admin)
        audit = AdminAuditLog.objects.create(actor=admin, action='LOGIN_LOCAL', target=admin.username)
        AdminAuditLog.objects.filter(pk=audit.pk).update(created_at=datetime(2026, 12, 9, 3, 4, tzinfo=dt_timezone.utc))
        monitor = self.client.get(reverse('system_overview'), {'date_from': '01/12/2026', 'date_to': '09/12/2026'})
        self.assertEqual(monitor.status_code, 200)
        self.assertEqual(monitor.context['date_from'], '01/12/2026')
        self.assertNotContains(monitor, 'type="date"')
        audit_page = self.client.get(reverse('admin_operations'), {'audit_date_from': '09/12/2026', 'audit_date_to': '09/12/2026'})
        self.assertEqual(audit_page.status_code, 200)
        self.assertIn(audit, audit_page.context['audit_logs'])
        self.assertEqual(audit_page.context['audit_date_from'], '09/12/2026')

    def test_notification_and_line_dates_use_gregorian_year(self):
        from apps.core.telegram import build_telegram_text
        from apps.core.line import notification_messages
        stamp = datetime(2026, 12, 9, 10, 4, tzinfo=dt_timezone.utc)
        with patch('apps.core.telegram.timezone.localtime', return_value=stamp):
            self.assertIn('09/12/2026', build_telegram_text('ทดสอบ', 'ข้อความ'))
            self.assertNotIn('2569', build_telegram_text('ทดสอบ', 'ข้อความ'))
        with patch('apps.core.line.timezone.localtime', return_value=stamp):
            body = notification_messages('ทดสอบ', 'ข้อความ', [])[0]['contents']['body']['contents'][-1]['text']
            self.assertIn('09/12/2026', body)
            self.assertNotIn('2569', body)
        notice = Notification.objects.create(recipient=self.requester, title='test', message='test')
        Notification.objects.filter(pk=notice.pk).update(created_at=stamp)
        response = self.client.get(reverse('notification_feed'))
        self.assertTrue(any('09/12/2026' in row['created_at'] for row in response.json()['notifications']))
