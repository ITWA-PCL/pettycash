import base64
import hashlib
import hmac
import json
from datetime import date
from decimal import Decimal
from unittest.mock import Mock, patch

import requests
from django.contrib.auth.models import Group
from django.db import connection
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.accounts.forms import UserManagementForm
from apps.accounts.models import User
from apps.accounts.roles import SUPERVISOR_APPROVER
from apps.core import line
from apps.core.forms import SystemSettingsForm
from apps.core.models import AdminAuditLog, SystemSettings, LineContact
from .models import ClaimApproval, ClaimRequest, LineApprovalPrompt, LineWebhookReceipt
from .views import notify, telegram_action_keyboard


@override_settings(TELEGRAM_BOT_TOKEN='')
class LineApprovalTests(TestCase):
    def setUp(self):
        self.config, _ = SystemSettings.objects.get_or_create(pk=1)
        self.config.line_enabled = True
        self.config.line_channel_secret = 'test-channel-secret'
        self.config.line_channel_access_token = 'test-channel-token'
        self.config.public_base_url = 'https://pettycash.example'
        self.config.telegram_enabled = False
        self.config.require_signature_on_first_login = False
        self.config.save()
        self.post = self.enterContext(patch('apps.core.line.requests.post', return_value=Mock(status_code=200)))
        self.get = self.enterContext(patch('apps.core.line.requests.get', return_value=Mock(status_code=200)))
        self.get.return_value.json.return_value = {'displayName': 'ชื่อ LINE ทดสอบ'}
        self.requester = User.objects.create_user('executive-requester', password='InitialPass12@', position_level=User.PositionLevel.EXECUTIVE)
        self.ceo = User.objects.create_user('ceo', password='InitialPass12@', notification_channel='LINE', line_user_id='U' + '1' * 32)
        self.ceo.groups.add(Group.objects.get(name=SUPERVISOR_APPROVER))
        self.accounting = User.objects.create_user('manager', password='InitialPass12@')
        self.cfo = User.objects.create_user('cfo', password='InitialPass12@', notification_channel='LINE', line_user_id='U' + '2' * 32)
        self.claim = ClaimRequest.objects.create(requester=self.requester, supervisor=self.ceo,
            accounting_manager=self.accounting, cfo=self.cfo, document_number='HO-69120001',
            request_date=date(2026, 12, 3), purpose='ค่าใช้จ่ายทดสอบ', requested_total=Decimal('6000'),
            status=ClaimRequest.Status.PENDING_SUPERVISOR, daily_requested_total=Decimal('6000'))
        self.sequence = 0

    def callback_data(self, actor=None):
        actor = actor or self.ceo
        keyboard = telegram_action_keyboard(self.claim, actor)
        return line.line_actions(self.claim, actor, keyboard, f'/claims/{self.claim.pk}/')[0]['data']

    def event(self, data, identity=None, event_id=None):
        self.sequence += 1
        return {'type': 'postback', 'webhookEventId': event_id or f'event-{self.sequence}',
            'replyToken': f'reply-{self.sequence}', 'source': {'type': 'user', 'userId': identity or self.ceo.line_user_id},
            'postback': {'data': data}}

    def deliver(self, events, signature=None):
        body = json.dumps({'events': events}, ensure_ascii=False).encode()
        signed = base64.b64encode(hmac.new(b'test-channel-secret', body, hashlib.sha256).digest()).decode()
        return self.client.post(reverse('line_webhook'), body, content_type='application/json', HTTP_X_LINE_SIGNATURE=signature or signed)

    def assert_status(self, status):
        self.claim.refresh_from_db()
        self.assertEqual(self.claim.status, status)

    def test_line_selected_routes_short_summary_and_three_buttons_without_telegram_dm(self):
        with patch('apps.claims.views.send_telegram_notification') as telegram:
            notify(self.ceo, 'รออนุมัติ', 'รอคุณพิจารณา', self.claim)
        telegram.assert_not_called()
        payload = self.post.call_args.kwargs['json']
        self.assertEqual(payload['to'], self.ceo.line_user_id)
        message = payload['messages'][0]
        self.assertEqual(message['type'], 'flex')
        self.assertIn('6,000.00', json.dumps(message, ensure_ascii=False))
        self.assertIn('ค่าใช้จ่ายทดสอบ', json.dumps(message, ensure_ascii=False))
        actions = [button['action'] for button in message['contents']['footer']['contents']]
        self.assertEqual(len([a for a in actions if a['type'] == 'postback']), 3)
        self.assertIn('ส่งคำสั่งอนุมัติ', actions[0]['displayText'])
        self.assertIn(self.claim.document_number, actions[0]['displayText'])
        self.assertEqual(len(actions), 3)
        self.assertTrue(all(action['type'] == 'postback' for action in actions))
        self.assertNotIn('เปิดรายละเอียดคำขอ', json.dumps(message, ensure_ascii=False))

    def test_compact_line_keeps_decision_details_and_group_keeps_full_summary(self):
        self.claim.requested_total = self.claim.daily_requested_total = Decimal('2000')
        self.claim.expense_month = date(2026, 12, 1)
        self.claim.save()
        self.claim.items.create(description='ค่าเดินทาง', requested_amount=Decimal('2000'),
                                budget='งบเดินทาง', department='IT')
        with patch('apps.claims.views.send_telegram_group_notification') as group:
            notify(self.ceo, 'รออนุมัติ', 'คำขอรอขั้นตอนของคุณ', self.claim)
        encoded = json.dumps(self.post.call_args.kwargs['json'], ensure_ascii=False)
        for value in ('WA Petty Cash', '2,000.00', 'มีคำขอรอดำเนินการ', 'ขออนุมัติจาก:', self.requester.name_with_position):
            self.assertIn(value, encoded)
        for value in ('สถานที่:', 'สถานะ:', '| Budget', 'ยอดสะสมใช้อนุมัติ', 'คำขอรอขั้นตอนของคุณ', 'ธันวาคม 2569', 'รายการ:'):
            self.assertNotIn(value, encoded)
        original = group.call_args.args[1]
        self.assertIn('สถานที่:', original)
        self.assertIn('| Budget งบเดินทาง', original)
        self.assertIn('ยอดสะสมใช้อนุมัติ รวมคำขอนี้: 2,000.00', original)

    def test_short_line_does_not_change_exposure_details_in_telegram_or_database(self):
        self.claim.requested_total = Decimal('2000')
        self.claim.approval_exposure_details = [
            {'id': 999, 'document': 'HO-69110009', 'amount': '4000',
             'date': '2026-11-30', 'basis': 'ค้างจ่าย'},
            {'id': self.claim.pk, 'document': self.claim.document_number, 'own': True,
             'amount': '2000', 'date': '2026-12-03', 'basis': 'ยอดขอ'},
        ]
        self.claim.save()
        with patch('apps.claims.views.send_telegram_group_notification') as group:
            notify(self.ceo, 'รออนุมัติ', 'คำขอรอคุณ', self.claim)
        encoded = json.dumps(self.post.call_args.kwargs['json'], ensure_ascii=False)
        self.assertIn('2,000.00', encoded)
        self.assertNotIn('HO-69110009', encoded)
        for value in ('HO-69110009', '4,000.00', '6,000.00', 'เกินเกณฑ์ 5,000.00'):
            self.assertIn(value, group.call_args.args[1])
        self.claim.refresh_from_db()
        self.assertEqual(self.claim.daily_requested_total, Decimal('6000'))
        self.assertEqual(self.claim.approval_exposure_details[0]['amount'], '4000')

    def test_compact_line_budget_owner_only_sees_assigned_lines(self):
        self.claim.status = ClaimRequest.Status.PENDING_BUDGET_APPROVAL
        self.claim.save()
        self.claim.budget_approvals.create(department='HR', approver=self.ceo)
        self.claim.items.create(description='ของฝ่าย HR', department='HR', budget_approver=self.ceo,
                                requested_amount=Decimal('200'))
        self.claim.items.create(description='ของฝ่าย IT', department='IT',
                                requested_amount=Decimal('5800'))
        notify(self.ceo, 'รออนุมัติ Budget', 'ข้อความ', self.claim)
        encoded = json.dumps(self.post.call_args.kwargs['json'], ensure_ascii=False)
        self.assertIn('200.00', encoded)
        self.assertIn('ยอดขออนุมัติ Budget (แผนก HR)', encoded)
        self.assertNotIn('ของฝ่าย IT', encoded)
        self.assertNotIn('6,000.00', encoded)

    def test_compact_line_completion_keeps_actual_and_refund(self):
        self.claim.request_type = ClaimRequest.RequestType.ADVANCE
        self.claim.status = ClaimRequest.Status.COMPLETED
        self.claim.requested_total = Decimal('100')
        self.claim.actual_total = Decimal('80')
        self.claim.save()
        self.claim.items.create(description='ค่าของ', requested_amount=Decimal('100'), actual_amount=Decimal('80'))
        notify(self.ceo, 'เสร็จสิ้น', 'ปิดรายการแล้ว', self.claim)
        encoded = json.dumps(self.post.call_args.kwargs['json'], ensure_ascii=False)
        for value in ('ยอดใช้จริงรวม: 80.00', 'รับเงินแล้ว: 100.00', 'คืนเงินแล้ว: 20.00', 'ค่าของ: 80.00'):
            self.assertIn(value, encoded)

    def test_line_card_matches_requested_fields_and_job_title(self):
        self.requester.first_name = 'ภาทินันท์'
        self.requester.last_name = 'ตันติวาสิน'
        self.requester.job_title = 'COO'
        self.requester.save()
        notify(self.ceo, 'รออนุมัติ', 'ข้อความเดิม', self.claim)
        card = self.post.call_args.kwargs['json']['messages'][0]
        blocks = card['contents']['body']['contents']
        self.assertEqual(blocks[0]['text'], 'WA Petty Cash')
        self.assertRegex(blocks[1]['text'], r'^\d{2}/\d{2}/\d{4} เวลา \d{2}:\d{2} น\.$')
        self.assertEqual(blocks[2]['text'], 'มีคำขอรอดำเนินการ')
        self.assertEqual(blocks[3]['text'].splitlines(), [
            'ขออนุมัติจาก: คุณภาทินันท์ ตันติวาสิน (COO)',
            f'เลขที่ขอ: {self.claim.document_number}',
            f'วัตถุประสงค์: {self.claim.purpose}',
            'ยอดขอเบิก: 6,000.00 บาท',
            f'ประเภท: {self.claim.get_request_type_display()}',
        ])

    def test_profile_job_title_is_optional_and_does_not_grant_approval_role(self):
        from apps.accounts.forms import ProfileDetailsForm
        original_level = self.requester.position_level
        original_roles = list(self.requester.groups.values_list('pk', flat=True))
        form = ProfileDetailsForm({'first_name': 'ชื่อ', 'last_name': 'ทดสอบ', 'job_title': 'COO'}, instance=self.requester)
        self.assertTrue(form.is_valid(), form.errors)
        form.save()
        self.requester.refresh_from_db()
        self.assertEqual(self.requester.job_title, 'COO')
        self.assertEqual(self.requester.position_level, original_level)
        self.assertEqual(list(self.requester.groups.values_list('pk', flat=True)), original_roles)
        self.assertIn('job_title', UserManagementForm().fields)
        self.assertFalse(ProfileDetailsForm().fields['job_title'].required)

    def test_approval_advances_only_to_accounting_and_records_ceo(self):
        response = self.deliver([self.event(self.callback_data())])
        self.assertEqual(response.status_code, 200)
        self.assert_status(ClaimRequest.Status.PENDING_ACCOUNTING)
        self.assertIsNone(self.claim.accounting_approved_at)
        self.assertIsNone(self.claim.cfo_approved_at)
        self.assertTrue(ClaimApproval.objects.filter(actor=self.ceo, action=ClaimApproval.Action.APPROVED).exists())
        self.assertTrue(AdminAuditLog.objects.filter(actor=self.ceo, action='LINE_ACTION').exists())
        calls = self.post.call_args_list
        self.assertTrue(any(call.args[0].endswith('/chat/loading/start') for call in calls))
        message = calls[-1].kwargs['json']['messages'][0]
        self.assertEqual(message['type'], 'flex')
        encoded = json.dumps(message, ensure_ascii=False)
        for value in (self.claim.document_number, 'WA Petty Cash', 'ได้ทำการอนุมัติเรียบร้อยแล้ว'):
            self.assertIn(value, encoded)
        self.assertNotIn('postback', encoded)
        self.assertNotIn('footer', message['contents'])
        self.assertNotIn('ผู้ดำเนินการ:', encoded)
        self.assertNotIn('สถานะปัจจุบัน:', encoded)

    def test_loading_failure_does_not_prevent_approval_or_confirmation(self):
        def response(url, **kwargs):
            if url.endswith('/chat/loading/start'):
                raise requests.Timeout('loading unavailable')
            return Mock(status_code=200)
        self.post.side_effect = response
        self.deliver([self.event(self.callback_data())])
        self.assert_status(ClaimRequest.Status.PENDING_ACCOUNTING)
        self.assertTrue(self.post.call_args.args[0].endswith('/message/reply'))
        self.assertEqual(self.post.call_args.kwargs['json']['messages'][0]['type'], 'flex')

    def test_loading_accepts_line_202_and_uses_short_timeout(self):
        self.post.return_value.status_code = 202
        self.assertTrue(line.show_loading(self.ceo.line_user_id))
        self.assertEqual(self.post.call_args.kwargs['timeout'], 2)
        self.assertEqual(self.post.call_args.kwargs['json']['loadingSeconds'], 20)
        self.post.reset_mock()
        self.assertFalse(line.show_loading('not-a-line-user'))
        self.post.assert_not_called()

    def test_interactive_demo_replies_in_chat_without_a_real_claim_or_website_button(self):
        message = line.demo_message(self.ceo)
        action = message['contents']['footer']['contents'][0]['action']
        self.assertEqual(action['type'], 'postback')
        self.assertLessEqual(len(action['data']), 300)
        self.assertIn('กำลังทดสอบ', action['displayText'])
        self.deliver([self.event(action['data'])])
        self.assert_status(ClaimRequest.Status.PENDING_SUPERVISOR)
        self.assertEqual(ClaimRequest.objects.count(), 1)
        self.assertFalse(self.claim.approval_records.exists())
        result = self.post.call_args.kwargs['json']['messages'][0]
        self.assertIn('ทดสอบปุ่มสำเร็จ', json.dumps(result, ensure_ascii=False))
        self.assertNotIn('footer', result['contents'])
        self.assertTrue(AdminAuditLog.objects.filter(action='LINE_DEMO', actor=self.ceo).exists())

    def test_demo_is_bound_to_sender_and_runs_once(self):
        action = line.demo_message(self.ceo)['contents']['footer']['contents'][0]['action']['data']
        self.deliver([self.event(action, identity=self.cfo.line_user_id)])
        self.assertFalse(AdminAuditLog.objects.filter(action='LINE_DEMO').exists())
        self.deliver([self.event(action)])
        self.deliver([self.event(action)])
        self.assertEqual(AdminAuditLog.objects.filter(action='LINE_DEMO').count(), 1)
        self.assert_status(ClaimRequest.Status.PENDING_SUPERVISOR)

    def test_demo_invalid_or_expired_token_cannot_act(self):
        from django.core import signing
        action = line.demo_message(self.ceo)['contents']['footer']['contents'][0]['action']['data']
        self.deliver([self.event(action.replace('approve', 'invalid'))])
        with patch('apps.claims.line_webhook.signing.loads', side_effect=signing.SignatureExpired):
            self.deliver([self.event(action)])
        self.assertFalse(AdminAuditLog.objects.filter(action='LINE_DEMO').exists())
        self.assert_status(ClaimRequest.Status.PENDING_SUPERVISOR)

    def test_invalid_signature_cannot_modify_claim(self):
        response = self.deliver([self.event(self.callback_data())], 'forged-signature')
        self.assertEqual(response.status_code, 403)
        self.assert_status(ClaimRequest.Status.PENDING_SUPERVISOR)
        self.assertEqual(LineWebhookReceipt.objects.count(), 0)
        self.post.assert_not_called()

    def test_unicode_signature_is_rejected_without_server_error(self):
        self.assertEqual(self.deliver([], 'ไม่ใช่ลายเซ็น').status_code, 403)

    def test_webhook_verify_and_malformed_events(self):
        self.assertEqual(self.deliver([]).status_code, 200)
        self.assertEqual(self.deliver([None]).status_code, 400)
        self.assertEqual(self.deliver([{'type': 'message', 'webhookEventId': 'bad-text',
            'replyToken': 'reply', 'source': {'type': 'user', 'userId': self.ceo.line_user_id},
            'message': {'type': 'text', 'text': 123}}]).status_code, 200)
        self.post.assert_not_called()

    def test_other_line_user_cannot_press_forwarded_button(self):
        self.deliver([self.event(self.callback_data(), identity=self.cfo.line_user_id)])
        self.assert_status(ClaimRequest.Status.PENDING_SUPERVISOR)
        self.assertFalse(self.claim.approval_records.exists())

    def test_group_postback_is_ignored(self):
        event = self.event(self.callback_data())
        event['source']['type'] = 'group'
        self.deliver([event])
        self.assert_status(ClaimRequest.Status.PENDING_SUPERVISOR)
        self.post.assert_not_called()

    def test_inactive_or_changed_channel_user_cannot_act(self):
        data = self.callback_data()
        for changes in ({'is_active': False}, {'is_active': True, 'notification_channel': 'TELEGRAM'},
                        {'notification_channel': 'LINE', 'line_user_id': 'U' + '3' * 32}):
            User.objects.filter(pk=self.ceo.pk).update(**changes)
            self.deliver([self.event(data)])
            self.assert_status(ClaimRequest.Status.PENDING_SUPERVISOR)

    def test_duplicate_delivery_and_second_press_do_not_approve_twice(self):
        data = self.callback_data()
        event = self.event(data)
        self.deliver([event])
        self.deliver([event])
        self.deliver([self.event(data)])
        self.assert_status(ClaimRequest.Status.PENDING_ACCOUNTING)
        self.assertEqual(self.claim.approval_records.filter(action=ClaimApproval.Action.APPROVED).count(), 1)

    def test_previous_round_button_is_invalid_after_resubmission(self):
        data = self.callback_data()
        ClaimApproval.objects.create(claim_request=self.claim, actor=self.requester,
            action=ClaimApproval.Action.SUBMITTED, status_before='RETURNED', status_after=self.claim.status)
        self.deliver([self.event(data)])
        self.assert_status(ClaimRequest.Status.PENDING_SUPERVISOR)
        self.assertFalse(self.claim.approval_records.filter(action=ClaimApproval.Action.APPROVED).exists())

    def test_cfo_cannot_approve_before_accounting(self):
        self.claim.status = ClaimRequest.Status.PENDING_ACCOUNTING
        self.claim.save()
        data = self.callback_data(self.cfo)
        self.deliver([self.event(data, self.cfo.line_user_id)])
        self.assert_status(ClaimRequest.Status.PENDING_ACCOUNTING)
        self.assertIsNone(self.claim.cfo_approved_at)

    def test_web_approval_makes_line_button_stale(self):
        from .views import approve_claim_step
        data = self.callback_data()
        self.assertTrue(approve_claim_step(self.claim, self.ceo))
        self.deliver([self.event(data)])
        self.assert_status(ClaimRequest.Status.PENDING_ACCOUNTING)
        self.assertFalse(self.claim.approval_records.exists())

    def test_accounting_approval_then_cfo_line_approval_keeps_order(self):
        from .views import approve_claim_step
        self.claim.status = ClaimRequest.Status.PENDING_ACCOUNTING
        self.claim.save()
        self.assertTrue(approve_claim_step(self.claim, self.accounting))
        data = self.callback_data(self.cfo)
        self.deliver([self.event(data, self.cfo.line_user_id)])
        self.assert_status(ClaimRequest.Status.PENDING_PAYMENT)
        self.assertIsNotNone(self.claim.accounting_approved_at)
        self.assertIsNotNone(self.claim.cfo_approved_at)

    def test_daily_reminder_no_longer_pushes_line_messages(self):
        from django.core.management import call_command
        from io import StringIO
        call_command('send_daily_pending_reminders', stdout=StringIO())
        pushes = [call for call in self.post.call_args_list if call.args[0].endswith('/message/push')]
        self.assertEqual(pushes, [])

    def test_telegram_user_remains_on_existing_telegram_path(self):
        with patch('apps.claims.views.send_telegram_notification', return_value=True) as telegram:
            notify(self.accounting, 'title', 'message', self.claim)
        telegram.assert_called_once()
        self.post.assert_not_called()

    def test_return_menu_back_and_approval(self):
        data = self.callback_data()
        prefix = data.rsplit(':', 1)[0] + ':'
        self.deliver([self.event(prefix + 'return-menu')])
        self.assert_status(ClaimRequest.Status.PENDING_SUPERVISOR)
        message = self.post.call_args.kwargs['json']['messages'][0]
        self.assertIn('approval-menu', json.dumps(message))
        self.assertNotIn('uri', json.dumps(message))
        for reason in ('ข้อมูล/เอกสารไม่ครบ', 'ไม่เป็นไปตามงบประมาณ', 'ติดต่อฝ่ายบัญชี'):
            self.assertIn(reason, json.dumps(message, ensure_ascii=False))
        self.deliver([self.event(prefix + 'approval-menu')])
        self.assertIn('reject-menu', json.dumps(self.post.call_args.kwargs['json']))
        self.deliver([self.event(data)])
        self.assert_status(ClaimRequest.Status.PENDING_ACCOUNTING)

    def test_return_and_reject_store_selected_reason(self):
        for action, expected in (('return-incomplete', 'RETURNED'), ('reject-budget', 'REJECTED')):
            self.claim.status = ClaimRequest.Status.PENDING_SUPERVISOR
            self.claim.save()
            data = self.callback_data().rsplit(':', 1)[0] + ':' + action
            self.deliver([self.event(data)])
            self.assert_status(expected)
            self.assertTrue(self.claim.approval_records.last().comment)

    def test_requester_cannot_approve_own_claim(self):
        self.claim.requester = self.ceo
        self.claim.save()
        self.deliver([self.event(self.callback_data())])
        self.assert_status(ClaimRequest.Status.PENDING_SUPERVISOR)

    def test_get_user_id_returns_only_senders_id_and_does_not_bind_accounts(self):
        self.deliver([{'type': 'message', 'webhookEventId': 'own-id', 'replyToken': 'reply-id',
            'source': {'type': 'user', 'userId': self.ceo.line_user_id},
            'message': {'type': 'text', 'text': 'รหัสผู้ใช้'}}])
        self.assertIn(self.ceo.line_user_id, self.post.call_args.kwargs['json']['messages'][0]['text'])
        self.assertFalse(User.objects.filter(pk=self.requester.pk, line_user_id__isnull=False).exists())

    def test_unconfigured_or_disabled_does_not_send_or_accept_actions(self):
        self.config.line_enabled = False
        self.config.save()
        self.assertFalse(line.send_notification(self.ceo, 'title', 'message', self.claim, '/'))
        self.assertEqual(self.deliver([]).status_code, 503)
        self.post.assert_not_called()

    def test_long_message_keeps_all_lines_and_stays_within_api_batch_limit(self):
        message = 'รายละเอียดทดสอบ ' * 800
        self.assertTrue(line.send_notification(self.ceo, 'รออนุมัติ', message, self.claim, '/claims/1/', telegram_action_keyboard(self.claim, self.ceo)))
        texts = []
        for call in self.post.call_args_list:
            messages = call.kwargs['json']['messages']
            self.assertLessEqual(len(messages), 5)
            texts.extend(item['text'] for item in messages if item['type'] == 'text')
        self.assertIn(message, ''.join(texts))

    def test_transport_failure_and_quota_limit_are_safe(self):
        self.post.return_value.status_code = 429
        self.assertFalse(line.send_notification(self.ceo, 'title', 'message', self.claim, '/'))
        self.post.side_effect = requests.Timeout('do not log credentials')
        with self.assertLogs('apps.core.line', level='WARNING') as captured:
            self.assertFalse(line.send_notification(self.ceo, 'title', 'message', self.claim, '/'))
        self.assertNotIn(self.config.line_channel_access_token, ''.join(captured.output))
        self.assert_status(ClaimRequest.Status.PENDING_SUPERVISOR)

    def test_admin_only_test_message_and_csrf_protection(self):
        self.client.force_login(self.ceo)
        self.assertEqual(self.client.post(reverse('line_test_message'), {'line_user_id': self.ceo.line_user_id}).status_code, 403)
        self.post.assert_not_called()
        from django.test import Client
        admin = User.objects.create_superuser('lineadmin', password='InitialPass12@')
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(admin)
        self.assertEqual(csrf_client.post(reverse('line_test_message'), {'line_user_id': self.ceo.line_user_id}).status_code, 403)
        self.client.force_login(admin)
        self.assertEqual(self.client.post(reverse('line_test_message'), {'line_user_id': self.ceo.line_user_id}).status_code, 200)

    def test_user_form_validates_line_id_and_uniqueness(self):
        def form(identity):
            return UserManagementForm(data={'username': 'new-user', 'is_ad_auth': True,
                'notification_channel': 'LINE', 'line_user_id': identity, 'work_location': 'HQ'}, creating=True)
        self.assertIn('line_user_id', form('ceo-display-name').errors)
        self.assertIn('line_user_id', form(self.ceo.line_user_id).errors)
        self.assertIn('line_contact', form('').errors)
        self.assertNotIn('line_user_id', form('U' + '4' * 32).errors)

    def test_encrypted_settings_keep_blank_credentials_and_do_not_echo(self):
        form = SystemSettingsForm(instance=self.config)
        data = {name: form[name].value() for name in form.fields if form[name].value() is not None}
        data.update(line_channel_access_token='', line_channel_secret='')
        bound = SystemSettingsForm(data=data, instance=self.config)
        self.assertTrue(bound.is_valid(), bound.errors)
        bound.save()
        self.config.refresh_from_db()
        self.assertEqual(self.config.line_channel_access_token, 'test-channel-token')
        with connection.cursor() as cursor:
            cursor.execute('SELECT line_channel_access_token, line_channel_secret FROM core_systemsettings WHERE id = %s', [self.config.pk])
            for value in cursor.fetchone():
                self.assertTrue(value.startswith('encrypted:v1:'))
        admin = User.objects.create_superuser('line-admin', password='InitialPass12@')
        self.client.force_login(admin)
        response = self.client.get(reverse('system_settings'))
        self.assertContains(response, 'https://pettycash.example/line/webhook/')
        self.assertNotContains(response, 'test-channel-token')
        self.assertNotContains(response, 'test-channel-secret')

    def test_settings_cannot_enable_line_without_credentials(self):
        self.config.line_channel_access_token = ''
        self.config.line_channel_secret = ''
        self.config.save()
        form = SystemSettingsForm(instance=self.config)
        data = {name: form[name].value() for name in form.fields if form[name].value() is not None}
        data['line_enabled'] = True
        bound = SystemSettingsForm(data=data, instance=self.config)
        self.assertFalse(bound.is_valid())
        self.assertIn('line_channel_secret', bound.errors)

    def follow(self, identity, *, kind='follow', stamp=1000, event_id=None):
        self.sequence += 1
        return self.deliver([{'type': kind, 'timestamp': stamp,
            'webhookEventId': event_id or f'follow-{self.sequence}', 'replyToken': 'follow-reply',
            'source': {'type': 'user', 'userId': identity}}])

    def edit_data(self, user, **changes):
        form = UserManagementForm(instance=user)
        data = {name: form[name].value() for name in form.fields if form[name].value() is not None}
        data.update(changes)
        return data

    def test_add_friend_collects_name_without_assigning_user_or_request(self):
        identity = 'U' + '3' * 32
        before = User.objects.count()
        self.assertEqual(self.follow(identity).status_code, 200)
        contact = LineContact.objects.get(line_user_id=identity)
        self.assertEqual(contact.display_name, 'ชื่อ LINE ทดสอบ')
        self.assertTrue(contact.is_friend)
        self.assertEqual(User.objects.count(), before)
        self.assertFalse(User.objects.filter(line_user_id=identity).exists())
        self.assert_status(ClaimRequest.Status.PENDING_SUPERVISOR)
        self.assertEqual(self.post.call_args.args[0], line.API_BASE + '/message/reply')
        welcome = self.post.call_args.kwargs['json']['messages'][0]['text']
        self.assertIn('ไม่ต้องส่งรหัส', welcome)
        self.assertNotIn(identity, welcome)

    def test_multiple_followers_receive_no_claim_until_one_is_explicitly_bound(self):
        for identity in ('U' + '3' * 32, 'U' + '4' * 32):
            self.follow(identity)
        self.assertEqual(LineContact.objects.count(), 2)
        self.assertFalse(User.objects.filter(line_user_id__in=['U' + '3' * 32, 'U' + '4' * 32]).exists())
        contact = LineContact.objects.get(line_user_id='U' + '3' * 32)
        form = UserManagementForm(self.edit_data(self.ceo, line_contact=contact.pk, line_user_id=''), instance=self.ceo)
        self.assertTrue(form.is_valid(), form.errors)
        bound = form.save()
        self.assertEqual(bound.line_user_id, contact.line_user_id)
        self.post.reset_mock()
        notify(bound, 'รอคุณอนุมัติ', 'คำขอทดสอบ', self.claim)
        pushes = [call for call in self.post.call_args_list if call.args[0].endswith('/message/push')]
        self.assertEqual(len(pushes), 1)
        self.assertEqual(pushes[0].kwargs['json']['to'], contact.line_user_id)
        self.assertFalse(User.objects.filter(line_user_id='U' + '4' * 32).exists())

    def test_follow_forged_signature_or_group_cannot_collect_contacts(self):
        event = {'type': 'follow', 'timestamp': 1000, 'webhookEventId': 'fake-follow',
                 'source': {'type': 'user', 'userId': 'U' + '3' * 32}}
        self.assertEqual(self.deliver([event], 'wrong-signature').status_code, 403)
        event['source']['type'] = 'group'
        self.assertEqual(self.deliver([event]).status_code, 200)
        self.assertEqual(LineContact.objects.count(), 0)
        self.get.assert_not_called()

    def test_duplicate_follow_does_not_repeat_profile_lookup_or_welcome(self):
        identity = 'U' + '3' * 32
        self.follow(identity, event_id='same-follow')
        self.follow(identity, event_id='same-follow')
        self.assertEqual(LineContact.objects.count(), 1)
        self.get.assert_called_once()
        self.post.assert_called_once()

    def test_unfollow_removes_choice_and_old_follow_cannot_reactivate_it(self):
        from apps.core.line_contacts import available_contacts
        identity = 'U' + '3' * 32
        self.follow(identity, stamp=1000)
        contact = LineContact.objects.get(line_user_id=identity)
        self.follow(identity, kind='unfollow', stamp=2000)
        self.follow(identity, stamp=1500)
        contact.refresh_from_db()
        self.assertFalse(contact.is_friend)
        self.assertFalse(available_contacts(self.ceo.pk).filter(pk=contact.pk).exists())
        self.follow(identity, stamp=3000)
        contact.refresh_from_db()
        self.assertTrue(contact.is_friend)

    def test_profile_outage_does_not_lose_follower(self):
        self.get.side_effect = requests.Timeout('profile unavailable')
        self.follow('U' + '3' * 32)
        contact = LineContact.objects.get()
        self.assertEqual(contact.display_name, '')
        self.assertTrue(contact.is_friend)
        self.assertFalse(User.objects.filter(line_user_id=contact.line_user_id).exists())

    def test_contact_list_is_admin_only_and_excludes_other_bound_accounts(self):
        self.follow(self.ceo.line_user_id)
        self.follow('U' + '3' * 32)
        self.client.force_login(self.ceo)
        self.assertEqual(self.client.get(reverse('line_contacts_list')).status_code, 403)
        admin = User.objects.create_superuser('contactadmin', password='InitialPass12@')
        self.client.force_login(admin)
        response = self.client.get(reverse('line_contacts_list'))
        self.assertEqual(response.status_code, 200)
        self.assertIn('no-store', response['Cache-Control'])
        self.assertEqual([row['line_user_id'] for row in response.json()['contacts']], ['U' + '3' * 32])
        own = self.client.get(reverse('line_contacts_list'), {'user_id': self.ceo.pk})
        self.assertEqual(len(own.json()['contacts']), 2)
        self.assertEqual(self.client.get(reverse('line_contacts_list'), {'user_id': 'bad'}).status_code, 400)

    def test_cannot_select_contact_already_bound_to_someone_else(self):
        self.follow(self.cfo.line_user_id)
        contact = LineContact.objects.get(line_user_id=self.cfo.line_user_id)
        form = UserManagementForm(self.edit_data(self.ceo, line_contact=contact.pk), instance=self.ceo)
        self.assertFalse(form.is_valid())
        self.assertIn('line_contact', form.errors)
        self.ceo.refresh_from_db()
        self.assertEqual(self.ceo.line_user_id, 'U' + '1' * 32)

    def test_previous_mapping_is_kept_without_requiring_a_new_follow(self):
        form = UserManagementForm(self.edit_data(self.ceo, line_contact=''), instance=self.ceo)
        self.assertTrue(form.is_valid(), form.errors)
        user = form.save()
        self.assertEqual(user.line_user_id, 'U' + '1' * 32)

    def test_contact_choices_are_scoped_to_current_oa(self):
        from apps.core.line_contacts import available_contacts
        self.follow('U' + '3' * 32)
        self.config.line_channel_secret = 'different-oa-secret'
        self.config.save()
        self.assertFalse(available_contacts(self.ceo.pk).exists())

    def test_admin_binds_from_choice_and_audits_without_exposing_id(self):
        self.follow('U' + '3' * 32)
        contact = LineContact.objects.get()
        admin = User.objects.create_superuser('bindadmin', password='InitialPass12@')
        self.client.force_login(admin)
        response = self.client.post(reverse('user_edit', kwargs={'user_id': self.ceo.pk}),
            self.edit_data(self.ceo, line_contact=contact.pk, line_user_id=''))
        self.assertEqual(response.status_code, 302)
        self.ceo.refresh_from_db()
        self.assertEqual(self.ceo.line_user_id, contact.line_user_id)
        audit = AdminAuditLog.objects.get(action='LINK_LINE_ACCOUNT')
        self.assertEqual(audit.actor, admin)
        self.assertEqual(audit.target, self.ceo.username)
        self.assertNotIn(contact.line_user_id, audit.detail)

    def test_contact_name_is_escaped_and_user_does_not_need_to_supply_id(self):
        self.get.return_value.json.return_value = {'displayName': '<script>alert(1)</script>'}
        self.follow('U' + '3' * 32)
        form = UserManagementForm(instance=self.ceo)
        self.assertIn('&lt;script&gt;', str(form['line_contact']))
        self.assertNotIn('<script>', str(form['line_contact']))
