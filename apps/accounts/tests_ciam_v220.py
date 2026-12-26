import json
import secrets
from decimal import Decimal
from unittest.mock import MagicMock, patch

from django.contrib.auth.models import Group
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.rate_limit import reset_all_rate_limits
from apps.accounts.roles import AUDITOR, REQUESTER, SUPER_ADMIN
from apps.claims.models import ClaimRequest
from apps.core.ciam_agent import CIAM_FRAMEWORK_VERSION, run_agent_cycle
from apps.core.ciam_event_taxonomy import resolve_event_metadata
from apps.core.ciam_log_shipper import build_ciam_ingest_event, redact_sensitive_data, ship_logs_batch
from apps.core.models import SystemSettings, TransactionLog


class CentralIAMV220ComplianceTests(TestCase):
    def setUp(self):
        reset_all_rate_limits()
        self.client = Client()
        self.now = timezone.now()
        self.m2m_key = secrets.token_hex(16)
        self.client_secret = secrets.token_hex(16)
        self.config, _ = SystemSettings.objects.get_or_create(pk=1)
        self.config.ciam_base_url = "https://ciam.windowasia.com"
        self.config.ciam_client_id = "pettycash-spoke-client"
        self.config.ciam_client_secret = self.client_secret
        self.config.ciam_m2m_key = self.m2m_key
        self.config.ciam_sso_enabled = True
        self.config.ciam_break_glass_active = False
        self.config.public_base_url = "https://pettycash.windowasia.com"
        self.config.save()

        self.admin_pwd = f"Adm!{secrets.token_hex(4)}"
        self.user_pwd = f"Usr!{secrets.token_hex(4)}"

        self.admin = User.objects.create_superuser(
            username="v220_admin",
            password=self.admin_pwd,
            is_active=True,
            password_changed_at=self.now,
            signature="signatures/v220_admin.png",
        )
        self.admin.groups.add(Group.objects.get(name=SUPER_ADMIN))

        self.auditor = User.objects.create_user(
            username="v220_auditor",
            password=self.user_pwd,
            is_active=True,
            password_changed_at=self.now,
            signature="signatures/v220_auditor.png",
        )
        self.auditor.groups.add(Group.objects.get(name=AUDITOR))

        self.requester = User.objects.create_user(
            username="v220_requester",
            password=self.user_pwd,
            is_active=True,
            password_changed_at=self.now,
            signature="signatures/v220_requester.png",
        )
        self.requester.groups.add(Group.objects.get(name=REQUESTER))

    def tearDown(self):
        reset_all_rate_limits()

    # --- 17.1: Strict Admin-Only Settings Visibility & 403 ---
    def test_17_1_admin_only_settings_403_and_hidden_overview_link(self):
        settings_url = reverse("system_settings")

        for non_admin in (self.auditor, self.requester):
            self.client.force_login(non_admin)
            self.assertEqual(self.client.get(settings_url).status_code, 403)
            self.assertEqual(self.client.post(settings_url, {"company_name": "Nope"}).status_code, 403)
            self.assertEqual(self.client.get(reverse("ciam_settings_api")).status_code, 403)
            self.assertEqual(self.client.get(reverse("email_settings")).status_code, 403)
            self.assertEqual(self.client.get(reverse("server_configuration")).status_code, 403)

        self.client.force_login(self.auditor)
        overview_auditor = self.client.get(reverse("system_overview"))
        self.assertEqual(overview_auditor.status_code, 200)
        self.assertNotContains(overview_auditor, f'href="{settings_url}"')

        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(settings_url).status_code, 200)
        overview_admin = self.client.get(reverse("system_overview"))
        self.assertEqual(overview_admin.status_code, 200)
        self.assertContains(overview_admin, f'href="{settings_url}"')

    # --- 17.2: Windows-Aligned Event IDs & Missing Events ---
    def test_17_2_taxonomy_mapping_covers_standard_codes(self):
        cases = [
            ("authentication", "login_success", "success", 4624, "INFO"),
            ("ciam_sso", "login_failed", "failed", 4625, "MEDIUM"),
            ("authentication", "login_failed", "failed", 4625, "MEDIUM"),
            ("authentication", "logout", "info", 4634, "INFO"),
            ("ciam_sso", "session_idle_timeout", "info", 4647, "LOW"),
            ("ciam_sso", "login_success", "success", 4648, "INFO"),
            ("system_setting", "update_system_settings", "success", 4719, "MEDIUM"),
            ("identity", "create_user", "info", 4720, "LOW"),
            ("identity", "enable_user", "info", 4722, "LOW"),
            ("password_policy", "change_password", "success", 4723, "LOW"),
            ("password_policy", "admin_reset_password", "success", 4724, "MEDIUM"),
            ("identity", "disable_user", "warning", 4725, "HIGH"),
            ("identity", "delete_user", "warning", 4726, "HIGH"),
            ("identity", "update_user_roles", "warning", 4728, "HIGH"),
            ("identity", "update_user", "info", 4738, "LOW"),
            ("bot_defense", "IP_RATE_LIMITED", "warning", 4740, "HIGH"),
            ("rate_limit", "API_RATE_LIMITED", "warning", 4740, "HIGH"),
            ("system_setting", "export_server_configuration", "warning", 5104, "HIGH"),
            ("system_blueprint", "VIEW_SYSTEM_BLUEPRINT", "info", 5105, "INFO"),
            ("ciam_sync", "full_sync", "info", 5301, "INFO"),
            ("security_break_glass", "toggle_break_glass", "warning", 5601, "CRITICAL"),
            ("data_export", "export_claims", "info", 5602, "LOW"),
            ("other", "custom_event", "info", 5603, "INFO"),
        ]
        for category, action, status, expected_id, expected_sev in cases:
            eid, sev, _, _ = resolve_event_metadata(category, action, status)
            self.assertEqual((eid, sev), (expected_id, expected_sev), f"Mismatch for {category}/{action}")

    def test_17_2_missing_audit_events_recorded_for_auth_identity_settings_export(self):
        # 4625: Failed local login
        res = self.client.post(reverse("login"), {
            "username": self.requester.username,
            "password": "WrongPassword!",
            "login_mode": "local",
            "client_elapsed_ms": "1200",
        })
        self.assertEqual(res.status_code, 200)
        self.assertTrue(TransactionLog.objects.filter(event_id=4625, action="login_failed").exists())

        # 4624: Success local login + 4634: Manual logout
        self.client.force_login(self.requester)
        self.client.post(reverse("logout"))
        self.assertTrue(TransactionLog.objects.filter(event_id=4634, action="logout").exists())

        # Admin identity lifecycle: 4720, 4728, 4738, 4725, 4722, 4726
        self.client.force_login(self.admin)
        self.client.post(reverse("user_create"), {
            "username": "v220_newbie",
            "first_name": "New",
            "last_name": "User",
            "email": "newbie@windowasia.com",
            "department": "IT",
            "work_location": User.WorkLocation.HEAD_OFFICE,
            "position_level": User.PositionLevel.EMPLOYEE,
            "notification_channel": "TELEGRAM",
            "password": f"Tmp!{secrets.token_hex(3)}Aa1",
            "groups": [Group.objects.get(name=AUDITOR).pk],
            "is_active": "on",
        })
        created = User.objects.get(username="v220_newbie")
        self.assertTrue(TransactionLog.objects.filter(event_id=4720, action="create_user").exists())

        # Role change -> 4728
        self.client.post(reverse("user_edit", args=[created.pk]), {
            "username": created.username,
            "first_name": "New",
            "last_name": "User",
            "email": "newbie@windowasia.com",
            "department": "IT",
            "work_location": User.WorkLocation.HEAD_OFFICE,
            "position_level": User.PositionLevel.EMPLOYEE,
            "notification_channel": "TELEGRAM",
            "groups": [Group.objects.get(name=SUPER_ADMIN).pk],
            "is_active": "on",
        })
        self.assertTrue(TransactionLog.objects.filter(event_id=4728, action="update_user_roles").exists())

        # Profile edit without role change -> 4738
        self.client.post(reverse("user_edit", args=[created.pk]), {
            "username": created.username,
            "first_name": "Updated",
            "last_name": "User",
            "email": "newbie@windowasia.com",
            "department": "Finance",
            "work_location": User.WorkLocation.HEAD_OFFICE,
            "position_level": User.PositionLevel.EMPLOYEE,
            "notification_channel": "TELEGRAM",
            "groups": [Group.objects.get(name=SUPER_ADMIN).pk],
            "is_active": "on",
        })
        self.assertTrue(TransactionLog.objects.filter(event_id=4738, action="update_user").exists())

        # Disable (4725) -> Enable (4722) -> Delete (4726)
        self.client.post(reverse("user_toggle_active", args=[created.pk]))
        self.assertTrue(TransactionLog.objects.filter(event_id=4725, action="disable_user").exists())
        self.client.post(reverse("user_toggle_active", args=[created.pk]))
        self.assertTrue(TransactionLog.objects.filter(event_id=4722, action="enable_user").exists())
        self.client.post(reverse("user_delete", args=[created.pk]))
        self.assertTrue(TransactionLog.objects.filter(event_id=4726, action="delete_user").exists())

        # 4719: Non-CIAM system settings update & email settings update
        self.client.post(reverse("system_settings"), {
            "company_name": "Window Asia Public Company Limited",
            "head_office_document_prefix": "HO",
            "branch_document_prefix": "BR",
            "executive_approval_threshold": "5000",
            "max_attachment_count": "5",
            "max_attachment_size_mb": "10",
            "daily_reminder_time": "08:00",
            "log_retention_days": "30",
            "auto_receive_after_days": "1",
            "petty_receive_after_days": "3",
            "public_base_url": "https://pettycash.windowasia.com",
            "ciam_base_url": "https://ciam.windowasia.com",
            "ciam_client_id": "pettycash-spoke-client",
            "ciam_sso_enabled": "on",
            "ciam_session_ttl_minutes": "480",
            "ciam_idle_timeout_minutes": "30",
            "ciam_idle_warning_seconds": "60",
            "maintenance_message": "Maintenance",
        })
        self.assertTrue(TransactionLog.objects.filter(event_id=4719, action="update_system_settings").exists())

        # 5602: Claim export
        ClaimRequest.objects.create(
            requester=self.requester,
            purpose="V220 Export Sample",
            requested_total=Decimal("50.00"),
            status=ClaimRequest.Status.DRAFT,
        )
        export_res = self.client.get(reverse("claim_export"))
        self.assertEqual(export_res.status_code, 200)
        self.assertTrue(TransactionLog.objects.filter(event_id=5602, action="export_claims").exists())

        # Security Audit Log explorer filters & secret redaction in /settings/operations/
        secret_sample = secrets.token_hex(12)
        TransactionLog.objects.create(
            category="system_setting",
            action="update_ciam_settings",
            event_id=4719,
            severity="MEDIUM",
            status="success",
            ip_address="127.0.0.1",
            message="Sensitive Details Redaction Check",
            details=json.dumps({"api_key": secret_sample, "changed_fields": ["ciam_base_url"]}),
            triggered_by="user:v220_admin",
        )
        ops_res = self.client.get(reverse("admin_operations"), {"sec_event_id": "4719", "sec_severity": "MEDIUM"})
        self.assertEqual(ops_res.status_code, 200)
        self.assertContains(ops_res, "Sensitive Details Redaction Check")
        self.assertContains(ops_res, "***REDACTED***")
        self.assertNotContains(ops_res, secret_sample)

    # --- 17.3 & 17.4: Log Shipper, Redaction, SSRF Guard, Heartbeat logs[] ---
    def test_17_3_redaction_and_ship_logs_batch_success_and_failure(self):
        secret_val = secrets.token_hex(12)
        nested = {
            "username": "alice",
            "password": secret_val,
            "nested": {"access_token": secret_val, "client_secret": secret_val, "api_key": secret_val},
            "headers": {"Authorization": f"Bearer {secret_val}", "Cookie": f"sid={secret_val}"},
            "safe_note": "ok",
        }
        redacted = redact_sensitive_data(nested)
        self.assertEqual(redacted["password"], "***REDACTED***")
        self.assertEqual(redacted["nested"]["access_token"], "***REDACTED***")
        self.assertEqual(redacted["nested"]["client_secret"], "***REDACTED***")
        self.assertEqual(redacted["nested"]["api_key"], "***REDACTED***")
        self.assertEqual(redacted["headers"]["Authorization"], "***REDACTED***")
        self.assertEqual(redacted["headers"]["Cookie"], "***REDACTED***")
        self.assertEqual(redacted["safe_note"], "ok")

        tx = TransactionLog.objects.create(
            category="ciam_sso",
            action="login_success",
            event_id=4648,
            severity="INFO",
            status="success",
            ip_address="10.8.0.14",
            message="SSO Login OK",
            details=json.dumps(nested),
            triggered_by="user:alice",
        )
        event = build_ciam_ingest_event(tx)
        self.assertEqual(event["external_event_id"], f"pettycash-tx-{tx.pk}")
        self.assertEqual(event["event_id"], 4648)
        self.assertEqual(event["actor_username"], "alice")
        self.assertNotIn(secret_val, json.dumps(event))

        mock_resp = MagicMock(status_code=200)
        with patch("apps.core.ciam_log_shipper.requests.post", return_value=mock_resp) as mock_post:
            ok = ship_logs_batch([tx], config=self.config)
        self.assertTrue(ok)
        tx.refresh_from_db()
        self.assertIsNotNone(tx.ciam_shipped_at)
        call_args = mock_post.call_args
        self.assertEqual(call_args.args[0], "https://ciam.windowasia.com/api/v1/logs/ingest")
        self.assertEqual(call_args.kwargs["headers"]["X-Spoke-App-Code"], "pettycash")
        self.assertEqual(call_args.kwargs["headers"]["X-Management-API-Key"], self.m2m_key)
        self.assertEqual(call_args.kwargs["timeout"], 2.5)
        self.assertFalse(call_args.kwargs["allow_redirects"])
        self.assertNotIn(secret_val, json.dumps(call_args.kwargs["json"]))

        # Fail silently on network error & keep ciam_shipped_at NULL
        tx_fail = TransactionLog.objects.create(
            category="authentication",
            action="login_failed",
            event_id=4625,
            severity="MEDIUM",
            status="failed",
            ip_address="203.0.113.9",
            message="Failed login",
            triggered_by="user:bob",
        )
        with patch("apps.core.ciam_log_shipper.requests.post", side_effect=RuntimeError("network down")):
            self.assertFalse(ship_logs_batch([tx_fail], config=self.config))
        tx_fail.refresh_from_db()
        self.assertIsNone(tx_fail.ciam_shipped_at)

        # SSRF guard skips metadata base URL
        self.config.ciam_base_url = "http://169.254.169.254"
        with patch("apps.core.ciam_log_shipper.requests.post") as mock_post_ssrf:
            self.assertFalse(ship_logs_batch([tx_fail], config=self.config))
        mock_post_ssrf.assert_not_called()

    def test_17_3_heartbeat_attaches_unshipped_logs_and_marks_shipped(self):
        self.assertEqual(CIAM_FRAMEWORK_VERSION, "2.20.0")
        tx = TransactionLog.objects.create(
            category="authentication",
            action="logout",
            event_id=4634,
            severity="INFO",
            status="info",
            ip_address="10.8.0.15",
            message="Manual logout",
            triggered_by="user:v220_requester",
        )
        mock_resp = MagicMock(status_code=200)
        mock_resp.json.return_value = {"status": "ACKNOWLEDGED", "pending_commands": []}
        with patch("apps.core.ciam_agent.requests.post", return_value=mock_resp) as mock_post:
            run_agent_cycle(is_full_sync=False)
        sent = mock_post.call_args.kwargs["json"]
        self.assertEqual(sent["framework_version"], "2.20.0")
        self.assertIn("logs", sent)
        self.assertTrue(any(item["external_event_id"] == f"pettycash-tx-{tx.pk}" for item in sent["logs"]))
        tx.refresh_from_db()
        self.assertIsNotNone(tx.ciam_shipped_at)
