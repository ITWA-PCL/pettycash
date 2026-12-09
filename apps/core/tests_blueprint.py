from pathlib import Path

from django.conf import settings
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.core.models import AdminAuditLog, TransactionLog


class SystemBlueprintTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.admin = User.objects.create_superuser(
            username="bp_admin",
            password="BpAdmin26!",
            is_active=True,
            password_changed_at=timezone.now(),
            signature="signatures/bp_admin.png",
        )
        self.regular = User.objects.create_user(
            username="bp_user",
            password="BpUser26!",
            is_active=True,
            password_changed_at=timezone.now(),
            signature="signatures/bp_user.png",
        )

    def test_blueprint_files_and_agents_md_exist_without_secrets(self):
        base = Path(settings.BASE_DIR)
        self.assertTrue((base / "AGENTS.md").is_file())
        bp_dir = base / "docs" / "blueprint"
        expected_files = (
            "01-architecture.md",
            "02-business-flows.md",
            "03-functions-catalog.md",
            "04-data-and-api.md",
            "05-decisions-and-gotchas.md",
        )
        mermaid_count = 0
        forbidden_markers = ("encrypted:v1:", "-----BEGIN ", "postgresql://", "BOT_TOKEN=")
        for filename in expected_files:
            file_path = bp_dir / filename
            self.assertTrue(file_path.is_file(), f"Missing {file_path}")
            content = file_path.read_text(encoding="utf-8")
            self.assertGreater(len(content), 200)
            if "```mermaid" in content:
                mermaid_count += 1
            for marker in forbidden_markers:
                self.assertNotIn(marker, content)
        self.assertGreaterEqual(mermaid_count, 3)

    def test_blueprint_apis_and_ui_require_admin_rbac(self):
        # Anonymous & non-admin must get 403
        for client_user in (None, self.regular):
            self.client.logout()
            if client_user is not None:
                self.client.force_login(client_user)
            self.assertEqual(self.client.get(reverse("system_blueprint_api")).status_code, 403)
            self.assertEqual(self.client.get(reverse("system_blueprint_export_api")).status_code, 403)
            if client_user is not None:
                self.assertEqual(self.client.get(reverse("system_blueprint")).status_code, 403)

    def test_admin_can_view_blueprint_api_export_and_ui_with_audit_logs(self):
        self.client.force_login(self.admin)

        api_res = self.client.get(reverse("system_blueprint_api"))
        self.assertEqual(api_res.status_code, 200)
        self.assertEqual(api_res["Cache-Control"], "no-store")
        payload = api_res.json()
        self.assertEqual(payload["framework_version"], "2.16.0")
        self.assertEqual(payload["section_count"], 5)
        self.assertEqual(len(payload["sections"]), 5)
        self.assertTrue(any(sec["has_mermaid"] for sec in payload["sections"]))

        fallback_res = self.client.get(reverse("system_blueprint_fallback_api"))
        self.assertEqual(fallback_res.status_code, 200)

        export_res = self.client.get(reverse("system_blueprint_export_api"))
        self.assertEqual(export_res.status_code, 200)
        self.assertIn("text/markdown", export_res["Content-Type"])
        self.assertIn("PETTYCASH_SYSTEM_BLUEPRINT_", export_res["Content-Disposition"])
        self.assertIn("System Architecture", export_res.content.decode("utf-8"))

        ui_res = self.client.get(reverse("system_blueprint"))
        self.assertEqual(ui_res.status_code, 200)
        self.assertContains(ui_res, "System Blueprint (Admin)")
        self.assertContains(ui_res, 'class="mermaid"')

        view_log = TransactionLog.objects.filter(category="system_blueprint", action="VIEW_SYSTEM_BLUEPRINT").first()
        export_log = TransactionLog.objects.filter(category="system_blueprint", action="EXPORT_SYSTEM_BLUEPRINT").first()
        self.assertIsNotNone(view_log)
        self.assertIsNotNone(export_log)
        self.assertTrue(bool(view_log.ip_address))
        self.assertTrue(bool(export_log.ip_address))
        self.assertTrue(AdminAuditLog.objects.filter(action="VIEW_SYSTEM_BLUEPRINT").exists())
        self.assertTrue(AdminAuditLog.objects.filter(action="EXPORT_SYSTEM_BLUEPRINT").exists())
