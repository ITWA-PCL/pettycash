import json
import secrets
import time
from decimal import Decimal
from pathlib import Path
from unittest.mock import MagicMock, patch

from django.conf import settings
from django.contrib.auth.models import Group
from django.test import Client, RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.rate_limit import reset_all_rate_limits
from apps.accounts.roles import AUDITOR, REQUESTER, ROLE_NAMES, SUPER_ADMIN
from apps.claims.models import ClaimRequest
from apps.core.email_forms import EmailSettingsForm
from apps.core.error_handlers import handler500
from apps.core.forms import SystemSettingsForm
from apps.core.models import LineContact, Notification, SystemSettings, TransactionLog


class OwaspApiSecurityV218Tests(TestCase):
    def setUp(self):
        reset_all_rate_limits()
        self.client = Client()
        self.now = timezone.now()
        self.config, _ = SystemSettings.objects.get_or_create(pk=1)
        self.ciam_secret_value = secrets.token_hex(16)
        self.m2m_key_value = secrets.token_hex(16)
        self.line_secret_value = secrets.token_hex(16)
        self.config.ciam_base_url = "https://ciam.windowasia.com"
        self.config.ciam_client_id = "pettycash-spoke-client"
        self.config.ciam_client_secret = self.ciam_secret_value
        self.config.ciam_m2m_key = self.m2m_key_value
        self.config.ciam_sso_enabled = True
        self.config.ciam_break_glass_active = False
        self.config.public_base_url = "https://pettycash.windowasia.com"
        self.config.save()

        self.admin = User.objects.create_superuser(
            username="v218_admin",
            password="V218AdminPass!",
            is_active=True,
            password_changed_at=self.now,
            signature="signatures/v218_admin.png",
        )
        self.auditor = User.objects.create_user(
            username="v218_auditor",
            password="V218AuditorPass!",
            is_active=True,
            password_changed_at=self.now,
            signature="signatures/v218_auditor.png",
        )
        self.auditor.groups.add(Group.objects.get(name=AUDITOR))

        self.user_a = User.objects.create_user(
            username="v218_user_a",
            password="V218UserAPass!",
            is_active=True,
            password_changed_at=self.now,
            signature="signatures/v218_user_a.png",
        )
        self.user_a.groups.add(Group.objects.get(name=REQUESTER))

        self.user_b = User.objects.create_user(
            username="v218_user_b",
            password="V218UserBPass!",
            is_active=True,
            password_changed_at=self.now,
            signature="signatures/v218_user_b.png",
        )
        self.user_b.groups.add(Group.objects.get(name=REQUESTER))

    def tearDown(self):
        reset_all_rate_limits()

    # --- API1: Broken Object Level Authorization (BOLA) ---
    def test_api1_cross_user_claim_and_notification_isolation(self):
        claim_a = ClaimRequest.objects.create(
            requester=self.user_a,
            purpose="Test Claim A",
            requested_total=Decimal("100.00"),
            status=ClaimRequest.Status.DRAFT,
        )
        notif_a = Notification.objects.create(
            recipient=self.user_a,
            title="For A",
            message="Private A",
            link=f"/claims/{claim_a.pk}/",
        )
        self.client.force_login(self.user_b)
        self.assertEqual(self.client.get(reverse("claim_detail", args=[claim_a.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("notification_open", args=[notif_a.pk])).status_code, 404)
        notif_a.refresh_from_db()
        self.assertFalse(notif_a.is_read)

    # --- API2: Authentication, Timestamp Hygiene & Admin Login Rate Limit ---
    def test_api2_unauthenticated_json_api_returns_401_and_m2m_timestamp_guard(self):
        res = self.client.get(reverse("ciam_settings_api"))
        self.assertEqual(res.status_code, 401)
        self.assertEqual(res["Cache-Control"], "no-store")
        test_res = self.client.post(reverse("ciam_test_connection"))
        self.assertEqual(test_res.status_code, 401)
        self.assertEqual(test_res["Cache-Control"], "no-store")

        # Valid timestamp succeeds
        valid_ts = str(int(time.time()))
        ok_res = self.client.get(
            reverse("ciam_directory_accounts_api"),
            HTTP_X_MANAGEMENT_API_KEY=self.m2m_key_value,
            HTTP_X_CIAM_ORIGIN_IP="157.173.219.153",
            HTTP_X_REQUEST_TIMESTAMP=valid_ts,
        )
        self.assertEqual(ok_res.status_code, 200)

        # Stale (>300s) or malformed timestamp rejected with 401
        stale_ts = str(int(time.time()) - 900)
        for bad_ts in (stale_ts, "not-a-timestamp"):
            bad_res = self.client.get(
                reverse("ciam_directory_accounts_api"),
                HTTP_X_MANAGEMENT_API_KEY=self.m2m_key_value,
                HTTP_X_CIAM_ORIGIN_IP="157.173.219.153",
                HTTP_X_REQUEST_TIMESTAMP=bad_ts,
            )
            self.assertEqual(bad_res.status_code, 401)
            self.assertEqual(bad_res.json()["error"], "invalid_or_expired_timestamp")
            self.assertEqual(bad_res["Cache-Control"], "no-store")

    def test_api2_admin_login_rate_limited(self):
        client = Client()
        for _ in range(10):
            res = client.post(
                reverse("admin:login"),
                {"username": "nobody", "password": "wrong"},
                REMOTE_ADDR="203.0.113.50",
            )
            self.assertNotEqual(res.status_code, 429)
        limited = client.post(
            reverse("admin:login"),
            {"username": "nobody", "password": "wrong"},
            REMOTE_ADDR="203.0.113.50",
        )
        self.assertEqual(limited.status_code, 429)
        self.assertTrue(limited.has_header("Retry-After"))
        self.assertTrue(TransactionLog.objects.filter(category="bot_defense", action="IP_RATE_LIMITED").exists())

    # --- API3: Input Allowlist, Redirect Safety, Cache-Control & Safe Error ---
    def test_api3_redirect_safety_cache_control_and_safe_errors(self):
        # External redirect_uri rejected on sso_authorize_url
        bad_sso = self.client.post(
            reverse("sso_authorize_url"),
            data=json.dumps({"redirect_uri": "https://evil.example/cb"}),
            content_type="application/json",
        )
        self.assertEqual(bad_sso.status_code, 400)
        self.assertEqual(bad_sso["Cache-Control"], "no-store")

        # Open redirect blocked on notification endpoints
        self.client.force_login(self.user_a)
        read_res = self.client.post(reverse("mark_notifications_read"), {"next": "https://evil.example/phish"})
        self.assertRedirects(read_res, reverse("dashboard"), fetch_redirect_response=False)
        bad_notif = Notification.objects.create(
            recipient=self.user_a,
            title="External",
            message="Bad link",
            link="https://evil.example/phish",
        )
        open_res = self.client.get(reverse("notification_open", args=[bad_notif.pk]))
        self.assertRedirects(open_res, reverse("dashboard"), fetch_redirect_response=False)

        # Cache-Control: no-store on login, ciam_settings_api, directory API
        self.client.logout()
        self.assertEqual(self.client.get(reverse("login"))["Cache-Control"], "no-store")
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse("ciam_settings_api"))["Cache-Control"], "no-store")

        # Bad numeric setting returns 400 instead of 500
        bad_num = self.client.put(
            reverse("ciam_settings_api"),
            data=json.dumps({"ciam_idle_timeout_minutes": "abc"}),
            content_type="application/json",
        )
        self.assertEqual(bad_num.status_code, 400)

        # ciam_test_connection never leaks raw exception strings
        with patch("requests.get", side_effect=RuntimeError("SECRET_INTERNAL_STACK_123")):
            conn_res = self.client.post(reverse("ciam_test_connection"))
        self.assertEqual(conn_res.status_code, 504)
        self.assertNotIn("SECRET_INTERNAL_STACK_123", conn_res.content.decode("utf-8"))

        # server_configuration download logs TransactionLog with IP
        self.config.server_configuration = json.dumps({
            "DJANGO_SECRET_KEY": secrets.token_hex(32),
            "DJANGO_DEBUG": "false",
            "DJANGO_ALLOWED_HOSTS": "pettycash.windowasia.com",
            "DJANGO_CSRF_TRUSTED_ORIGINS": "https://pettycash.windowasia.com",
            "PUBLIC_BASE_URL": "https://pettycash.windowasia.com",
            "POSTGRES_DB": "petty_cash",
            "POSTGRES_USER": "petty_cash",
            "POSTGRES_PASSWORD": secrets.token_hex(12),
            "POSTGRES_HOST": "db",
            "POSTGRES_PORT": "5432",
            "REDIS_URL": "redis://redis:6379/0",
            "PC_INTEGRATIONS_ENABLED": "false",
            "PC_SCHEDULERS_ENABLED": "false",
            "TRAEFIK_NETWORK": "proxy",
            "TRAEFIK_ENTRYPOINT": "websecure",
            "TRAEFIK_CERTRESOLVER": "le",
        })
        self.config.save(update_fields=["server_configuration"])
        dl_res = self.client.post(reverse("server_configuration"), {"action": "download"})
        self.assertEqual(dl_res.status_code, 200)
        tx = TransactionLog.objects.filter(category="system_setting", action="export_server_configuration").first()
        self.assertIsNotNone(tx)
        self.assertTrue(bool(tx.ip_address))

    # --- API4: Payload Size Cap & Pagination Cap ---
    def test_api4_payload_size_cap_and_pagination_caps(self):
        self.client.force_login(self.admin)
        oversized = "{" + '"pad":"' + ("a" * (2 * 1024 * 1024 + 64)) + '"}'
        res_ciam = self.client.put(
            reverse("ciam_settings_api"),
            data=oversized,
            content_type="application/json",
        )
        self.assertEqual(res_ciam.status_code, 413)
        self.assertEqual(res_ciam["Cache-Control"], "no-store")

        res_tg = self.client.post(
            reverse("telegram_webhook"),
            data=oversized,
            content_type="application/json",
        )
        self.assertEqual(res_tg.status_code, 413)

        # Pagination cap: page_size=all is capped at 100
        for idx in range(105):
            User.objects.create_user(username=f"pag_u_{idx:03d}", password="PagUser26!")
        ul_res = self.client.get(reverse("user_list"), {"page_size": "all"})
        self.assertEqual(ul_res.status_code, 200)
        self.assertEqual(ul_res.context["page_size"], "100")
        self.assertEqual(len(ul_res.context["users"]), 100)

        # Line contacts cap <= 100
        self.config.line_channel_secret = self.line_secret_value
        self.config.save(update_fields=["line_channel_secret"])
        from apps.core.line_contacts import bot_key
        key = bot_key()
        LineContact.objects.bulk_create([
            LineContact(bot_key=key, line_user_id=f"U{idx:032x}", display_name=f"Line {idx}", is_friend=True)
            for idx in range(105)
        ])
        lc_res = self.client.get(reverse("line_contacts_list"))
        self.assertEqual(lc_res.status_code, 200)
        self.assertEqual(len(lc_res.json()["contacts"]), 100)
        lc_bad = self.client.get(reverse("line_contacts_list"), {"limit": "200"})
        self.assertEqual(lc_bad.status_code, 400)

        # M2M optional limit/offset vs full default
        full_m2m = self.client.get(
            reverse("ciam_directory_accounts_api"),
            HTTP_X_MANAGEMENT_API_KEY=self.m2m_key_value,
            HTTP_X_CIAM_ORIGIN_IP="157.173.219.153",
        )
        self.assertEqual(full_m2m.status_code, 200)
        self.assertGreater(full_m2m.json()["total_accounts"], 100)
        self.assertEqual(len(full_m2m.json()["accounts"]), full_m2m.json()["total_accounts"])

        sliced_m2m = self.client.get(
            reverse("ciam_directory_accounts_api"),
            {"limit": "10", "offset": "5"},
            HTTP_X_MANAGEMENT_API_KEY=self.m2m_key_value,
            HTTP_X_CIAM_ORIGIN_IP="157.173.219.153",
        )
        self.assertEqual(sliced_m2m.status_code, 200)
        self.assertEqual(len(sliced_m2m.json()["accounts"]), 10)
        self.assertEqual(sliced_m2m.json()["count"], 10)
        self.assertEqual(sliced_m2m.json()["total_accounts"], full_m2m.json()["total_accounts"])

    # --- API5: AUDITOR Read-Only Role & Method Guards ---
    def test_api5_auditor_read_only_and_method_guards(self):
        self.assertIn(AUDITOR, ROLE_NAMES)
        self.assertTrue(Group.objects.filter(name=AUDITOR).exists())

        self.client.force_login(self.auditor)
        # Allowed read-only endpoints
        self.assertEqual(self.client.get(reverse("system_blueprint_api")).status_code, 200)
        self.assertEqual(self.client.get(reverse("system_blueprint_export_api")).status_code, 200)
        self.assertEqual(self.client.get(reverse("system_blueprint")).status_code, 200)
        self.assertEqual(self.client.get(reverse("system_overview")).status_code, 200)
        self.assertEqual(self.client.get(reverse("system_web_health")).status_code, 200)
        ops_get = self.client.get(reverse("admin_operations"))
        self.assertEqual(ops_get.status_code, 200)
        self.assertNotContains(ops_get, "ทดสอบ Gateway")

        # Forbidden write/admin endpoints
        self.assertEqual(self.client.post(reverse("admin_operations"), {"action": "database"}).status_code, 403)
        self.assertRedirects(self.client.get(reverse("system_settings")), reverse("dashboard"))
        self.assertEqual(self.client.get(reverse("ciam_settings_api")).status_code, 403)
        self.assertEqual(self.client.post(reverse("sso_break_glass_toggle")).status_code, 403)
        self.assertEqual(self.client.get(reverse("email_settings")).status_code, 403)
        self.assertEqual(self.client.get(reverse("server_configuration")).status_code, 403)
        ul_forbidden = self.client.get(reverse("user_list"))
        self.assertEqual(ul_forbidden.status_code, 302)
        self.assertTrue(ul_forbidden.url.startswith(reverse("login")))

        # Method guards return 405
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse("sso_authorize_url")).status_code, 405)
        self.assertEqual(self.client.get(reverse("ciam_test_connection")).status_code, 405)
        self.assertEqual(self.client.delete(reverse("ciam_settings_api")).status_code, 405)

    # --- API6: Scoped Rate Limiting ---
    def test_api6_scoped_rate_limits_on_sso_and_cost_sensitive_endpoints(self):
        client = Client()
        # 1. sso_authorize_url (30/min) from non-whitelisted IP
        for _ in range(30):
            res = client.post(
                reverse("sso_authorize_url"),
                data=json.dumps({"redirect_uri": "https://pettycash.windowasia.com/auth/callback"}),
                content_type="application/json",
                REMOTE_ADDR="203.0.113.60",
            )
            self.assertEqual(res.status_code, 200)
        blocked_sso = client.post(
            reverse("sso_authorize_url"),
            data=json.dumps({"redirect_uri": "https://pettycash.windowasia.com/auth/callback"}),
            content_type="application/json",
            REMOTE_ADDR="203.0.113.60",
        )
        self.assertEqual(blocked_sso.status_code, 429)
        self.assertTrue(blocked_sso.has_header("Retry-After"))

        # 2. email_test (10/min)
        client.force_login(self.admin)
        for _ in range(10):
            res = client.post(
                reverse("email_test"),
                {"test_email": "invalid"},
                REMOTE_ADDR="203.0.113.61",
            )
            self.assertEqual(res.status_code, 302)
        blocked_email = client.post(
            reverse("email_test"),
            {"test_email": "invalid"},
            REMOTE_ADDR="203.0.113.61",
        )
        self.assertEqual(blocked_email.status_code, 429)

        # 3. claim_export (15/min)
        for _ in range(15):
            res = client.get(reverse("claim_export"), REMOTE_ADDR="203.0.113.62")
            self.assertEqual(res.status_code, 200)
        blocked_export = client.get(reverse("claim_export"), REMOTE_ADDR="203.0.113.62")
        self.assertEqual(blocked_export.status_code, 429)
        self.assertTrue(TransactionLog.objects.filter(category="rate_limit", action="API_RATE_LIMITED").exists())

    # --- API7: SSRF Guard & Cloud Metadata Block ---
    def test_api7_ssrf_blocks_metadata_and_cross_origin_jwks_allows_internal_ad_gateway(self):
        self.client.force_login(self.admin)
        for bad_url in (
            "http://169.254.169.254/latest/meta-data/",
            "http://metadata.google.internal/computeMetadata/v1/",
            "http://[fd00:ec2::254]/latest/meta-data/",
            "https://user:pass@ciam.windowasia.com",
        ):
            res = self.client.put(
                reverse("ciam_settings_api"),
                data=json.dumps({"ciam_base_url": bad_url}),
                content_type="application/json",
            )
            self.assertEqual(res.status_code, 400, f"Expected 400 for {bad_url}")

        # Internal Docker/LAN AD Gateway must remain allowed
        ad_res = self.client.put(
            reverse("ciam_settings_api"),
            data=json.dumps({"ciam_ad_gateway_url": "http://172.18.0.1:3100"}),
            content_type="application/json",
        )
        self.assertEqual(ad_res.status_code, 200)
        self.assertEqual(SystemSettings.objects.get(pk=1).ad_gateway_url, "http://172.18.0.1:3100")

        # EmailSettingsForm blocks metadata smtp_host
        email_form = EmailSettingsForm({
            "smtp_host": "169.254.169.254",
            "smtp_port": 587,
            "smtp_security": "STARTTLS",
            "smtp_from_email": "noreply@windowasia.com",
            "daily_reminder_time": "08:00",
        }, instance=self.config)
        self.assertFalse(email_form.is_valid())
        self.assertIn("smtp_host", email_form.errors)

        # SystemSettingsForm blocks metadata URLs & private public_base_url
        sys_form = SystemSettingsForm({
            "company_name": "Window Asia",
            "head_office_document_prefix": "PC",
            "branch_document_prefix": "KB",
            "executive_approval_threshold": "5000",
            "max_attachment_count": "5",
            "max_attachment_size_mb": "5",
            "daily_reminder_time": "08:00",
            "log_retention_days": "30",
            "auto_receive_after_days": "3",
            "petty_receive_after_days": "3",
            "public_base_url": "https://127.0.0.1",
            "ciam_base_url": "http://169.254.169.254",
            "ciam_session_ttl_minutes": "480",
            "ciam_idle_timeout_minutes": "30",
            "ciam_idle_warning_seconds": "60",
        }, instance=self.config)
        self.assertFalse(sys_form.is_valid())
        self.assertIn("public_base_url", sys_form.errors)
        self.assertIn("ciam_base_url", sys_form.errors)

        # Cross-origin jwks_uri blocked in ciam_test_connection
        mock_oidc = MagicMock()
        mock_oidc.status_code = 200
        mock_oidc.json.return_value = {
            "issuer": "https://ciam.windowasia.com",
            "jwks_uri": "http://169.254.169.254/latest/meta-data/",
        }
        with patch("requests.get", return_value=mock_oidc) as mock_get:
            res = self.client.post(reverse("ciam_test_connection"))
        self.assertEqual(res.status_code, 502)
        self.assertEqual(mock_get.call_count, 1)

    # --- API8: Security Headers & Safe Error Handler ---
    def test_api8_security_headers_and_safe_json_500(self):
        res = self.client.get(reverse("login"))
        self.assertEqual(res.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(res.headers.get("Referrer-Policy"), "strict-origin-when-cross-origin")
        self.assertEqual(res.headers.get("X-Frame-Options"), "DENY")

        # Preview routes preserve SAMEORIGIN
        self.client.force_login(self.admin)
        preview = self.client.get(reverse("email_preview"))
        self.assertEqual(preview.status_code, 200)
        self.assertEqual(preview.headers.get("X-Frame-Options"), "SAMEORIGIN")

        # JSON 500 handler hides stack traces
        rf = RequestFactory()
        api_req = rf.get("/api/settings/ciam-sso/")
        err_res = handler500(api_req)
        self.assertEqual(err_res.status_code, 500)
        self.assertEqual(err_res["Cache-Control"], "no-store")
        self.assertEqual(json.loads(err_res.content), {"ok": False, "detail": "Internal server error."})

    # --- API9 & API10: Handshake, Inventory & allow_redirects=False ---
    def test_api9_and_api10_handshake_inventory_and_no_redirects(self):
        self.assertEqual(self.client.get(reverse("sso_config")).json()["framework_version"], "2.18.0")
        doc_path = Path(settings.BASE_DIR) / "docs" / "blueprint" / "04-data-and-api.md"
        doc_text = doc_path.read_text(encoding="utf-8")
        self.assertIn("ACTIVE", doc_text)
        self.assertIn("2.18.0", doc_text)
        self.assertIn(AUDITOR, doc_text)

        self.client.force_login(self.admin)
        mock_oidc = MagicMock()
        mock_oidc.status_code = 200
        mock_oidc.json.return_value = {
            "issuer": "https://ciam.windowasia.com",
            "jwks_uri": "https://ciam.windowasia.com/.well-known/jwks.json",
        }
        mock_jwks = MagicMock()
        mock_jwks.status_code = 200
        mock_jwks.json.return_value = {"keys": [{"kid": "k1"}]}
        with patch("requests.get", side_effect=[mock_oidc, mock_jwks]) as mock_get:
            res = self.client.post(reverse("ciam_test_connection"))
        self.assertEqual(res.status_code, 200)
        for call in mock_get.call_args_list:
            self.assertFalse(call.kwargs.get("allow_redirects"))
