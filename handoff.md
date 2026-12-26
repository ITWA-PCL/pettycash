# บันทึกส่งต่องาน: Petty Cash

## 26 ธันวาคม 2026 — อัปเกรดระบบรองรับ Central IAM Standard v2.20.0 (หมวด K ข้อ 17) ครบทั้ง 3 เฟส (Sec1)

- **1. ซิงก์ `origin/main` (PR #20) เข้า `Sec1` ก่อนเริ่มพัฒนา:**
  - อ่าน `HANDOFF.md`, stash การแก้ไขค้างใน `handoff.md`/`memory.md` (ผล Deploy PR #19), ดึง `origin/main` แบบ fast-forward จาก `83f74ad` → `1e70195` (PR #20: `notification_formatting.py` + เอกสาร Cron อีเมล VPS), นำ stash กลับคืนโดยไม่ conflict และตรวจ `manage.py migrate --check` ผ่าน
- **2. สรุปการเปลี่ยนแปลงทั้ง 3 เฟส (Zero-Regression / Additive Only):**
  - **เฟส 1 (ข้อ 17.1 Strict Admin-Only Settings Visibility & `403`):**
    - `apps/core/views.py`: เปลี่ยน `system_settings` สำหรับ non-admin จาก `redirect("dashboard")` (302) เป็น `HttpResponseForbidden` (`HTTP 403`) และส่ง `can_manage_users` เข้า context ของ `system_overview`
    - `templates/core/system_overview.html`: ซ่อนลิงก์ `ดูการตั้งค่า →` (`/settings/system/`) จาก `AUDITOR`
    - อัปเดต assertion ใน `apps/core/tests_web_configuration.py` และ `apps/accounts/tests_owasp_v218.py` ให้ตรวจ `403`
  - **เฟส 2 (ข้อ 17.2 Windows-Aligned Event ID Taxonomy, Migration, Missing Events & Explorer):**
    - สร้าง `apps/core/ciam_event_taxonomy.py` แปลง `(category, action, status)` → `(event_id, severity, action_type, event_category)` (`4624`–`5603`)
    - เพิ่มฟิลด์ Additive ใน `TransactionLog` (`event_id`, `severity`, `ciam_shipped_at` + indexes) และ apply migration `apps/core/migrations/0035_transactionlog_v220_event_taxonomy.py`
    - อัปเกรด `apps/core/audit.py` (`record_transaction_log`) ให้เติม `event_id`/`severity` อัตโนมัติและเรียก `schedule_log_shipping(...)` โดยคง signature เดิมครบ
    - เติม Event ที่ขาดคู่ขนานกับ `AdminAuditLog` เดิม: `4625` (Local/AD Login Failed), `4634` (Manual Logout), `4719` (System/SMTP/Server Settings Changed), `4720`/`4722`/`4725`/`4726`/`4728`/`4738` (User CRUD & Role Change), `5602` (`claim_export`)
    - เพิ่มส่วน **Security Audit Log Explorer** แยกใน `/settings/operations/` (`apps/core/views.py`, `templates/core/admin_operations.html`) พร้อมตัวกรอง `sec_q`/`sec_event_id`/`sec_category`/`sec_severity`, pagination แยก (`sec_page`), และ `<details>` ขยายดู JSON ที่ redact secrets แล้ว (คงตาราง `AdminAuditLog` เดิมไว้ครบ)
  - **เฟส 3 (ข้อ 17.3–17.5 Log Shipper, Heartbeat `logs[]`, Handshake `2.20.0`, Tests & Docs):**
    - สร้าง `apps/core/ciam_log_shipper.py`: `redact_sensitive_data()`, `build_ciam_ingest_event()` (`external_event_id = pettycash-tx-<pk>`), `ship_logs_batch()` (`POST /api/v1/logs/ingest`, `timeout=2.5s`, `allow_redirects=False`, SSRF guard, fail-silent), และ `schedule_log_shipping()` (`transaction.on_commit` + bounded worker pool; ปิดอัตโนมัติระหว่าง Django tests เว้นแต่ `CIAM_LOG_SHIPPING_ENABLED=True`)
    - อัปเดต `apps/core/ciam_agent.py`: ปรับ `CIAM_FRAMEWORK_VERSION = "2.20.0"`, แนบรายการที่ `ciam_shipped_at IS NULL` (<= 100) ใน `logs[]` ของ Heartbeat และ mark shipped เมื่อ 200
    - สร้างชุดทดสอบใหม่ `apps/accounts/tests_ciam_v220.py` (5 tests ใช้ `secrets.token_hex(...)` ไม่มี literal secret) และอัปเดตเวอร์ชันใน `tests_security_ciam.py`, `tests_owasp_v218.py`, `tests_blueprint.py`
    - อัปเดต `docs/blueprint/01-architecture.md` ถึง `05-decisions-and-gotchas.md` (เพิ่ม `ADR-09`)
- **3. ผลการทดสอบและตรวจสอบ (Windows / SQLite, `.venv\Scripts\python.exe`, Django `5.2.20`):**
  - `.\.venv\Scripts\python.exe manage.py makemigrations core --name transactionlog_v220_event_taxonomy` & `manage.py migrate`: apply `core.0035_transactionlog_v220_event_taxonomy` สำเร็จ (`OK`)
  - `.\.venv\Scripts\python.exe manage.py migrate --check`: ผ่าน (exit `0`)
  - `.\.venv\Scripts\python.exe manage.py check`: ผ่าน (`System check identified no issues (0 silenced).`)
  - `.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run`: ผ่าน (`No changes detected`)
  - `.\.venv\Scripts\python.exe manage.py test apps.accounts.tests_ciam_v220 apps.accounts.tests_owasp_v218 apps.accounts.tests_security_ciam apps.core.tests_blueprint apps.core.tests_web_configuration -v 2`: รอบแรกผ่าน 106/107 (`342.858s`) โดย 1 error อยู่ใน fixture ใหม่ของ `tests_ciam_v220.py` (ไม่ได้ส่ง `password`/`work_location`/approver สำหรับ Role `REQUESTER`); แก้ test fixture แล้วรันซ้ำ `apps.accounts.tests_ciam_v220 -v 2` **ผ่าน 5/5 tests (`15.902s`)** (รวม **107/107 tests ผ่านครบ**)
- **4. สถานะ Git:** ยังไม่ได้ `git commit` หรือ `git push` — รอผู้ใช้ตรวจสอบก่อนดำเนินการต่อ บน branch `Sec1` (เมื่อ Deploy ขึ้น VPS ต้องรัน `manage.py migrate` เพื่อ apply `core.0035_transactionlog_v220_event_taxonomy`)

## 16 ธันวาคม 2026 — หัวข้อข้อความ Telegram / LINE ตัวหนา และ Cron อีเมล VPS

- อัปเดตช่วงบ่าย: ผู้ใช้กลับมาทำอีเมล VPS รัน `send_daily_pending_reminders --if-due` ได้ SUCCESS แล้วเพิ่ม root Cron ทุก 5 นาทีเรียกเฉพาะคำสั่งนี้ใน web container เดิม (รายละเอียด deploy/README.md); cron active และภาพเว็บแสดงตรวจล่าสุด 15:05:04 ส่งสำเร็จ 5 ไม่สำเร็จ 0 รอบถัดไป 17/12 08:00 ยังไม่ได้ยืนยันการส่งเช้าวันถัดไป ไม่เพิ่ม container/ไม่เปิดงาน auto-confirm หรือ cleanup
- ผู้ใช้อนุญาต push งานวันนี้แล้ว รวม formatter และเอกสาร Cron; ไม่ merge/deploy แทนผู้ใช้

- พักเรื่องตัวรันอีเมลรายวันบน VPS ตามผู้ใช้ ยังไม่ได้แก้ VPS หรือเปิดบริการส่งตามเวลา
- ซิงก์ `origin/main` ถึง `83f74ad` บน `process-flow` ตาม workflow งาน Flow เดิม รักษางาน CIAM 2.19 จากหัวหน้าไว้ครบ
- เพิ่ม `notification_formatting.py`: ชื่อช่อง เช่น เลขที่ ผู้ขอ วัตถุประสงค์ ยอดและสถานะเป็นตัวหนา ข้อมูลหลังหัวข้อคงตัวปกติ Telegram ใช้ HTML ที่ escape ข้อมูล ส่วน LINE ใช้ native spans; ข้อความยาวแบบมีหัวข้อแบ่ง Flex cards และเก็บปุ่มไว้ท้ายสุด
- ไม่เปลี่ยนสายอนุมัติ เนื้อหาข้อมูล หรือการทำงานของปุ่ม มีผลกับข้อความส่งใหม่ ไม่แก้ข้อความเก่า
- ทดสอบข้อความ/Telegram/LINE/presentation ผ่าน 71 เคส และ Django system check ผ่าน ตัวอย่างจากโค้ดจริงอยู่ `D:/Python/output/petty-ui-check/notification-bold-20261216.html` พร้อมภาพ desktop/mobile ไม่ได้ส่งข้อความจริง
- Local อัปเดต image ตาม main เป็น Django 5.2.20 สำรอง PostgreSQL ก่อน migrate ที่ `D:/Python/output/sync-main-20261216/before-notification-format-1797403022061.dump` แล้วใช้ accounts.0019; recreate เฉพาะ web ไม่เปลี่ยนตัวรันงานรายวัน
- ตรวจรอบก่อน push: `python manage.py test apps.core.tests_notification_formatting apps.core.tests_telegram apps.claims.tests_line apps.claims.tests_presentation apps.core.tests_email --noinput` ผ่าน 98 tests (43.299 วินาที, ฐานทดสอบ/จำลองส่ง), `manage.py check` ผ่าน, `makemigrations --check --dry-run` ไม่มีเปลี่ยนแปลง, `git diff --check` ผ่าน; preview desktop/mobile ไม่มีล้นจอ
- จัดส่งผ่าน commit `Make Telegram and LINE field headings bold; document VPS mail cron` บน process-flow และ PR เข้า main ตามคำสั่งผู้ใช้ ไม่ merge/deploy เอง (ยืนยันผล push ในบทสนทนา)

## ข้อกำหนดบังคับก่อนเริ่มงาน (Mandatory Pre-Work SOP)

- **ทุกครั้งก่อนเริ่มงาน (Mandatory Pre-Work SOP):** ต้อง (1) อ่าน `HANDOFF.md`, (2) ดึงและซิงก์โค้ดล่าสุดจาก `origin/main` เข้า branch `Sec1` (`git fetch origin` และ `git merge --ff-only origin/main` / `git pull origin main` พร้อมรัน `manage.py migrate` หากมี migration ใหม่), และ (3) **แจ้งยืนยันสถานะให้ผู้ใช้ทราบทุกครั้งว่าได้อ่าน `HANDOFF.md` และ Pull จาก `main` เรียบร้อยแล้วก่อนเริ่มลงมือพัฒนา**
- **ข้อกำหนดการ Push:** ทำงานและ push เฉพาะ branch `Sec1` (`git push -u origin Sec1`) เท่านั้น ห้าม push เข้า `main` หรือ branch อื่นโดยตรง และตรวจ `git status` เสมอว่าไม่มี `.env`, รหัสผ่าน, ไฟล์ฐานข้อมูล หรือข้อมูลจริงปนเปื้อน

## 15 ธันวาคม 2026 — อัปเกรดระบบรองรับ Central IAM Standard v2.19.0 (Entry-Origin-Aware Manual Logout) และซิงก์ PR #18 (Sec1)

- **1. ซิงก์ `origin/main` (PR #18) เข้า `Sec1` โดยรักษางาน `v2.19.0` ที่ทำค้างไว้:**
  - อ่าน `HANDOFF.md`, stash งาน `v2.19.0` ที่ยังไม่ commit ไว้ชั่วคราว (`git stash push`), รัน `git fetch origin` และ `git merge --ff-only origin/main` เข้า branch `Sec1` (ซิงก์จาก `6b6566d` ไปยัง `81d4570` / PR #18 จาก `origin/main` เรียบร้อย), ตรวจ `.\.venv\Scripts\python.exe manage.py migrate --check` (ผ่าน ไม่มี migration ค้าง), แล้ว `git stash apply` กลับคืนโดยไม่ทับงานจาก PR #18 (`requirements.txt` คง `Django==5.2.20`, `accounts.0019_create_auditor_role`, `url_safety.py`, `security_middleware.py`, `rate_limit.py` ครบถ้วน)
- **2. สรุปการเปลี่ยนแปลง Central IAM Standard v2.19.0 (Entry-Origin-Aware Manual Logout):**
  - เพิ่ม `build_ciam_manual_logout_url()` ใน `apps/accounts/ciam_sso.py` และติดตามต้นทางการเข้าสู่ระบบผ่าน `sso_launch_origin` (`"direct"` vs `"portal"`) ใน `build_sso_authorize_url()`, `exchange_code_and_login()`, `login_view()`, `sso_login_redirect()` และ `sso_start_view()` (รองรับ `?launch=portal` และ state `ciam_launch_*`)
  - ปรับ `logout_view()` ใน `apps/accounts/views.py`:
    - **Local session** (หรือเมื่อปิด SSO / Break-Glass active): กดออกจากระบบกลับ `/login/` โดยตรง
    - **Direct SSO session**: ส่งผ่าน `{ciam_base_url}/api/v1/oauth/logout?full_logout=1&post_logout_redirect_uri=...` เพื่อเพิกถอนทั้ง Spoke และ CIAM แล้วกลับมาที่ `/login/`
    - **Portal-launched SSO session**: ส่งผ่าน `{ciam_base_url}/api/v1/oauth/logout?return_to_portal=1&post_logout_redirect_uri=...`
    - คงพฤติกรรม **Idle Timeout Logout** เดิม (`full_logout=1&reason=idle_timeout`, บันทึก `TO-01`, บังคับ `prompt=login`)
  - อัปเกรด `CIAM_FRAMEWORK_VERSION = "2.19.0"` ใน `apps/core/ciam_agent.py` และอัปเดตเอกสารสถาปัตยกรรม `docs/blueprint/01-architecture.md`, `03-functions-catalog.md`, `04-data-and-api.md`, `05-decisions-and-gotchas.md` (เพิ่ม `ADR-08: Entry-Origin-Aware Logout`) รวมถึงอัปเดตชุดทดสอบใน `apps/accounts/tests_security_ciam.py`, `apps/accounts/tests_owasp_v218.py` และ `apps/core/tests_blueprint.py`
- **3. ผลการทดสอบและตรวจสอบหลังรวมงาน (Windows / SQLite, `.venv\Scripts\python.exe`, Django `5.2.20`):**
  - `.\.venv\Scripts\python.exe manage.py migrate --check`: ผ่าน (ไม่มี migration ค้าง)
  - `.\.venv\Scripts\python.exe manage.py check`: ผ่าน (`System check identified no issues (0 silenced).`)
  - `.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run`: ผ่าน (`No changes detected`)
  - `.\.venv\Scripts\python.exe manage.py test apps.accounts.tests_security_ciam.IdleSessionTimeoutTests apps.accounts.tests_security_ciam.IdleTimeoutV217CoordinatedSsoTests -v 2`: ผ่านครบ **8/8 tests** (`9.926s`) — ครอบคลุม Idle Timeout Middleware, Keepalive, Local/Break-Glass Fallback, Idle Logout (`TO-01` + `full_logout=1`), Manual Logout ทั้ง Local (`/login/`), Direct SSO (`full_logout=1`), Portal SSO (`return_to_portal=1`), `prompt=login`, และ Dialog Attributes
  - `.\.venv\Scripts\python.exe manage.py test apps.accounts.tests_security_ciam.CentralIAMIntegrationTests apps.accounts.tests_security_ciam.ModeCDirectoryAgentTests apps.accounts.tests_owasp_v218 apps.core.tests_blueprint -v 2`: ผ่านครบ **32/32 tests** (`97.342s`)
  - `git diff --check`: ผ่าน (ไม่มี conflict marker หรือ trailing whitespace)
- **4. สถานะ Git, PR #19 และ Production Deploy:**
  - Commit `fcb6436` บน `Sec1` และ Merge PR #19 (`https://github.com/ITWA-PCL/pettycash/pull/19`) เข้า `main` ที่ commit `83f74ad` แล้ว (ซิงก์ `Sec1` ให้ตรง `origin/main` ที่ `83f74ad` เรียบร้อย)
  - `Security & Build Gatekeeper` (`Leaked Secret Scan`, `Dependency Vulnerability Scan`, `Django Tests & Container Build`) ผ่านครบทั้ง 3 ด่าน
  - **Deploy (`Deploy Pettycash #18`):** รอบแรก (Attempt #1) ล้มเหลวที่ `ssh: connect to host ...: Connection timed out` (exit code `255` หลัง `-o ConnectTimeout=20`, โดยฝั่ง VPS SSH เข้าได้ปกติ) จากนั้น Re-run (Attempt #2) **ผ่านสำเร็จ (`37s`)** บน `83f74ad`: `No migrations to apply.`, `19 static files copied to '/app/staticfiles', 166 unmodified.`, `pettycash-web-1 Healthy`, `pettycash-gateway-1 Started`, พร้อมสำรองข้อมูลที่ `/var/www/Pettycash/backups/83f74adfe258ad0a41167f7b926b0f6283e77df8-20261214T181700Z`
- **5. ก้าวต่อไป (Post-Deploy UAT):**
  - ตรวจ Central IAM handshake `v2.19.0` (`/api/auth/sso/config/` / หน้า Central IAM Console) และทดสอบ Entry-Origin-Aware Manual Logout บน Production จริงทั้ง 3 กรณี (Local → `/login/`, Direct SSO → CIAM `full_logout=1` กลับ `/login/`, Portal SSO → CIAM `return_to_portal=1`) รวมถึง Idle Timeout Logout (`TO-01` + `prompt=login`)

## 14 ธันวาคม 2026 — อัปเกรดระบบรองรับ Central IAM Standard v2.18.0 (OWASP API Security Top 10 - 2023) ครบทั้ง 4 เฟส (Sec1)

- **1. ซิงก์ `origin/main` เข้า `Sec1` ก่อนเริ่มพัฒนา:**
  - อ่าน `HANDOFF.md` และรัน `git fetch origin` + `git merge --ff-only origin/main` บน branch `Sec1` แล้ว (อยู่ที่ commit `49ec49d`, `Already up to date.`) และ `manage.py migrate --check` ไม่พบ migration ค้างก่อนเริ่มพัฒนา
- **2. เฟส 1 — Zero-Risk API & Transport Hardening (API2, API3, API8, API10):**
  - ตั้งค่า Security Headers มาตรฐานใน `config/settings.py` และ `deploy/production.py` (`SECURE_CONTENT_TYPE_NOSNIFF = True`, `SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"`, `X_FRAME_OPTIONS = "DENY"` โดยคง `@xframe_options_sameorigin` / `SAMEORIGIN` เฉพาะหน้าพรีวิวไฟล์แนบ, สลิป และตัวอย่างอีเมล) พร้อมรองรับ `DJANGO_TRUSTED_PROXIES`
  - ปิด Redirect อัตโนมัติ (`allow_redirects=False`) ในทุกจุดที่เรียก `requests.get`/`requests.post` ออกภายนอก (`ciam_sso.py`, `ciam_agent.py`, `core/views.py`, `ad_auth.py`, `telegram.py`, `telegram_connection.py`, `line.py`, `line_contacts.py`)
  - ปรับ `ciam_settings_api`, `ciam_test_connection`, `sso_break_glass_toggle` ให้คืน `401`/`403` JSON (ไม่ redirect 302), ตรวจ HTTP Method (`405`), ตรวจตัวเลขผิดพลาด (`400`), ไม่เปิดเผย exception ดิบกลับ Client และรองรับการอัปเดต `ciam_ad_gateway_url`
  - เพิ่ม `Cache-Control: no-store` บนเส้นทาง Login/Auth/CIAM Settings/Directory, แก้ Open Redirect ใน `mark_notifications_read`/`notification_open` และ `sso_authorize_url_view` (`_is_allowed_sso_redirect_uri`), เพิ่ม `TransactionLog` (`export_server_configuration`) เมื่อดาวน์โหลด `production.env`, ยกเว้น `/line/webhook/` ใน `IdleTimeoutMiddleware` และ `PasswordRotationMiddleware`, และเพิ่ม `apps/core/error_handlers.py` + `templates/{403,404,500}.html`
- **3. เฟส 2 — SSRF Blocker, JSON 2 MB Cap, Scoped Rate Limiting & Pagination Cap (API4, API6, API7):**
  - สร้าง `apps/core/url_safety.py` (`validate_outbound_url`, `validate_outbound_host`) บล็อก Cloud Metadata / Link-Local (`169.254.0.0/16`, `fe80::/10`, `fd00:ec2::254`, `metadata.google.internal`) และ Embedded Credentials โดยยังคงอนุญาต Internal LAN/Docker สำหรับ `ciam_base_url` / `ad_gateway_url`, บังคับ Strict Public HTTPS สำหรับ `public_base_url`, และตรวจ Origin ของ `jwks_uri` ใน `ciam_test_connection`
  - สร้าง `apps/core/security_middleware.py`: `JsonPayloadLimitMiddleware` จำกัดขนาด body `<= 2 MB` (`HTTP 413`) เฉพาะ `/api/`, `/telegram/webhook/`, `/line/webhook/` (ไม่กระทบไฟล์แนบ `multipart/form-data`) และ `AdminLoginRateLimitMiddleware` คุม `POST /admin/login/`
  - สร้าง `apps/accounts/rate_limit.py` (`@rate_limit`, `reset_all_rate_limits`) คุมความถี่ SSO (`/api/v1/auth/login-challenge`, `/api/auth/sso/authorize-url/`, `/auth/sso/login/`, `/auth/start/`, `/auth/sso/callback/`), ทดสอบส่งข้อความ/เมล (`email_test`, `line_webhook.test_message`, `telegram_test_message`, `ciam_test_connection`, `ciam_sync_now`), และ Export (`claim_export`, `system_blueprint_export_api`) โดยคง 3-tuple signature ของ `verify_bot_defense` เดิมไว้ครบ
  - จำกัด Pagination ใน `apps/core/pagination.py` (`MAX_PAGE_SIZE = 100`, แปลง `?page_size=all` เป็น `100`) + `templates/components/table_pagination.html`, จำกัด `line_contacts.py` `<= 100`, และเพิ่ม optional `?limit=`/`?offset=` ใน `GET /api/v1/directory/accounts` (คงค่า default ส่งทั้งหมดเพื่อไม่ให้กระทบ CIAM 04:00 AM Reconciliation)
- **4. เฟส 3 — Role `AUDITOR` (Read-Only), Break-Glass Audit/Alert, M2M Timestamp & Responsive Login (API5, หมวด C, 5.1, 5.2):**
  - เพิ่ม Role `AUDITOR` (`"ผู้ตรวจสอบ"`) ใน `apps/accounts/roles.py` และสร้าง/apply migration `apps/accounts/migrations/0019_create_auditor_role.py`, เพิ่ม `can_view_audit_and_blueprint(user)` ให้เข้าดูแบบ Read-Only GET ได้เฉพาะ Blueprint, `system_overview`, `system_web_health`, และ `admin_operations` (ห้าม `POST` -> `403`, ซ่อนปุ่มแก้ไขใน `admin_operations.html`, แสดงการ์ด Read-Only ใน `dashboard.html`) และกันไม่ให้ `ciam_agent.py` auto-provision สิทธิ์ `AUDITOR`/`SUPER_ADMIN`
  - ปรับ `system_settings` ให้บันทึก `TransactionLog` (`BG-01` / `toggle_break_glass`) และส่งแจ้งเตือน Telegram เมื่อสลับ Break-Glass จากหน้าเว็บเหมือน API, เพิ่มตรวจ `X-Request-Timestamp` (`<= 300s`) ใน `_verify_ciam_management_access` เมื่อส่ง header มา, และจัดลำดับ CSS บนมือถือ (`<= 720px`) ใน `static/css/app.css` (`app.css?v=20261214-01` ใน `templates/base.html`) ให้ปุ่ม SSO ย้ายมาอยู่ใต้ฟอร์มหลักโดยคงปุ่มเดียวและ JS เดิม
- **5. เฟส 4 — API Inventory, Handshake `v2.18.0`, Security Tests & Docs-as-Code (API9):**
  - อัปเกรด `CIAM_FRAMEWORK_VERSION = "2.18.0"` (`apps/core/ciam_agent.py`), อัปเดต `docs/blueprint/01-architecture.md` ถึง `05-decisions-and-gotchas.md` (รวม API Inventory `ACTIVE`/`DEPRECATED` ครบทุก Route, `AUDITOR` RBAC, ADR-07, Zero Secrets)
  - เพิ่มชุดทดสอบ `apps/accounts/tests_owasp_v218.py` (10 tests ครอบคลุม API1–API10) โดยใช้ `secrets.token_hex(...)` สร้างค่าทดสอบชั่วคราวขณะรัน (ไม่มี secret-like literal ในซอร์สโค้ดเพื่อให้ผ่าน Gitleaks)
- **6. แพตช์ความปลอดภัย CI Gatekeeper (Trivy & Gitleaks บน PR #18):**
  - อัปเกรด `Django==5.2.17` เป็น `Django==5.2.20` ใน `requirements.txt` (และอัปเดตเอกสาร `docs/blueprint/01-architecture.md`) เพื่อปิดช่องโหว่ CVE-2026-132092 (Critical) และ CVE-2026-124827 (High) ในสาย 5.2
  - แก้ค่าคงที่ทดสอบใน `apps/accounts/tests_owasp_v218.py` ให้สุ่มด้วย `secrets.token_hex(...)` ขณะรันและใช้ค่าเดียวกันใน config/request ที่ทดสอบ (ไม่เพิ่ม allowlist) พร้อม amend commit บน `Sec1` (`--force-with-lease`) ให้ประวัติ PR #18 สะอาดต่อการสแกน Gitleaks
- **ผลการทดสอบและตรวจสอบหลังแก้ไขทั้งหมด (Windows / SQLite, `.venv\Scripts\python.exe`, Django `5.2.20`, commit `6b6566d` และ push ขึ้น `origin/Sec1` สำหรับ PR #18 แล้ว):**
  - `.\.venv\Scripts\python.exe manage.py migrate`: apply `accounts.0019_create_auditor_role` สำเร็จ (`OK`)
  - `.\.venv\Scripts\python.exe manage.py check`: ผ่าน (`0 issues`)
  - `.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run`: ผ่าน (`No changes detected`)
  - `.\.venv\Scripts\python.exe manage.py test apps.accounts.tests_owasp_v218 apps.core.tests_blueprint -v 2`: ผ่านครบ **13/13 tests** (`119.163s`)
  - `.\.venv\Scripts\python.exe manage.py test apps.accounts apps.core -v 2`: ผ่านครบ **263/263 tests** (`453.399s`)
  - `.\.venv\Scripts\python.exe manage.py test apps.claims -v 2` (รันก่อนปรับ Django 5.2.20 / สุ่มค่า test fixture): ผ่าน **282/287 tests** (`532.790s`) โดย 5 errors เป็นข้อจำกัดเดิมของ Windows/SQLite เท่านั้น (`PermissionError: [WinError 32]` Temp PDF cleanup 2 เคส และ `sqlite3.OperationalError: database table is locked` ใน ThreadPoolExecutor concurrency tests 3 เคส — ไม่มี regression ในโค้ดธุรกิจ)
  - `git diff --check`: ผ่าน (ไม่มี conflict marker หรือ trailing whitespace)
- **ก้าวต่อไป (Next Steps):**
  1. ตรวจสอบผล GitHub Actions (`Leaked Secret Scan` / Gitleaks, `Dependency Vulnerability Scan` / Trivy, และ `Django Tests & Container Build` บน PostgreSQL 17) บน PR #18 หลัง commit `6b6566d` ให้ผ่านครบทั้ง 3 ด่านก่อน Merge
  2. หลัง Merge เข้า `main` และ Deploy บน VPS ให้รัน `manage.py migrate` เพื่อ apply `accounts.0019_create_auditor_role` (สร้างกลุ่ม Role `ผู้ตรวจสอบ` / `AUDITOR`)
  3. ตรวจสอบหลัง Deploy: หน้า Central IAM Console แสดงเวอร์ชัน `v2.18.0`, ทดสอบสิทธิ์ Read-Only ของ Role `ผู้ตรวจสอบ`, ทดสอบหน้าพรีวิวไฟล์แนบ/สลิป/อีเมล (`SAMEORIGIN`), และพิจารณาตั้ง `DJANGO_TRUSTED_PROXIES` ใน `production.env` บน VPS หากต้องการให้ `extract_client_ip()` สกัด IP ผู้ใช้งานจริงหลัง Traefik/NGINX

## 11 ธันวาคม 2026 — ผู้ใช้อนุมัติ push ชุด LINE/SMTP/หน้าจอ

- คำสั่งล่าสุด “push เลย ... ต้องไปปรับแก้ตรงไหนบ้าง บอกก่อนๆ” แจ้งก่อนทำแล้วว่าหลังmerge/deployต้องสำรอง/migrateฐานVPSเดิม รักษาSecretKey ตั้งSMTP/อีเมลผู้ใช้ในเว็บVPS เปิดตัวรันตามเวลา และLINEต้องเลือกWebhookให้ถูกenvironment อนุมัติเฉพาะส่งprocess-flow/PR ไม่merge/deploy/เปลี่ยนVPSเอง ข้อความห้ามpushด้านล่างเป็นประวัติก่อนคำอนุมัตินี้
- git fetch เดิมถูกจำกัด refspecเฉพาะprocess-flow จึงfetch mainตรง พบmainจริง60239ca (CIAMv2.16.0จากหัวหน้า PR15; PR14เดิมmergedแล้ว) เก็บงานทั้งชุดในstashก่อน fast-forward localprocess-flowไปmain แล้วapplyกลับ ไม่forcepush/ไม่ทับงานหัวหน้า เก็บstashเป็นสำเนา
- รวมconflict5ไฟล์โดยรักษาทั้งสองฝั่ง: coremodels auditlabels, baseCSS/idle-timeout/LINE/date assets, genericsettingsloop, handoff/memory คงCIAM HMAC challenge/session/IPaudit/blueprintและNGINX1.30.7 เพิ่มcore0034_merge_ciam_line_smtpเชื่อมCIAM0030กับLINE/SMTP0033 โดยไม่เปลี่ยนmigrationที่VPSใช้แล้ว
- backup PostgreSQL localก่อนใช้CIAM0030อยู่ output/sync-main-20261211/before-ciam-sync-1796953242377.dump 150058bytes ไม่อยู่Git applyCIAM0030และmerge0034localผ่าน ไม่มีการย้าย/แก้ฐานVPS อัปเดตdocs/blueprintทั้ง5ไฟล์ตามงานจริง BranchSec1ในAGENTSที่หัวหน้าเพิ่มเป็นSOPSecurity แต่ตามคำสั่ง/ข้อตกลงFlowของผู้ใช้ยังส่งprocess-flow ไม่แก้AGENTS
- ผลล่าสุดหลังรวม: `python manage.py test --noinput` ผ่าน535tests162.997วินาที, `check`0issues, `makemigrations --check --dry-run`ไม่มีค้าง; UIemail+preview/LINEcontacts/5หน้าปฏิทิน1440/390/320lightdarkผ่าน อ่านDBอย่างเดียวและmockข้อความ ไม่ส่งSMTP/LINE/TGจริง Secret-pattern scanไม่พบtokenจริง/กุญแจในชุดส่ง ไม่รวม.env,DB/media,output
- หลังนำขึ้นจริงต้องรันmigrateทั้งหมดรวมcore0034 ไม่แก้DBย้อนหลัง ค่าSMTP/OA mappingในlocalไม่ตามGit รายวันยังdefaultปิด ต้องกรอกค่าและtestemailหนึ่งฉบับก่อนเปิด พร้อมตัวรันVPSที่ยังไม่มีตามผลตรวจล่าสุด การเพิ่มsourceลงGitไม่เปิดWebhookหรือตัวรันให้เอง

## 11 ธันวาคม 2026 — ตรวจซ้ำก่อน UAT ยังไม่ push

- ผู้ใช้ขอทดสอบงานที่แก้ไว้ ตรวจใน local เท่านั้น ไม่แก้ source ธุรกิจ/ข้อมูลคำขอ ไม่ส่งข้อความจริง ไม่ push/merge/deploy/เปลี่ยน VPS หรือ Webhook
- Docker local web/db/redis/daily-reminders/log-cleanup running; PostgreSQL healthy ตรวจ Django check ผ่าน migrate --check บน web จริงไม่ค้าง อ่าน log ช่วง15นาทีพบ0 traceback/OperationalError/ProgrammingError/IntegrityError/HTTP500/อ่านค่าลับไม่ได้ (ไม่พิมพ์ log ดิบ)
- ทดสอบชุดเต็ม PostgreSQL ผ่าน525เคส163.351วินาที ใช้ test DB และ mock การส่งภายนอก ครอบคลุมLINEข้อความสั้น/3ปุ่ม/ส่งกลับเหตุผลย้อนกลับ/กันกดซ้ำ/ลำดับ ผจก.บัญชีก่อนCFO และอีเมลแยกบุคคล/หลายBudget/ผู้ไม่มีเมล/ส่งซ้ำ/secret/สิทธิ์
- Browser QA จากหน้าจริงที่เรนเดอร์แบบ read-only/network blocked: email settings+preview และform/list/queue/audit/monitor พร้อมปฏิทิน และ LINE settings/user controls ผ่าน1440/390/320ทั้งlight/dark เลือก/ค้นหา/refreshรายชื่อLINEและguardอีเมลยังผ่าน diffcheckผ่าน มีเพียงคำเตือนCRLFเดิม
- Read-only readiness: LINEตั้งค่าครบ, SMTPยังไม่ครบและสวิตช์ส่งอีเมลหลักปิดอยู่ (รายบุคคลเปิด) ตัวรันlocalตรวจงานวันนี้แล้ว มีงานค้าง2ใบ ผู้รับผิดชอบactive2คน อีเมลยังว่างหรือไม่ถูกต้องทั้ง2คน ไม่พิมพ์อีเมล/credentialออกมา หน้าlogin/root/email settingsตอบ200ผ่านlogin gate; LINE webhook GET405ตามที่ต้องPOST ไม่ได้ทดสอบส่งหรือcallbackจริงวันนี้
- เหลือUAT: เติมSMTPในเว็บlocalและอีเมลของผู้รับที่มีงาน แล้วผู้ใช้กดส่งทดสอบหนึ่งฉบับ ตรวจInbox/Spam/ลิงก์และเนื้อหา ก่อนลองตามเวลา/LINEจริงและค่อยอนุมัติpush ปัญหาที่เหลือเป็นค่าที่ยังไม่กรอก ไม่พบโค้ดเสียจากรอบนี้ VPSยังไม่ได้ตรวจ/แก้วันนี้

## ปิดงาน 10 ธันวาคม 2026 — พรุ่งนี้เทสก่อน ค่อยรอคำสั่ง push

- ผู้ใช้ขอสรุปงานทั้งหมดและพักวันนี้ จะทดสอบ 11 ธันวาคมแล้วค่อย push ยังไม่อนุมัติให้ push อัตโนมัติ ห้าม commit/push/merge/deploy/ย้าย Webhook หรือเปิดบริการ VPS ก่อนสั่งใหม่
- งานค้างยังไม่ขึ้น Git ทั้งชุด: LINE OA/เลือกผูกผู้ใช้หลังเพิ่มเพื่อน, LINE ขออนุมัติสั้น/ตอบรับสั้น/3ปุ่มตามตัวอย่างใหม่, หัว WA Petty Cash ทั้งLINE/TG, job_title ในโปรไฟล์, ประวัติล่าสุดก่อน/ชื่อวงเล็บระดับตำแหน่ง/วันที่dd/mm/yyyyค.ศ.+ปฏิทินภาษาไทย และSMTPตั้งค่า/preview/test/ส่งงานรายบุคคล+สรุปรวมเพิ่มเติม
- ผลรวมล่าสุด525testsผ่าน162.883วินาที migration/diff checkผ่าน หน้าตั้งค่าอีเมลและpreviewคอม/มือถือสว่าง-มืดผ่าน ไม่มีส่งSMTPจริง ไม่ได้เปลี่ยนฐาน/ข้อมูลจริง/บริการVPS เก็บ source+docsไว้local
- UATพรุ่งนี้: (1) กรอกSMTPจริงในlocalแล้วส่งtestไปอีเมลตน1ฉบับ ตรวจInbox/Spam/ภาษาไทย/ลิงก์ถูกคำขอ (2) preview/testแยกผู้ขอ หัวหน้า ผจก.บัญชี CFO บัญชี และหลายBudget ต้องเฉพาะงานตน/ตามขั้น ผจก.บัญชีก่อนCFO (3) ไม่มีงานไม่ส่ง ไม่มีเมลขึ้นชื่อให้แก้ ตั้งเวลารายวันและเช็กไม่ส่งซ้ำ/ผู้รับสรุปรวมตามที่เลือก (4) LINEข้อความสั้น3ปุ่ม ผลตอบรับหลังอนุมัติ เหตุผลส่งกลับ/ย้อนกลับ job_titleCOO และหัวWAในTG (5) ประวัติใหม่บนสุด/ชื่อกับตำแหน่ง/วันเดือนปีค.ศ.ในหน้าและตัวกรอง
- หลังUATผ่านค่อยสั่งpush ส่วนนำขึ้นVPSต้องสำรอง/migrateฐานเดิม/กรอกSMTPในเว็บVPSเอง และเปิดตัวรันตามเวลาด้วยผู้ดูแล (VPSตรวจล่าสุดไม่มีdaily-reminders) การpushอย่างเดียวไม่ย้ายค่าDBlocalหรือเปิดscheduler ปุ่มLINEเก่าไม่เปลี่ยนข้อความย้อนหลัง PWA/ตัวเลขไอคอนมือถือยังพักไว้ ไม่ได้ทำ

## 10 ธันวาคม 2026 — เพิ่มอีเมลงานค้างรายบุคคลตามโปรไฟล์ (ยังไม่ push)

- ผู้ใช้เปลี่ยนความต้องการเพิ่มเติมจากสรุปรวมอย่างเดียว ยืนยันให้ส่งงานค้างของแต่ละคนตามอีเมลในโปรไฟล์ด้วย จึงเพิ่มรายบุคคลโดยคงสรุปรวมเป็นผู้รับเพิ่มเติมที่เลือกได้ ไม่ส่งแจ้งเตือนรายวันทาง Telegram/LINE และไม่เปลี่ยนข้อความแจ้งตาม flow
- เพิ่มสวิตช์ email_digest_personal_enabled defaultTrue ภายใต้สวิตช์หลัก defaultFalse ผู้รับสรุปรวมเว้นว่างได้ถ้าเปิดรายบุคคล ถ้าปิดต้องมีผู้รับภาพรวม รายบุคคลรวมงานตนฉบับเดียวต่อวัน ไม่มีงาน/บัญชีปิดใช้งานไม่ส่ง
- รวบรวมคนที่ค้างจากสถานะปัจจุบัน: ผู้ขอสำหรับแบบร่าง/ส่งกลับ/รับเงิน/เคลียร์ หัวหน้า/ผู้บริหารตามที่ผูก ผจก.บัญชีแล้ว CFO ตามลำดับ จ่าย/ตรวจยอดถึงเจ้าหน้าที่บัญชี Budget ถึงผู้อนุมัติที่ยังไม่กดแต่ละฝ่าย รวมเฉพาะยอด Budget ที่คนนั้นอนุมัติ CFO รับทราบเป็นงานแยกจากอนุมัติ รวมใบที่ปิดแล้วแต่ยังค้างรับทราบตามสิทธิ์เดิม
- แยก routing helper apps/claims/pending_work.py คง alias responsible_user ใน command เพื่อรักษาผู้เรียกเดิม Context รายบุคคลกรองตาม user.pk ไม่มีข้อมูลใบอื่น ไม่มีการเปลี่ยน claim/status/ยอดหรือสิทธิ์จากการส่ง
- EmailDigestDelivery.scope แยก SUMMARY กับ USER:id กันสรุปรวม/รายบุคคลและสองบัญชีอีเมลเดียวกันทับกัน ผู้ที่บันทึกว่าส่งสำเร็จไม่ส่งซ้ำแม้เปลี่ยนเมลระหว่าง retry เพิ่ม missing_email_users ใน run แสดงชื่อ/สาเหตุ/ลิงก์แก้ผู้ใช้บนเว็บ ไม่ fallback ไปส่งให้คนอื่น แก้โปรไฟล์แล้ว retry ได้เฉพาะคนที่ยังไม่ได้รับ
- เพิ่มตัวเลือกค้นหาผู้ใช้สำหรับ preview/test โดย admin เท่านั้น ทดสอบยังส่งอีเมลเดียวที่กรอก ไม่ส่งอัตโนมัติไปผู้ใช้ที่เลือก ไม่มีผลรอบจริง ตรวจค่า user id ไม่ถูกต้องเป็น404 ไม่เปิดข้อมูลผู้ใช้อื่นผ่านบัญชีทั่วไป
- มี core0033 apply local แล้ว เก็บประวัติ scope เดิมเป็น SUMMARY ไม่ลบรายการเดิม ยังไม่กรอกSMTPจริง ไม่ส่งข้อความจริง ไม่ commit/push/merge/deploy/แก้VPSหรือWebhook ชุดเฉพาะ51testsผ่าน และชุดเต็ม525 testsผ่าน162.883วินาที รวมเคสเปลี่ยนเมลระหว่างretry Migration checkไม่มีค้าง/diffcheckผ่าน Browser QA settings+preview1440/390/320 light/darkผ่าน ไม่มีล้นจอ ปุ่มguardใช้ได้หลังเพิ่มdropdownค้นหา เปิดภาพมือถือเช็กแล้ว

## 10 ธันวาคม 2026 — SMTP สรุปงานค้างทำแล้วใน local (ยังไม่ push)

- ผู้ใช้สั่งทำ SMTP ต่อและยืนยัน 2 ข้อ: ส่งสรุปรวมเฉพาะอีเมลผู้รับที่ตั้งค่าไว้ ไม่ส่งรายบุคคลจากโปรไฟล์ และใช้อีเมลแทนรายวัน Telegram/LINE เท่านั้น ข้อความตาม flow อนุมัติเดิมไม่เปลี่ยน งานรอทำ SMTP ในหัวข้อก่อนหน้าถูกดำเนินการในรอบนี้แล้ว
- เพิ่มหน้า `/settings/system/email/` ลิงก์จากตั้งค่าระบบ แยกตั้งค่าเปิด/ปิด เวลาไทย ผู้รับไม่เกิน50 (comma/semicolon/newline dedup) ชื่อ/อีเมลผู้ส่ง SMTP host/port/STARTTLS/SSL/NONE สำหรับ relay, username, encrypted password เว้นว่างเก็บเดิม ไม่ echo กลับ ไม่ส่งเมื่อบันทึก แสดงสถานะ SMTP/heartbeatตัวรัน/รอบล่าสุด/สำเร็จ-ล้มเหลว/กำหนดรอบถัดไป
- ดูตัวอย่าง `/settings/system/email/preview/` เฉพาะแอดมิน GET no-store CSP ไม่ส่งข้อความ ปุ่ม POST `/settings/system/email/test/` มีCSRF ส่งสรุป [ทดสอบ] ไปอีเมลเดียวที่กรอก ไม่ส่งหาผู้รับทั้งหมด ไม่กินรอบรายวัน ไม่เปลี่ยนคำขอ ถ้าแก้ค่าตั้งแล้วยังไม่บันทึก JSจะปิดปุ่มทดสอบเพื่อไม่ใช้ค่าเก่าโดยเงียบๆ
- Backend SMTP explicit Django EmailBackend ไม่ใช้ค่ารหัสผ่าน .env ส่งแบบmultipart plain/HTML แยกฉบับต่อผู้รับ timeout10วินาที จัดประเภท error แบบไม่เก็บ exception/รหัสผ่านดิบ มี audit UPDATE_EMAIL_SETTINGS/TEST_EMAIL/DAILY_EMAIL_DIGEST สถานะสำเร็จหมายถึงServerรับ ไม่ใช่ยืนยันอ่าน/เข้ากล่อง Inbox
- `send_daily_pending_reminders` ชื่อเดิมเพื่อใช้กับ Composeเดิม เปลี่ยนเป็น SMTP ไม่มีรายวัน Telegram/LINE แม้สวิตช์SMTPปิด (ไม่ fallback) คง responsible_user helper เพราะ tests/flowเก่าเรียก ใช้เวลา/วันที่ Asia/Bangkok ตรวจทุก5นาทีตามตัวรันเดิม อัปเดตheartbeatแม้ปิดSMTP ปุ่มเปิดในเว็บไม่เริ่มcontainerเอง
- มี core0032 เพิ่มช่องตั้งค่า (defaultปิด), EmailDigestRun uniqueวัน, EmailDigestDelivery uniqueวัน+ผู้รับ lock transaction ระหว่างส่ง กันสองschedulerชนกัน ผู้รับที่บันทึกสำเร็จแล้วไม่ส่งซ้ำแม้ --force รอบไม่สำเร็จ/บางส่วน retry เฉพาะคนที่ยังไม่สำเร็จ ตัวอย่างส่งทุกสถานะไม่ใช่ terminal รวมรอ Budget และ CFO แยกรอบ ถูกเก่าสุด100ใบ/นับครบทุกใบ มีลิงก์คำขอถูกIDตามpublicURL อ่านคำขอต้องสิทธิ์เดิม
- apply migration local แล้ว ไม่กรอก SMTPจริง ไม่ส่งอีเมล/Telegram/LINEจริง ไม่แก้VPS/เปิดบริการ/ย้ายWebhook/commit/push/merge/deploy ค่าSMTPในlocalไม่ตามGit เมื่อขึ้นVPSต้องmigrateฐานเดิม/กรอกค่าบนเว็บจริง และให้ผู้ดูแลเปิดตัวรัน (ยังค้างตามสถานะVPSที่ตรวจไว้)
- ผล: ชุดเฉพาะ65เคสผ่าน ชุดเต็ม512 tests ผ่าน151.364วินาที migration checkไม่มีค้าง diff checkผ่าน Browser QA6ขนาด/ธีม(1440/390/320 light/dark) settings+preview ไม่มีล้นจอ รหัสไม่แสดง ปุ่มguardแก้ค่า และลิงก์ตั้งค่าระบบถูกต้อง เปิดภาพdesktop/mobileตรวจแล้ว เอกสาร SMTP-SETUP.md มีขั้นใช้งานและข้อจำกัด retry SMTP

## 10 ธันวาคม 2026 — LINE ตามตัวอย่างผู้ใช้ / ชื่อตำแหน่ง / SMTP รอทำ (ยังไม่ push)

- ผู้ใช้ให้พักการเปิด scheduler บน VPS หลังตรวจด้วยคำสั่งอ่านอย่างเดียวพบ PC_SCHEDULERS_ENABLED ไม่ได้กำหนด และไม่มี daily-reminders container ไฟล์ Compose จริงอยู่ release 60239ca49d34b927d5f752196e49275ef0ca2232-20261209T053751Z ไม่ได้แก้ค่าหรือเปิดบริการ VPS
- ผู้ใช้ต้องการแจ้งเตือนรายวันทางอีเมล SMTP พร้อมหน้าตั้งค่า อ้างอิงรูป CIAM (เปิด/ปิด เวลา ผู้รับ From SMTP host/port/TLS/username/password preview/test/status) ให้ทำ LINE ก่อน จึงยังไม่พัฒนา SMTP และยังไม่เปิดงานตามเวลาหรือส่งอีเมลจริง การเปลี่ยนช่องทางอย่างเดียวไม่สร้างตัวรันตามเวลาบน VPS ต้องจัดการเมื่อทำงานอีเมล
- ตัวอย่าง LINE ล่าสุดแทนตัวอย่างย่อที่เสนอไปก่อน: หัว WA Petty Cash, วัน/เดือน/ปี ค.ศ. เวลา, มีคำขอรอดำเนินการ แล้วแสดงเฉพาะขออนุมัติจาก: คุณชื่อ (ชื่อตำแหน่ง), เลขที่ขอ, วัตถุประสงค์, ยอดขอเบิก, ประเภท ไม่มีรายละเอียดเดือน/สถานที่/รายการ/ยอดสะสม/ผู้ผ่านอนุมัติ/สถานะหรือปุ่มดูเว็บบนการ์ดขออนุมัติ LINE
- ใช้ยอดตาม scope เดิมสำหรับ Budget owner/ยอดใช้จริง ไม่เปลี่ยนยอดหรือ snapshot/กฎ CFO ใช้รูปแบบสั้นเฉพาะผู้รับที่ can_approve และไม่ใช่ CFO รับทราบ ข้อความอื่นยังคงรายละเอียดเดิม Telegram ส่วนตัว/กลุ่มยังมีข้อมูลเดิม เปลี่ยนเพียงหัวเป็น WA Petty Cash
- LINE ขออนุมัติเหลือ 3 ปุ่มตามสิทธิ์เดิม (กรณีส่วนต่างยังคงชุดปุ่มที่ flow อนุญาต) เมนูส่งกลับ/ไม่อนุมัติเลือกเหตุผล 3 ข้อและย้อนกลับได้ ไม่มีปุ่มดูเว็บในเมนู ปรับชื่อปุ่มให้สั้นพอไม่ตัดคำไทย เหตุผลที่บันทึกยังเป็นชุดเดียวกับ Telegram
- หลังอนุมัติ LINE ตอบ WA Petty Cash + วันเวลา + คำขอ: เลขที่ + ได้ทำการอนุมัติเรียบร้อยแล้ว ไม่มีรายละเอียดผู้กด/สถานะ/ปุ่มเว็บ เหตุการณ์ที่ไม่สำเร็จ/ไม่อนุมัติ/ส่งกลับ/รับเงินยังใช้ผลลัพธ์จริง ไม่แสดงว่าสำเร็จแทนข้อผิดพลาด คงบันทึก audit/กันกดซ้ำ/ตรวจตัวตนและสิทธิ์
- ผู้ใช้ยืนยันเพิ่มช่องชื่อตำแหน่งในโปรไฟล์ เพิ่ม User.job_title ไม่บังคับ 150 ตัวอักษร ในสร้าง/แก้ไขผู้ใช้ โปรไฟล์ และ Django admin ใช้กับวงเล็บของ LINE ก่อน ถ้าว่างใช้ position_level เดิม ไม่เปลี่ยน name_with_position ทั่วระบบ/กลุ่มสิทธิ์/ระดับตำแหน่ง/สายอนุมัติ มี accounts0018_user_job_title apply local แล้ว
- ยังห้าม commit/push/merge/deploy/เปลี่ยน Webhook จนกว่าผู้ใช้สั่ง ไม่ส่ง LINE/Telegram จริงระหว่างแก้ ข้อความใหม่มีผลเฉพาะข้อความที่ส่งหลังใช้โค้ดใหม่ ไม่แก้การ์ดเก่าที่ส่งไปแล้ว
- ตรวจชุดเต็ม PostgreSQL local ผ่าน 498 tests (156.345 วินาที) รวมข้อความตามตัวอย่าง/3 ปุ่ม/เมนูเหตุผลและย้อนกลับ/ผลตอบรับสั้น/job_title ไม่เปลี่ยนสิทธิ์/Telegram ยังครบ/flow เดิม ทดสอบแยกฐานและ mock การส่งข้อความ ไม่มีส่งจริง makemigrations --check --dry-run ไม่มีค้าง และ git diff --check ผ่าน (มีเพียงคำเตือน CRLF เดิม)

## 9 ธันวาคม 2026 — ระบบเริ่มทดสอบจริงบน VPS / ยังห้าม push

- ผู้ใช้แจ้งว่าระบบเริ่มเทสจริงแล้ว สอบถามผลกระทบหากpush และย้ำ “ยังไม่ต้องนะ รอฉันสั่ง” จึงยังไม่commit/push/merge/deploy/ย้ายWebhook ห้ามถือว่าไฟล์หรือคำขอบนVPSเป็นข้อมูลทดสอบที่ล้างได้ อัปเดตโดยใช้ฐาน/ไฟล์แนบVPSเดิม
- ตรวจ migration ที่ค้าง: accounts0016เพิ่มLINE ID/ช่องทาง (default Telegram), accounts0017เปลี่ยนchoice label, claims0029สร้างprompt/receipt, core0030เพิ่มcredentials/line_enabled(defaultfalse), core0031สร้างcontact ไม่มีdelete/data-reset/ย้ายสถานะคำขอ
- ตาม workflow ในcheckout: pushprocess-flowรันsecurity/buildgate; deploymentทำบนmainเมื่อ PETTYCASH_AUTODEPLOY_ENABLED=true พร้อมenvironmentapprovalตามการตั้งGitHub ยังไม่ได้อ่านค่าตัวแปรจริงหรือเซิร์ฟเวอร์VPSรอบนี้ จึงไม่รับประกันการdeployจริงจากเพียงผลlocal
- deploy/deploy.shในrepoมีขั้นหยุดweb/gateway/jobs สำรองDBและmedia ตรวจmigrationplan รันmigrate/collectstaticแล้วstart/readiness ก่อนปล่อยjobs ถ้าผิดหลังหยุดอาจต้องกู้บริการด้วยคน ไม่auto rollbackDB ต้องตรวจlauncherที่ติดตั้งจริงและนัดช่วงอัปเดตเมื่อมีอนุมัติ ไม่รันรอบนี้

## 9 ธันวาคม 2026 — พักงานแจ้งเตือนมือถือ/PWA และตัวเลขบนไอคอน

- ผู้ใช้สอบถาม Push notification และตัวเลขบนไอคอนที่ปัก Home ต้องการทั้ง iPhone/Android ตรวจแล้วโค้ดปัจจุบันมี apple-touch-icon แต่ยังไม่มี manifest/service worker/Web Push/Badging
- อธิบายแนวทางใช้จำนวนยังไม่อ่านจากกระดิ่งเดิม โดย iPhone Home Screen iOS16.4+ รองรับตัวเลขเมื่ออนุญาตแจ้งเตือน Android รองรับ Push แต่ badge อาจเป็นจุด/ขึ้นกับระบบเครื่อง ไม่รับประกันตัวเลขตรงกระดิ่งทุกเครื่อง ต้องตรวจปิดแอป/อ่านแล้วลดจำนวน/สลับบัญชีเมื่อทำจริง
- ผู้ใช้สั่ง “เดี๋ยวค่อยดีกว่า อันนี้ติดไว้นะ” จึงเก็บเป็น backlog ยังไม่พัฒนา PWA ไม่เพิ่ม dependency/schema/กุญแจ ไม่ subscribe อุปกรณ์ ไม่ส่ง Push และยังห้าม push Git/PR/deploy งานที่ค้างทั้งหมดจนกว่าจะสั่งใหม่

## 9 ธันวาคม 2026 — ประวัติล่าสุดก่อน / ชื่อพร้อมตำแหน่ง / วันที่แบบวันเดือนปี ค.ศ. (ยังไม่ push)

- ผู้ใช้ให้แก้4ข้อ: ประวัติการดำเนินการล่าสุดอยู่บนสุด, ชื่อผู้เกี่ยวข้องวงเล็บระดับตำแหน่ง, dropdownผู้อนุมัติใส่ตำแหน่ง และตรวจวันที่ทั้งระบบ ผู้ใช้ยืนยันรูปแบบ “09/12/2026 — วัน/เดือน/ปี ค.ศ.” งาน LINE ที่ค้างยังอยู่ครบ ไม่commit/push/PR/deploy/ย้ายWebhook/ส่งข้อความจริง
- หน้ารายละเอียดเรียงเฉพาะ display_history ตาม created_at/pk จากใหม่ไปเก่า คง ClaimApproval.Meta.ordering เดิมที่ธุรกิจใช้ ไม่เปลี่ยนขั้นอนุมัติหรือข้อมูลย้อนหลัง
- เพิ่ม User.name_with_position ดึงชื่อจริงหรือusernameและget_position_level_display เปลี่ยนป้าย MANAGER เป็น “ผู้จัดการ” ใช้กับผู้ขอ/ผู้อนุมัติ/บัญชี/CFO/เจ้าของBudgetในรายละเอียด และdropdownสายอนุมัติ/ตัวเลือกผู้อนุมัติBudget มีaccounts0017เปลี่ยนเฉพาะchoice label apply localแล้ว ไม่เปลี่ยนค่าระดับตำแหน่งในDB
- วันที่หน้าใช้งานเต็มรูปแบบแสดงdd/mm/yyyy ค.ศ. รวมเวลา24ชั่วโมงเมื่อเป็นtimestamp แก้วันที่สร้าง/ไฟล์/ประวัติ/ติดตามคำขอ/แจ้งเตือน/ใบอ้างอิง และข้อความ Telegram/LINE ใหม่เป็นค.ศ. รูปแบบ Excelวันที่เป็นdd/mm/yyyyเดิมถูกอยู่แล้ว ไม่เปลี่ยนข้อมูล native date ในExcel
- ย้ายปฏิทินวันจากinlineในclaim_formเป็น static/js/date-picker.js + css/date-picker.css ใช้ร่วมกันทุกช่องวันรวมกรองคำขอ/คิวอนุมัติ/monitor/log ชื่อเดือนภาษาไทย ปีค.ศ. รองรับพิมพ์8หลักแล้วจัดslash ตรวจวันผิด/ปีอธิกสุรทิน/clearช่องoptional/Escape/เปิดหลายหน้าแบบpartialโดยไม่ซ้ำ popupไม่ล้นมือถือ
- apps/core/dates.pyแปลงตัวกรองวัน/เดือน/ปีและคงURLเดิมISOได้ ไม่ให้วันที่ผิดทำ500 คงISOภายในระบบ/URLและปีเลขเอกสารตามกฎเดิม ช่อง “ค่าใช้จ่ายของเดือน” เป็นงวดเดือน/ปีตามเดิม ไม่ได้เปลี่ยนเป็นวันเต็มหรือแก้กฎย้อนหลัง
- เพิ่มtests_presentation9ผ่าน4.081s ตรวจpositions/eligibility/historytie/ตัวกรอง/ปีค.ศ. ตรวจเบราว์เซอร์หน้าจริง5หน้า(form/list/queue/audit/monitor) ×1440/390/320×สว่างมืดผ่าน ตรวจภาพมือถือแล้ว artifactsนอกGit output/petty-ui-check/*presentation*20261209* ปรับassertเทสTelegramเดิมจากปีพ.ศ.เป็นค.ศ.ตามข้อกำหนดใหม่ แล้วชุดรวม492ผ่าน151.432s migrationcheck/diffcheckผ่าน ยังไม่push

## ปิดงาน 4 ธันวาคม 2026 — หยุดวันนี้ ยังไม่ push รอแก้ส่วนอื่น

- ผู้ใช้ยืนยันว่าเพิ่มเพื่อน/ปลดบล็อกแล้วรายชื่อ LINE ขึ้นและเลือกผูกได้จริง (“ได้แล้วๆ โอเครๆ”) กรณีแรกไม่ขึ้นเพราะระบบรับเฉพาะ unfollow ตอน16:25 ยังไม่มี follow หลังปลดบล็อก ไม่ได้ปิดการตรวจลายเซ็นหรือแก้ mapping แทนผู้ใช้
- หน้าแก้ไขผู้ใช้เอาส่วนกรอก LINE User ID เองออกแล้ว เหลือเลือกชื่อจากรายชื่อและส่งข้อความทดสอบ ค่าเดิมยังคงใช้ได้ ตรวจ UI คอม/มือถือและเลือกบัญชีผ่านหลังซ่อนช่องแล้ว
- ผู้ใช้สั่งพอแค่นี้วันนี้ และย้ำยังไม่ push เพราะจะมีแก้ส่วนอื่นอีก เก็บทุกอย่างใน working tree local ไม่ commit/push/เปิดPR/merge/deploy/ย้ายWebhook หรือส่งตัวอย่างเพิ่ม จนกว่าจะมีคำสั่งใหม่

## 4 ธันวาคม 2026 — CEO แค่เพิ่มเพื่อน แอดมินเลือกผูกบัญชี (ยังไม่ push)

- ปรับต่อจากภาพที่ผู้ใช้ส่ง: เอาส่วน “ตั้งค่า LINE User ID เอง” ออกจากหน้าแก้ไขผู้ใช้แล้ว เก็บค่าเดิม/ค่าที่เลือกใน hidden field เพื่อใช้การส่งและคง mapping เดิม คงปุ่มส่งข้อความทดสอบ LINE ไม่เปลี่ยน schema หรือสิทธิ์ backend
- ผู้ใช้สั่งปรับให้ CEO ไม่ต้องพิมพ์ขอรหัส ให้เพิ่มเพื่อน OA แล้วแอดมินเลือกผูกในหน้าผู้ใช้ครั้งเดียว คงสถานะเป็นแนวทางรอ CEO พิจารณา ยังห้าม commit/push/เปิด PR/deploy หรือย้าย Webhook ไป VPS ไม่ได้ส่งตัวอย่างเพิ่มในรอบนี้
- เพิ่ม core0031 LineContact เก็บ bot_key จาก fingerprint ของ channel secret, LINE ID, ชื่อ, สถานะติดต่อ, timestamp ของ event และเวลาเห็นครั้งแรก/ล่าสุด รับจาก private Webhook ที่ตรวจ HMAC+event dedup ก่อนเท่านั้น ไม่ auto-create User/auto-assign CEO อัปเดต unfollow และไม่ให้ event เก่าทับสถานะใหม่ Profile GET ตอน follow timeout3วินาที หากดึงชื่อไม่ได้ยังเก็บ ID ไม่สูญหาย
- หน้าผู้ใช้มี dropdown ค้นหาชื่อ LINE + อัปเดตรายชื่อ (admin-only/no-store) กรองตาม OA และตัดบัญชีที่ผูกคนอื่นแล้ว บันทึกเลือกบัญชีลง line_user_id พร้อม LINK_LINE_ACCOUNT audit ไม่เผยรหัสใน log คง raw-ID ไว้ในตัวเลือกเพิ่มเติมสำหรับแอดมิน บัญชีเดิมไม่ต้องขอรหัสหรือเพิ่มเพื่อนใหม่
- ยังคงส่งเฉพาะ user.line_user_id ของผู้รับงาน คนอื่นเพิ่มเพื่อนได้แต่ไม่มีสิทธิ์หรือข้อมูลคำขออัตโนมัติ เปลี่ยนข้อความต้อนรับ/คู่มือให้ไม่สั่ง CEO พิมพ์รหัส สำหรับคนที่เพิ่มเพื่อนก่อน feature และยังไม่ผูก/ไม่พบรายชื่อ อาจต้อง block/unblock ครั้งเดียวเพื่อให้ follow ใหม่ ไม่จำเป็นสำหรับบัญชีเดิมที่ผูกแล้ว
- สำรอง DB ก่อน migration ที่ output/line-20261204/before-line-contacts-20261204.dump นอกGit แล้ว apply core0031 local แล้ว ไม่มีการแก้ mapping หรือข้อมูลคำขอจริงด้วยเครื่องมือ
- LINE tests43ผ่าน23.463s; ชุดรวม483ผ่าน163.141s; migrationcheck/diffcheckผ่าน Chromium1440/390/320สว่างมืดผ่าน: รีเฟรช/ค้นหา/เลือกบัญชี, ส่งทดสอบหนึ่งPOSTด้วยCSRF, refreshพังเก็บตัวเลือกเดิม, รายชื่อถูกนำออก/กลับตัวเลือกเดิมคืนค่าmappingเดิม ไม่ส่งผิดบัญชี ไม่มีหน้าล้น ตรวจภาพแล้ว สคริปต์/ภาพอยู่ output/petty-ui-check/*20261204* นอกGit

## สถานะล่าสุด 3 ธันวาคม 2026 — LINE เป็นแนวทางให้ CEO พิจารณา ห้าม push จนกว่าผู้ใช้สั่ง

- ผู้ใช้ยืนยันว่าโดยรวมตัวอย่าง LINE โอเค แต่เป็นการหาแนวทางให้ CEO ก่อน ยังไม่ทราบว่า CEO จะยอมรับหรือไม่ และสั่งชัดเจนว่ายังไม่ต้อง push อะไร
- เก็บโค้ด/ตัวอย่างใน local เท่านั้น ไม่ commit/push/เปิด PR/deploy หรือย้าย Webhook ไป VPS จนกว่าจะมีคำสั่งใหม่ ไม่ส่งตัวอย่างเพิ่มโดยไม่ได้รับคำสั่ง
- ประเด็นที่อธิบายและผู้ใช้รับทราบ: ปุ่มบน Flex Message เดิมไม่สามารถลบหลังคลิกเหมือน Telegram ใช้ข้อความตอบรับ/การ์ดผลลัพธ์และตรวจไม่ให้ทำรายการซ้ำแทน รอผลพิจารณาจาก CEO ก่อนดำเนินงาน LINE ต่อ

## 3 ธันวาคม 2026 — ปุ่มสาธิตใน LINE ที่ไม่แตะคำขอจริง (ยังไม่ push)

- ผู้ใช้ขอส่งตัวอย่างเพราะไม่อยากสร้างคำขอใหม่ รอบแรกส่งการ์ดผลลัพธ์อย่างเดียวมีปุ่มเปิดเว็บ และข้อความไทยในสคริปต์ผ่าน PowerShell pipe เพี้ยนเป็น ? ผู้ใช้แจ้งแล้ว แก้โดยเขียนสคริปต์ UTF-8 ผ่าน apply_patch และตรวจ Thai codepoints ก่อนส่ง ห้ามส่งข้อความไทยผ่าน native pipeline แบบเดิม
- เพิ่ม line.demo_message + signed postback ld: ที่ผูกกับ user/LINE ID มีอายุ1ชั่วโมง กันกดซ้ำด้วย receipt demo:nonce และบันทึก LINE_DEMO เท่านั้น ไม่สร้าง/แก้ ClaimRequest หรือ ClaimApproval กดแล้วมี displayText/loading และการ์ดผลในแชตที่ไม่มีปุ่มเปิดเว็บ
- ผู้รับทดสอบที่ผู้ใช้ผูกเองคือบัญชี CEO id15 (มีLINEผู้เดียว/เป็นผู้กดLINEล่าสุด) บัญชี Thanaphat.C ยังเลือกTelegram ห้ามส่งไปคนอื่นโดยเดา ID สคริปต์จำกัดผู้รับและมี marker กันส่งซ้ำอยู่นอกGit
- ชุด LINE ล่าสุด31ผ่าน16.515วินาที รวมdemoไม่แตะคำขอ/ผูกผู้รับ/หมดอายุ/กดซ้ำ โค้ดยังไม่push/deploy

## 3 ธันวาคม 2026 — เชื่อม OA จริงและเพิ่มผลตอบรับปุ่ม LINE (ยังไม่ push)

- ผู้ใช้สร้าง Petty Cash WA (@551olmyy) และกรอกค่า local แล้ว ตรวจ Token กับ LINE ได้200/ชื่อBotตรง ช่วงแรก401เพราะใส่Tokenผิด และต่อมา Webhook403เพราะ Channel Secret ไม่ตรง แนะนำให้แก้ตรงช่องที่ถูกต้อง ไม่ปิดการตรวจลายเซ็น ผู้ใช้ยืนยันรับรหัสผู้ใช้และกดปุ่มได้แล้ว
- Webhook ทดสอบ local ใช้ https://tsc17api.waapps.net/line/webhook/ ผู้ใช้ตั้งใน LINE เอง ไม่ได้ย้ายไป VPS หรือเปลี่ยน Webhook ด้วยเครื่องมือ ยังไม่push
- ผู้ใช้ขอให้ปุ่มหาย/มีผลตอบรับหลังกด: LINE ไม่มีAPIแก้Flexที่ส่งแล้ว จึงเพิ่ม displayText ในpostbackให้เห็นคำสั่งทันที(ปุ่มที่ส่งใหม่), loading20วินาทีบนLINEมือถือที่รองรับ timeoutเฉพาะloading2วินาที และการ์ดผลลัพธ์ที่มีเลขคำขอ/ชื่อผู้ทำ/วันเวลา/สถานะล่าสุด/ไม่ต้องกดซ้ำ การ์ดนี้มีแค่ปุ่มรายละเอียด คงกันปุ่มเก่าทำซ้ำตามเดิม
- ตรวจเอกสาร LINE: loading endpoint ตอบ202จึงรองรับ202เฉพาะคำสั่งนี้ หากloadingล้มเหลวไม่หยุดอนุมัติ ตรวจ payload การ์ดยืนยันและpostbackรุ่นใหม่ผ่าน LINE validation API200ทั้งสองโดยไม่ส่งข้อความแชต/ไม่เปลี่ยนคำขอ
- ผลตรวจหลังเพิ่ม feedback: ชุดรวม468ผ่าน (155.261วินาที) รวมกรณีloadingล้มเหลวไม่หยุดอนุมัติ/LINE202/การ์ดผลไม่มีpostbackซ้ำ diffcheckผ่าน ยังไม่push/deploy

## 3 ธันวาคม 2026 — เพิ่มช่องทาง LINE สำหรับ CEO ใน local (ยังไม่ push)

- ผู้ใช้สั่งทำตามแนวทาง LINE OA + Messaging API และยืนยันยังไม่มี OA ให้เตรียมระบบก่อน ไม่ได้สร้าง OA/ตั้ง Webhook/ส่งข้อความจริง/แก้ VPS/commit/push รอบนี้
- เพิ่มช่องทางรายคน default Telegram และ LINE User ID แบบไม่ซ้ำในหน้าผู้ใช้ เลือก LINE เฉพาะผู้ที่ต้องการ ไม่ส่ง DM Telegram ซ้ำให้ผู้ใช้ที่เลือก LINE คนอื่นใช้เดิม คงสายอนุมัติที่ผูกไว้ ไม่ตั้ง CEO ให้ใครอัตโนมัติ
- ตั้งค่าระบบเพิ่ม LINE Channel Access Token/Channel Secret แบบเข้ารหัสและซ่อนค่าที่บันทึกไว้ เปิด LINE ค่าเริ่มต้น false แสดง Webhook URL และขั้นตอนตั้งค่า บังคับกรอก credentials ก่อนเปิด
- LINE ส่งสรุปคำขอ/ยอดสะสมเดิมเป็น Flex Message พร้อมอนุมัติ/ไม่อนุมัติ/ส่งกลับ/รายละเอียด เหตุผลมีปุ่มย้อนกลับ รับ postback ผ่าน /line/webhook/ ตรวจ HMAC จาก raw body เฉพาะแชทส่วนตัว ผูก prompt กับผู้ใช้/LINE ID/รอบคำขอ ล็อกแถวและกัน event ซ้ำ ใช้ขั้นธุรกิจเดิม ไม่ข้ามบัญชี→CFO ไม่ให้อนุมัติตัวเอง
- ให้ CEO พิมพ์ “รหัสผู้ใช้” ใน OA เพื่อรับ ID ของตน แล้วแอดมินกรอกในโปรไฟล์เอง ไม่ auto-link มีปุ่มทดสอบ LINE สำหรับแอดมินเท่านั้นพร้อม CSRF และ log; เตือนงานประจำวันตามช่องทางที่เลือกด้วย
- สำรอง local PostgreSQL ไว้ output/line-20261203/before-line-20261203.dump นอก Git แล้ว apply accounts0016/claims0029/core0030 local แล้ว ข้อมูลคำขอเดิมไม่ถูกลบหรือแก้ยอด
- ทดสอบ LINE จำลอง 26 ผ่าน ชุดรวม 466 ผ่าน (147.299 วินาที) ตรวจ Chromium 1440/390/320 สว่าง/มืด ไม่มีล้น เลือกช่องทางแล้วซ่อน/แสดงถูก ส่งทดสอบหนึ่ง POST ต่อคลิกแม้ page:loaded หลายรอบ มี CSRF และช่องลับเป็น password ตรวจภาพแล้ว ผลอยู่ output/petty-ui-check/line-*-20261203.* นอก Git
- คู่มือตั้งค่าจริงและรายการเทสอยู่ LINE-SETUP.md รวมโควต้า push ฟรีและประกาศ LINE เปลี่ยน Reply API ตั้งแต่ 1 กุมภาพันธ์ 2570 ต้องตรวจ onboarding ของ OA เมื่อถึงวันดังกล่าว

## 11 ธันวาคม 2026 — อัปเกรดระบบรองรับ Central IAM Standard v2.17.0 (Sec1)

- **1. ซิงก์ `origin/main` เข้า `Sec1` ก่อนเริ่มพัฒนา:**
  - รัน `git fetch origin` และ `git merge --ff-only origin/main` ดึง merge commit `60239ca` (*Merge pull request #15 from ITWA-PCL/Sec1*) เข้า `Sec1` เรียบร้อยแล้ว (**ไม่มี Schema Migration ใหม่** ต่อจาก `core.0030`)
- **2. Coordinated SSO Idle Timeout Logout (หมวด H ข้อ 14.3, 14.6.1, 14.7 ข้อ 1):**
  - เพิ่ม `build_ciam_idle_logout_url()` และ `SSO_FORCE_REAUTH_SESSION_KEY` ใน `apps/accounts/ciam_sso.py` เพื่อนำทางผู้ใช้งาน SSO ที่ถูกตัดเซสชันจาก Idle Timeout ผ่าน `{ciam_base_url}/api/v1/oauth/logout?full_logout=1&reason=idle_timeout&post_logout_redirect_uri=<encoded_spoke_login_url>` พร้อม fallback ไป `/login/?reason=idle_timeout` สำหรับบัญชี Local หรือเมื่อปิด SSO / เปิด Break-Glass
  - ปรับ `IdleTimeoutMiddleware` (`apps/accounts/middleware.py`) ให้ตรวจ `auth_provider == "ciam_sso"` ก่อน `auth_logout(request)` เพื่อตั้งค่า `sso_force_reauth_reason = "idle_timeout"` และส่ง `302` ไป CIAM Logout สำหรับ Web หรือแนบ `"logout_redirect_url"` ใน JSON `401` สำหรับ API (`X-Session-Expired`)
  - ปรับ `logout_view()` (`apps/accounts/views.py`) ให้รองรับ `reason=idle_timeout` (บันทึก `TO-01` กรณี Client ตัดก่อน Server และคืน JSON `logout_redirect_url`) โดยยังคง Manual Logout เดิม (กลับ CIAM Portal สำหรับ SSO, `/login/` สำหรับ Local)
  - ส่ง `ciam_base_url` และ `is_sso_session` ผ่าน `apps/core/context_processors.py` (`idle_timeout_config`) ไปยัง `data-ciam-base-url` / `data-is-sso` ของ `#idle-timeout-dialog` ใน `templates/base.html`, อัปเดต notification poll `401` handler, ปรับ `static/js/idle-timeout.js` (`?v=20261211-01`), และเก็บ flag ชั่วคราว `pettyCashForceReauth` ใน `sessionStorage`
- **3. บังคับ OIDC `prompt=login` & `reason=idle_timeout` หลัง Idle Timeout (หมวด H ข้อ 14.3, 14.7 ข้อ 2):**
  - ขยาย `build_sso_authorize_url()` ใน `apps/accounts/ciam_sso.py` ให้รับ `force_reauth` / `reason` เพื่อแนบ `&prompt=login&reason=idle_timeout` ไปยัง `/oauth/authorize` และล้าง `sso_force_reauth_reason` ทันทีหลัง login สำเร็จ (`exchange_code_and_login` และ `login_view`)
  - ปรับ `login_view`, `sso_login_redirect`, `sso_start_view` และ `sso_authorize_url_view` (`apps/accounts/views.py`) + ปุ่ม `#sso-login-button` ใน `templates/registration/login.html` ให้ส่งต่อเฉพาะค่าที่อนุญาต (`prompt=login`, `reason=idle_timeout`) เมื่อกลับมาจาก Idle Timeout
- **4. Framework Handshake & Docs-as-Code (`v2.17.0`):**
  - อัปเกรด `CIAM_FRAMEWORK_VERSION = "2.17.0"` ใน `apps/core/ciam_agent.py`
  - อัปเดต `docs/blueprint/01-architecture.md` ถึง `05-decisions-and-gotchas.md` ให้ตรงกับโค้ดจริง (Zero Secrets)
- **ผลการทดสอบและตรวจสอบหลังแก้ไขทั้งหมด (Windows / SQLite, `.venv\Scripts\python.exe`, commit และ push ขึ้น `origin/Sec1` แล้ว):**
  - `.\.venv\Scripts\python.exe manage.py check`: ผ่าน (0 issues)
  - `.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run`: ผ่าน (`No changes detected`)
  - `.\.venv\Scripts\python.exe manage.py test apps.accounts apps.core -v 2`: ผ่านครบ **226/226 tests** (`370.486s` — รวมชุดใหม่ `IdleTimeoutV217CoordinatedSsoTests` 5 tests)
  - `.\.venv\Scripts\python.exe manage.py test apps.core.tests_blueprint -v 2`: ผ่านครบ **3/3 tests** (`6.675s`)
  - `git diff --check`: ผ่าน (ไม่มี conflict marker หรือ trailing whitespace)
- **ก้าวต่อไป (Next Steps):**
  1. เปิด Pull Request จาก `Sec1` เข้า `main` บน GitHub และตรวจผล GitHub Actions ให้ผ่านครบถ้วนก่อน Deploy
  2. หลัง Deploy บน VPS ให้ตรวจสอบหน้า Central IAM Console แสดงเวอร์ชัน `v2.17.0`, ทดสอบ Idle Timeout บน SSO session ว่านำทางผ่าน `{ciam_base_url}/api/v1/oauth/logout?full_logout=1&reason=idle_timeout` และกดปุ่ม SSO หลัง Idle Timeout ต้องบังคับกรอกรหัสผ่านใหม่ (`prompt=login&reason=idle_timeout`)

## 9 ธันวาคม 2026 — อัปเกรดระบบรองรับ Central IAM Standard v2.16.0 ครบทั้ง 4 เฟส (Sec1)

- **1. เฟส 1 — Database Schema, Mandatory `TransactionLog.ip_address` & Log Matrix (v2.15.0):**
  - สร้างและ apply migration `apps/core/migrations/0030_ciam_v216_idle_timeout_and_log_ip.py` เพิ่ม `SystemSettings.ciam_idle_timeout_minutes` (default `30`, 5–1440 นาที), `SystemSettings.ciam_idle_warning_seconds` (default `60`, 10–300 วินาที), ขอบเขต `ciam_session_ttl_minutes` (15–1440 นาที), และคอลัมน์ `TransactionLog.ip_address` (`max_length=50`, default `'127.0.0.1 (SYSTEM)'`) พร้อม Index `idx_trans_logs_ip`
  - ปรับ `record_transaction_log()` ใน `apps/core/audit.py` ให้ระบุ `ip_address` ทุกครั้ง (รับ `request=request` หรือ `ip_address=...`, หากไม่ระบุใช้ `'127.0.0.1 (SYSTEM)'`) และอัปเดตทุกจุดเรียกใน `ciam_sso.py`, `ciam_agent.py`, `accounts/views.py`, `accounts/admin.py`, `core/views.py`
  - เพิ่ม Log `BG-02` (`security_break_glass / fallback_ad_login`) เมื่อเข้าด้วย AD ระหว่างเปิด Break-Glass และ `CFG-01` (`system_setting / update_ciam_settings`) เมื่อแก้ค่า `ciam_*` ผ่านหน้า `system_settings`
- **2. เฟส 2 — Clock-Skew-Proof HMAC Login Challenge (v2.16.0 หมวด F.4, F.5):**
  - เพิ่ม `create_login_challenge()` และ `verify_login_challenge()` (HMAC-SHA256 รองรับ `SECRET_KEY_FALLBACKS`, เกณฑ์ `>= 350ms` และ `<= 24 ชม.`) ใน `apps/accounts/bot_defense.py`, เปิด `GET /api/v1/auth/login-challenge` (`Cache-Control: no-store`), คง 3-tuple signature ของ `verify_bot_defense`, แนบ `Retry-After` บน `429` + `X-Challenge-Expired: 1` เมื่อหมดอายุ, และแยก Event `IP_RATE_LIMITED`, `BOT_HONEYPOT_DETECTED`, `BOT_TIMING_VIOLATION`
  - อัปเดต `templates/registration/login.html` ใช้ hidden `login_challenge` + `client_elapsed_ms` (`performance.now()`) และ banner `?reason=idle_timeout` โดยคง layout เดิมทั้งคอม/มือถือ
- **3. เฟส 3 — Configurable Per-App Idle Session Timeout & Dual-Timer (v2.14.0–v2.15.0 หมวด H):**
  - เพิ่ม `IdleTimeoutMiddleware` ใน `apps/accounts/middleware.py` (ลงทะเบียนใน `config/settings.py` หลัง `AuthenticationMiddleware` และก่อน `PasswordRotationMiddleware`) บังคับทั้ง Hard Limit (`ciam_session_ttl_minutes`) และ Sliding Idle (`ciam_idle_timeout_minutes`), ยกเว้น polling (`/notifications/feed/`, `/settings/overview/health/`, `/profile/telegram/check/`) ไม่ให้รีเซ็ต `last_activity_at`, บันทึก `TO-01` (`session_idle_timeout`) พร้อม IP, ตอบ `401` + `X-Session-Expired` สำหรับ API หรือ redirect ไป `/login/?reason=idle_timeout&next=...`
  - เพิ่ม `POST /api/auth/session/keepalive/`, Context Processor `idle_timeout_config`, `static/js/idle-timeout.js` + `<dialog id="idle-timeout-dialog">` นอก `#page-content` (ไม่ใช้ `<form>` submit จึงไม่ชน `page-loading-overlay`), และเปิดให้ตั้งค่าได้ใน `SystemSettingsForm`, `/api/settings/ciam-sso/` และ `templates/core/system_settings.html` (พร้อมแก้ IP whitelist hint เป็น `157.173.219.153`)
- **4. เฟส 4 — In-App System Blueprint, `AGENTS.md` & Framework Version `2.16.0` (v2.16.0 หมวด I):**
  - สร้าง `docs/blueprint/01-architecture.md` ถึง `05-decisions-and-gotchas.md` (พร้อม Mermaid Diagrams และ Zero Secrets) และ `AGENTS.md` (กฎ Session Startup + "No Doc, No Done" + Zero-Secrets + `Sec1` Push SOP)
  - สร้าง `apps/core/blueprint.py` และ `templates/core/system_blueprint.html` เปิด Admin-only API `GET /api/v1/system/blueprint` (+ `/api/system/blueprint`), `GET /api/v1/system/blueprint/export` (`.md`), หน้า `/settings/system/blueprint/` พร้อมปุ่มลิงก์ใน `system_settings.html` และบันทึก Audit Log `VIEW_SYSTEM_BLUEPRINT` / `EXPORT_SYSTEM_BLUEPRINT` (ผู้ใช้ทั่วไปได้ `403`)
  - อัปเกรด `CIAM_FRAMEWORK_VERSION = "2.16.0"` ใน `apps/core/ciam_agent.py` (เว้นหมวด E In-App AI Copilot ตามเดิม)
- **ผลการตรวจสอบหลังแก้ไขทั้งหมด (Windows / SQLite, `.venv\Scripts\python.exe`):**
  - `manage.py check`: ผ่าน (0 issues)
  - `manage.py makemigrations --check --dry-run`: ผ่าน (`No changes detected`)
  - `manage.py test apps.accounts apps.core -v 2`: ผ่านครบ **221/221 tests** (`403.479s` — รวมชุดใหม่ `BotDefenseV216ChallengeTests`, `IdleSessionTimeoutTests`, `AuditLogMatrixV215Tests`, `SystemBlueprintTests`)
  - `manage.py test apps.accounts apps.core apps.claims -v 2`: ผ่าน **445/450 tests** (`898.162s`) โดย 5 errors เป็นข้อจำกัดเดิมของ Windows/SQLite ใน `apps.claims` เท่านั้น (`PermissionError: [WinError 32]` Temp PDF cleanup 2 เคส และ `sqlite3.OperationalError: database table is locked` ใน Concurrency ThreadPoolExecutor tests 3 เคส — ไม่มี test failure ในโค้ดที่แก้ใหม่)
  - เอกสารและโค้ดทั้งหมดผ่าน `git diff --check` และ commit/push ขึ้น `origin/Sec1` เรียบร้อยแล้วที่ commit `fd4be4d` (31 ไฟล์, `56bd374..fd4be4d`, ซิงก์กับ `origin/main` `be706cc` ที่ merge commit `029fe1b`)
- **ก้าวต่อไป (Next Steps):**
  1. เปิด Pull Request จาก `Sec1` เข้า `main` บน GitHub และตรวจผล GitHub Actions (`Leaked Secret Scan`, `Dependency Vulnerability Scan` และ `Django Tests & Container Build` บน PostgreSQL 17 ให้ผ่านครบ 450/450 tests)
  2. หลัง merge เข้า `main` และ deploy บน VPS ให้รัน migration `core.0030_ciam_v216_idle_timeout_and_log_ip` (รวมถึง `core.0029_telegram_bot_contact` หากยังไม่ได้รันบน VPS)
  3. ตรวจสอบหลัง deploy: หน้า Central IAM Console แสดงเวอร์ชัน `v2.16.0`, ทดสอบหน้า Login (HMAC Challenge + Password Manager), ทดสอบ Idle Timeout Warning Modal และ Keepalive, และทดสอบเปิดหน้า `System Blueprint (Admin)` + Export `.md`

## 9 ธันวาคม 2026 — ซิงก์ `origin/main` เข้า `Sec1` และตั้งเงื่อนไข `git fetch origin` หลังอ่าน HANDOFF.md

- **การซิงก์โค้ดจาก `origin/main` เข้า `Sec1`:**
  - รัน `git fetch origin` พบ `origin/main` ขยับจาก `6e7ebfe` เป็น `be706cc` (รวม PR #12 `eadc8e2` ของ `Sec1`, PR #14 `929e764` จาก `process-flow`: เตือนเชื่อมต่อ Telegram, บันทึก `LOGIN_SSO` audit log, เก็บ return target หลัง SSO และ `core.0029_telegram_bot_contact`, และ PR #13 `be706cc`: pin NGINX 1.30.7 Alpine ใน `deploy/compose.yml`)
  - รวม `origin/main` เข้า `Sec1` ที่ merge commit `029fe1b` (ไฟล์โค้ด/เทมเพลต/migration รวม cleanly ทั้งหมด และแก้ conflict ใน `handoff.md` โดยคงประวัติวันที่ 20 พ.ย. 2026 จาก `origin/main` ไว้เหนือบันทึก 18 พ.ย. 2026 ของ `Sec1` ตามลำดับเวลา)
- **ผลการตรวจระบบและฐานข้อมูลในเครื่อง:**
  - `requirements.txt` ไม่มีการเปลี่ยนแปลง; มี migration ใหม่ 1 ไฟล์คือ `apps/core/migrations/0029_telegram_bot_contact.py` (รัน `.venv\Scripts\python.exe manage.py migrate` บน `db.sqlite3` ในเครื่องเรียบร้อยแล้ว — `[X] core.0029_telegram_bot_contact`, ไม่มี migration ค้าง)
  - `.venv\Scripts\python.exe manage.py check`: ผ่าน (`System check identified no issues (0 silenced).`)
  - `.venv\Scripts\python.exe manage.py makemigrations --check --dry-run`: ผ่าน (`No changes detected`)
- **ข้อกำหนดใหม่:** เพิ่มกฎบังคับให้อ่าน `HANDOFF.md` แล้วต้องรัน `git fetch origin` ก่อนเริ่มงานทุกครั้งไว้ด้านบนสุดของไฟล์ (รวมส่งเข้า `origin/Sec1` พร้อมรอบ v2.16.0 แล้ว)

## ส่งงาน 20 พฤศจิกายน 2026 — อนุญาต push แล้ว

- ผู้ใช้สั่ง “push เลย” หลังตรวจสรุปงานทั้งสามส่วน: เตือน Start Telegram เฉพาะบัญชีที่ Bot ติดต่อไม่ได้, แสดง LOGIN_SSO ในหน้า log และกลับเข้าคำขอเดิมหลังล็อกอิน
- ส่งงานผ่าน process-flow และ PR เข้า main ตามขอบเขตเดิม ให้เจ้าของโครงการตรวจและ merge; รอบนี้ไม่ deploy หรือเปลี่ยน webhook บน VPS
- ทดสอบรวม 440 รายการผ่าน และชุดลิงก์ล่าสุด 10 รายการผ่าน งานที่เหลือหลังนำขึ้น VPS: migrate core0029, เชื่อมต่อ Webhook หนึ่งครั้งเพื่อรับ message/my_chat_member และลอง SSO จริงจากลิงก์คำขอ

## 20 พฤศจิกายน 2026 — แก้ลิงก์คำขอหลัง SSO ตามคำสั่งล่าสุด / ยังไม่ push

- ผู้ใช้อนุญาตให้แก้เรื่องลิงก์แล้ว คำสั่งนี้แทนการพัก SSO next ก่อนหน้า แต่ยังคงคำสั่งห้าม push จนกว่าจะสั่ง
- หน้า login ส่งปลายทางคำขอเดิมเข้าปุ่ม SSO เก็บใน session ผูกกับ state ของการเข้าสู่ระบบครั้งนั้น หลังสำเร็จกลับคำขอเดิมพร้อม query; ถ้าไม่มีปลายทางกลับหน้าแรกตามเดิม
- ป้องกันลิงก์ออกนอกเว็บ/วนเข้าหน้าล็อกอิน ปลายทางใช้ครั้งเดียว เริ่ม SSO ใหม่ไม่รับลิงก์ค้างจากครั้งเก่า การตรวจ state/PKCE/JWT และสิทธิ์เข้าดูคำขอยังทำงานเดิม
- ถ้าต้องเปลี่ยนรหัสผ่านหรือเพิ่มลายเซ็นก่อน ให้ทำขั้นตอนบังคับให้ครบแล้วกลับคำขอเดิม รองรับ AD/บัญชีภายในเดิม และเก็บปลายทางสำหรับลอง SSO ใหม่เมื่อแลก code ไม่สำเร็จ
- เพิ่ม regression tests ใน apps/accounts/tests_return_target.py ใช้ SSO/AD จำลอง ไม่ติดต่อ IAM จริง ไม่ส่ง Telegram จริง ไม่เปลี่ยน webhook และไม่แก้ VPS; ชุดรวม 440 รายการผ่าน (147.559 วินาที) หลังเพิ่มตรวจเปิดคำขอจริง/บัญชีอื่นเปิดไม่ได้ รันชุดลิงก์ซ้ำ 10 รายการผ่าน (2.809 วินาที)

## ปิดงาน 20 พฤศจิกายน 2026 — ยังไม่ push และพักเรื่อง SSO next

- เพิ่มหลังสรุป: ผู้ใช้แจ้งเข้าSSOบนVPSไม่เห็นlog ตรวจโค้ดพบ exchange_code_and_login บันทึกเฉพาะ TransactionLog(category=ciam_sso/action=login_success) แต่หน้าoperations/overviewอ่านAdminAuditLog จึงไม่แสดงเหมือนAD/local ยังไม่ได้อ่านฐานVPSตรงๆเพื่อยืนยันจำนวนหรือสถานะlogย้อนหลัง
- แก้localเฉพาะเพิ่ม log_event LOGIN_SSO หลังSSOสำเร็จ พร้อมlabel “เข้าสู่ระบบ (SSO)” ให้ค้นหา/กรองบนหน้าlogเดิมได้ คงTransactionLogละเอียดเดิม ไม่บันทึกtokenลงaudit ไม่เปลี่ยนprotocol/redirect/SSO nextที่ผู้ใช้พัก ไม่backfilllogย้อนหลัง/ไม่แก้VPS
- ขยายเทสSSOเดิม: state/PKCEล้มเหลวไม่สร้างLOGIN_SSO, สำเร็จมีหนึ่งรายการผู้ใช้ตรง/targetตรง/ไม่ใส่JWT และหน้าadminกรองLOGIN_SSOแสดงได้ ชุดCentralIAMIntegrationTests13ผ่าน2.682s งานSSOlogนี้ยังไม่commit/push/deploy รวมกับfeatureTelegramที่ค้าง

- ผู้ใช้สั่งสรุปวันนี้และยังไม่ให้ push งานค้างใน working tree ยังไม่ commit/push/deploy
- ดึง main ล่าสุดเป็น eadc8e2 ตามผู้ใช้ รวมงานหัวหน้า CIAM2.13/password hardening และ PR9 ดีไซน์ของเราแล้ว ก่อนแก้ working tree สะอาด ระบบcheckและmigrate --checkผ่าน
- งานที่แก้วันนี้: เตือน Telegram หลังloginเฉพาะบัญชีที่แอดมินกำหนดID+เปิดแจ้งเตือน และ Telegram ยืนยันว่าส่งไม่ได้จริง คนที่เคยStartแล้วแต่ไม่มีประวัติระบบใหม่จะไม่โดนเตือนล่วงหน้า ตรวจasyncแบบsendChatAction(typing)ไม่มีข้อความทดสอบอัตโนมัติ อาจเห็นBotกำลังพิมพ์ชั่วครู่ ผลส่งได้/ปุ่มแอดมินทดสอบสำเร็จ/ข้อความงานส่งสำเร็จบันทึกพร้อมใช้ ไม่ต้องให้คนเก่ากดStartซ้ำ Network/401/429/5xxไม่ตีความว่ายังไม่Start
- ปิดแถบเตือนข้ามได้ทั้งsession และ reset เมื่อloginครั้งถัดไป รองรับlocal/AD/SSO คงแอดมินกรอกIDเอง ไม่autoassignหรือenableflag ไม่มีการเปลี่ยนIAM/securitypolicy มีcore0029ติดตามBotContact; สำรองและmigrate localแล้ว หลังขึ้นVPSต้องmigrateและเชื่อมWebhookใหม่1ครั้งเพื่อรับmessage/my_chat_memberนอกจากcallback_query
- ผลทดสอบล่าสุด430testsผ่าน131.749s, Chromiumหน้าจริงคอม/มือถือ/สว่าง/มืด ตรวจไม่flashก่อนรู้ผล/เฉพาะส่งไม่ได้แสดง/ปิดแล้วไม่ค้างผ่าน ไม่มีการส่งTelegramจริง/สลับWebhook/แก้VPSโดยเครื่องมือ
- ตรวจลิงก์Telegram: สร้างpathคำขอตามIDถูก, VPS https://pettycash.windowasia.com และlocalTunnel https://tsc17api.waapps.net; directloginมีnextอยู่แล้ว แต่SSOcallbackสำเร็จกลับdashboardแทนใบเดิม พบจากcode+จำลองlocal และanonymousVPSredirect ผู้ใช้ยังไม่มีลิงก์ข้อความจริงให้เทส และสั่งพักเรื่องนี้ไว้ก่อนอย่างชัดเจน ยังไม่แก้SSO next

## 20 พฤศจิกายน 2026 — เตือนเชื่อมต่อ Telegram หลัง login (local ยังไม่ push)

- ผู้ใช้ให้ตรวจลิงก์ Telegram บน VPS: anonymous GET production /claims/1/ ได้302ไป /login/?next=/claims/1/ และหน้าlogin200 (release eadc8e2) hidden nextถูกต้อง แต่SSO hrefไม่มีnext และ sso_callback_view สำเร็จกลับdashboardเสมอ จำลองcallbackสำเร็จในlocal(ไม่เรียกCIAM/ไม่เขียนDB)ยืนยัน/claims/1/→/ เป็นช่องว่างจริงสำหรับผู้ที่ยังไม่loginแล้วเลือกSSO ยังไม่ได้แก้ในรอบตรวจนี้
- ตัวสร้างข้อความและปุ่มจ่ายเงินใช้reverse claim_detail กับclaim.id ถูกแบบเฉพาะใบ แต่ยังไม่มีhrefจากข้อความจริงของVPSเพื่อยืนยันค่าpublic_base_url/เลขใบ ผู้ใช้ถูกขอให้คัดลอกลิงก์1รายการ รอตรวจต่อ ไม่อนุมัติ/จ่ายเงิน/เปลี่ยนVPSในรอบนี้

- ปรับล่าสุดตามผู้ใช้: ห้ามเตือนคนที่เคย Start แล้วเพียงเพราะไม่มีประวัติในระบบใหม่ เตือนเฉพาะ User ID ที่เปิดแจ้งเตือนและ Telegram ยืนยันส่งไม่ได้จริง ใช้ hidden banner ระหว่าง async POST ตรวจช่องทางด้วย sendChatAction(typing) ไม่มีข้อความทดสอบใหม่ อาจเห็น Bot กำลังพิมพ์ชั่วครู่ ตรวจเฉพาะบัญชีตัวเอง+CSRF/no-store ไม่หน่วงหน้า login และ cache ผลล้มเหลว120s/ไม่ทราบผล30s
- ถ้าตรวจส่งได้ บันทึก contact พร้อมใช้งานและไม่แสดงคำเตือน ไม่บังคับคนเก่ากด Start ซ้ำ; timeout/401/429/5xx ไม่ตีความว่ายังไม่ Start จึงไม่เตือน กรณี missingID/disabled ไม่แสดงคำเตือน Start ตามขอบเขตใหม่
- ผลปุ่มแอดมินทดสอบส่งข้อความสำเร็จบันทึกพร้อมใช้งานทันที และ sendMessage ปกติที่ Telegram ตอบ ok:true ก็ยืนยัน contact ได้ กลุ่ม/IDลบไม่บันทึกเป็นผู้ใช้ส่วนตัว หาก Telegram ระบุ chat not found/blocked/cannot initiate จึงบันทึกส่งไม่ได้ เก็บ network failure แยกและไม่ทำสถานะเก่าหาย แก้ telegram_api_request ให้ดู ok ใน JSON ไม่ถือ HTTP200 อย่างเดียวว่าส่งสำเร็จ
- CSS/JS v20261120-02 Chromium 1440/390/320 สว่าง/มืดตรวจไม่กระพริบคำเตือนก่อนทราบผล ready/unknown ไม่เห็นคำเตือน เฉพาะneeds_startแสดง/ปิดได้และไม่มีoverlayค้าง ชุดเฉพาะ40testsผ่าน ยังไม่เรียก API ตรวจบัญชีจริงหรือส่งข้อความจริงจากเครื่องมือในรอบนี้
- ตรวจรวมหลังปรับตามผู้ใช้ครบ430testsผ่าน131.749วินาที แก้ mocksเก่า2จุดให้คืน JSON ok:true ตามผลจริงTelegram ตรวจคอม/มือถือ/สว่าง/มืดผ่าน ไม่เปลี่ยนmodelเพิ่มจากcore0029เดิม ยังไม่push

- ดึง main ล่าสุดตามผู้ใช้เป็น eadc8e2 (รวม PR9/10/12 และ CIAM2.13/password hardening ของหัวหน้า) working tree ก่อนแก้สะอาด, check/migrate --check ผ่าน, login200 ไม่แก้ security policy
- ผู้ใช้ยืนยัน: แอดมินกรอก Telegram User ID เหมือนเดิม ไม่ผูกอัตโนมัติ; คำเตือนปิดข้ามได้ และเตือนใหม่เมื่อ login ครั้งถัดไป
- เพิ่มแถบเตือนใน base หลัง login แยกยังไม่มี ID/ยังไม่เปิดแจ้งเตือน/ยังไม่ยืนยัน Bot ปุ่มเปิด Bot อ่าน username จาก getMe เฉพาะผู้ใช้คลิกและ cache เฉพาะ username 15นาที ไม่มี Telegram API call ระหว่าง render/login ปิดคำเตือนด้วย POST+CSRF และ session; user_logged_in reset การปิดทั้ง local/AD/SSO ไม่บังคับเชื่อมก่อนเข้าใช้ ไม่เตือนขัดหน้าบังคับเปลี่ยนรหัสผ่าน
- เพิ่ม core0029/TelegramBotContact เก็บสถานะต่อ bot fingerprint+Telegram User ID ไม่แก้ข้อมูล User; /start ผ่าน webhook secret และ private from/chat ตรงกันบันทึกยืนยัน+audit, ยืนยันซ้ำไม่ส่งซ้ำ, หลัง commit ตอบรับใน Botหนึ่งข้อความ; private callback ยืนยันว่าติดต่อ Bot ได้, my_chat_member blocked กลับมาเตือน; ใช้ update_id กันซ้ำและ out-of-order ไม่ส่งคำยืนยันหรือข้อความจริงในรอบพัฒนา
- ปุ่มเปิด Bot ไป t.me/<username>?start=notifications ไม่บรรจุ User ID หรือ token ไม่ออโต้เปิดรับแจ้งเตือน/ไม่เปลี่ยน ID ถ้าแอดมินเปลี่ยน ID หรือ Bot credential ต้องมีหลักฐานของค่าปัจจุบัน ผู้ใช้เก่าที่ Start ก่อนมี feature อาจต้องกด Start อีกครั้งเพื่อยืนยันสถานะ ไม่อ้างว่าทราบประวัติย้อนหลัง
- คำสั่ง set_telegram_webhook เปลี่ยน allowed_updates เป็น callback_query/message/my_chat_member โดยคง approval callbacks เดิม หลังนำขึ้น VPS ต้อง migrate และกด “เชื่อมต่อ Webhook” ในตั้งค่าระบบหนึ่งครั้งเพื่อเริ่มรับ Start; รอบนี้ไม่ได้เรียก setWebhook/ไม่สลับปลายทาง Bot
- สำรอง localDB เป็น output/telegram-reminder-20261120/before-telegram-reminder-20261120.dump (นอกGit) แล้ว apply core0029 local แล้ว ผลทดสอบชุดเกี่ยวข้อง33ผ่าน, ชุดรวม423ผ่าน123.127วินาที, model/migration check ไม่มีตกค้าง, diff check ผ่าน
- Chromium real dashboard templates 1440/390/320 สว่าง/มืดครบ3สถานะ ไม่ล้น ปิดแล้ว POSTครั้งเดียว ไม่มี loading overlayค้าง/ไม่กลับมาในหน้าอื่น errorกดใหม่ได้ ตรวจภาพแล้ว output/petty-ui-check/telegram-reminder-390-light-20261120.png และ -dark- ไม่ทดสอบ Start Bot จริงเพราะจะต้อง register webhook ส่วนของenvironmentนั้นก่อน ยังไม่ commit/push/deploy

## 18 พฤศจิกายน 2026 — การทดสอบ Two-Way Reconciliation และการลบบัญชี Local Account (Sec1)

- **สถานะการส่งมอบโค้ดล่าสุดบน `origin/Sec1`:**
  - โค้ดยกระดับ v2.13.0 ทั้งหมดผ่านการทดสอบ 177/177 tests และ commit/push ขึ้น `origin/Sec1` เรียบร้อยแล้วที่ commit `baad8eb54a22ec538a336cba2939b5c2e65eb683`
  - ป้ายเวอร์ชันบนหน้าจอ Central IAM Console แสดง `✓ v2.13.0 (ตรงสเปกล่าสุด)` สีเขียวเรียบร้อยแล้ว

- **ผลการทดสอบการจัดการวงจรชีวิตบัญชี (Account Lifecycle: Disable vs Delete เคส `Test.1`):**
  1. **การปิดใช้งาน (Disable):**
     - เมื่อกด `[ ปิดใช้งาน ]` ที่ PettyCash $\rightarrow$ Central IAM ปรับสถานะเป็น Inactive พร้อมระบุ `status_origin = 'SPOKE_APP'` และเหตุผล `"ระงับสิทธิ์โดย PettyCash (Heartbeat Sync)"` อย่างถูกต้องตามกฎ *First-Action Wins* (หมวด D.6.1)
  2. **ความแตกต่างระหว่าง "กดลบ (Delete)" vs "กดปิดใช้งาน (Disable)":**
     - **กดลบโดยตรงขณะที่ยัง Active:** CIAM ยังมองว่าบัญชีมีสิทธิ์อยู่ เมื่อไม่พบบัญชีในระบบลูก CIAM จะเข้าใจว่าเกิด Data Loss และเข้ากฎ *Account Preservation & No Blind Deletion* (หมวด D.6.3) โดยปรับเป็น `PENDING_PROVISION` และสั่ง Re-provision คืนกลับมาที่ PettyCash
     - **ปิดใช้งานก่อนแล้วค่อยลบ:** PettyCash ปิดใช้งาน $\rightarrow$ CIAM บันทึกเป็น Inactive $\rightarrow$ จากนั้น PettyCash ลบบัญชี $\rightarrow$ เมื่อซิงก์รอบถัดไป CIAM จะสั่ง `db.delete(stale)` ลบ Mapping ออกจาก CIAM ถาวร และ `cleanup_orphan_identities` จะลบ Identity ออกจาก Directory ของ CIAM ด้วย
  3. **การทำงานของปุ่มซิงก์ (PettyCash Sync vs CIAM Sync):**
     - **ปุ่ม "⚡ ซิงก์บัญชีผู้ใช้กับ CIAM ทันที" บน PettyCash:** ทำงานผ่าน Mode C Heartbeat (`run_agent_cycle(is_full_sync=True)` $\rightarrow$ `POST /api/v1/agent/heartbeat`) ข้อความ *"ดำเนินการ 0 คำสั่ง"* หมายถึงไม่มีคำสั่งตกค้างจาก CIAM ส่งมาให้ประมวลผล แต่เนื่องจากใน `agent.py` ของ Central IAM ปัจจุบันยังขาด Logic ส่วน Stale Account Pruning บัญชีที่ถูกลบจึงยังไม่ถูกกวาดออกจากหน้าจอ CIAM ทันที
     - **ปุ่ม "ซิงค์" บนการ์ด Spoke ของ CIAM:** ทำงานผ่าน Mode A REST API (`POST /api/v1/applications/{app_id}/sync` $\rightarrow$ `sync_single_application` ใน `scheduler.py`) ซึ่งมี Stale Account Pruning อยู่แล้ว จึงกวาดบัญชี `Test.1` ออกจากหน้าจอ CIAM ได้ทันที
  4. **คำแนะนำทางเทคนิคส่งต่อให้ทีม Dev Central IAM:**
     - ให้เพิ่มบล็อกโค้ด Stale Account Pruning และ `cleanup_orphan_identities(db)` ใน `backend/app/api/v1/agent.py` (ฟังก์ชัน `handle_agent_heartbeat` เมื่อ `payload.accounts is not None`) เพื่อให้การกดซิงก์จากหน้า Spoke ทำการกวาดบัญชีที่ลบแล้วออกจากหน้าจอ CIAM ได้ทันทีแบบเรียลไทม์

## 18 พฤศจิกายน 2026 — อัปเกรดระบบรองรับ Central IAM Standard v2.13.0 (Sec1)

- **ขอบเขตงาน & ฐานโค้ด:**
  - พัฒนาต่อบน branch `Sec1` (ไม่มี Schema Migration ใหม่: `makemigrations --check --dry-run` = `No changes detected`) เพื่อยกระดับการเชื่อมต่อ Central IAM จาก v2.12.0 เป็น **v2.13.0** (One-Way AD Governance, Local Account Initial Password Provisioning, Strict Real DB Persistence และ Framework Version Handshake; เว้นหมวด E In-App AI Copilot เนื่องจาก PettyCash ยังไม่มีหน้าต่างแชท AI)

- **รายการปรับปรุงที่ดำเนินการ:**
  1. **Framework Version Handshake (`2.13.0`):**
     - ส่ง `"framework_version": "2.13.0"` ใน `GET /api/auth/sso/config/` (`apps/accounts/views.py`), `GET /api/v1/directory/accounts/` และ `/api/directory/accounts` (ทั้งใน JSON และ Header `X-CIAM-Framework-Version`), และใน payload ของ `POST /api/v1/agent/heartbeat` (`apps/core/ciam_agent.py`)
  2. **Group B & SSO Audit Enhancements (`apps/accounts/views.py`, `apps/accounts/ciam_sso.py`):**
     - `sso_authorize_url_view` (`/api/auth/sso/authorize-url/`): ตรวจสอบ `ciam_sso_enabled` และ `ciam_break_glass_active` (คืน HTTP `503` เมื่อปิดหรืออยู่ในโหมด Break-Glass) และรองรับ `redirect_uri` ทั้งแบบ Form และ JSON
     - `exchange_code_and_login`: บันทึก `ciam_origin_ip` และ `browser_ip`/`client_ip` (สกัด IP แรกจาก `X-Forwarded-For`) ลงใน `TransactionLog`
     - `sso_break_glass_toggle` (`/api/auth/sso/break-glass-toggle/`): รองรับ JSON body (`break_glass_active`, `reason`), บันทึก `prev_state` และ `reason` ใน `TransactionLog`, และส่งแจ้งเตือน Telegram เมื่อตั้งค่าไว้
  3. **Group C Inbound Directory & Real DB Persistence (`apps/accounts/views.py`, `apps/accounts/middleware.py`, `config/urls.py`):**
     - เพิ่ม Fallback routes `/api/directory/accounts` และ `/api/directory/accounts/<username>/status` คู่กับ `/api/v1/...` และขยายการยกเว้นใน `PasswordRotationMiddleware._is_m2m_directory_request` (เฉพาะเมื่อส่ง `X-Management-API-Key`)
     - ตรวจสอบ `X-Management-API-Key` ร่วมกับ Origin IP Whitelist (`X-CIAM-Origin-IP` → `X-Origin-IP` → `X-Forwarded-For` → `REMOTE_ADDR`, รองรับ `157.173.219.153`, Loopback, `172.18.0.1`, Office WANs และ `ad_origin_ip`)
     - `GET /api/v1/directory/accounts`: คืน `application_name`, `framework_version`, `total_accounts`, `active_accounts`, `inactive_accounts`, ข้อมูลบัญชีครบฟิลด์ (`id`, `group_name`, `telegram_chat_id`, `last_login_at`, `created_at`, `updated_at`) และรองรับ filter `status`, `department`, `search`
     - `POST /api/v1/directory/accounts` (`@csrf_exempt`): สร้างและ commit บัญชีจริงลงตาราง User (`201 Created`, ตอบ `409 Conflict` เมื่อชื่อซ้ำ case-insensitive) รองรับทั้ง One-Way AD (`use_ad_auth=true`) และ Local Account (`use_ad_auth=false` พร้อม Hash `password` และตั้ง `must_change_password`, บังคับสิทธิ์เริ่มต้น Least Privilege ไม่ตั้งเป็น `ผู้ดูแลระบบ`, และไม่บันทึกรหัสผ่านลง Log)
     - `PATCH /api/v1/directory/accounts/<username>/status` (`@csrf_exempt`): เปิด/ปิดสิทธิ์บัญชี, ป้องกันบัญชีใน `PROTECTED_ACCOUNTS` / `is_superuser` / ผู้ดูแลระบบคนสุดท้าย (`403`), และตัด active sessions ทันทีผ่าน `invalidate_user_sessions`
  4. **Mode C Outbound Agent (`apps/core/ciam_agent.py`):**
     - รวมศูนย์ `provision_ciam_user` ใช้ร่วมกันระหว่าง `execute_local_command("PROVISION_USER", ...)` และ `POST /api/v1/directory/accounts`
     - อัปเดต `run_agent_cycle` ให้ดึง `assigned_accounts` จาก Response เพื่อส่ง metadata (`use_ad_auth`, `full_name`, `email`, `department`, `role`, `password`, `must_change_password`) และอัปเดต `DISABLE_USER` ให้เรียก `invalidate_user_sessions(user)` ทันที

- **ผลตรวจหลังแก้ไขทั้งหมด (ในเครื่อง Windows / SQLite, `.venv\Scripts\python.exe`):**
  - `manage.py check`: ผ่าน (0 issues)
  - `manage.py makemigrations --check --dry-run`: `No changes detected`
  - `manage.py test apps.accounts.tests_security_ciam -v 2`: ผ่าน **45/45 tests** (`161.843s`)
  - `manage.py test apps.accounts apps.core -v 2`: ผ่าน **177/177 tests** (`314.090s`)
  - `git diff --check`: ผ่าน (ไม่มีปัญหา whitespace); commit และ push ขึ้น `origin/Sec1` เรียบร้อยแล้วที่ commit `baad8eb54a22ec538a336cba2939b5c2e65eb683`

## 18 พฤศจิกายน 2026 — อุดช่องว่าง Local Password Policy ของ Pettycash (Sec1)

- **ฐานโค้ดและขอบเขตงาน:**
  - Sync `Sec1` แบบ Fast-Forward ให้ตรงกับ `origin/main` ล่าสุด (`6e7ebfe3` / PR #9) โดยไม่เปลี่ยน Flow ธุรกิจของทีม Dev และไม่เพิ่ม Schema Migration ใหม่ (`makemigrations --check --dry-run` = `No changes detected`)

- **สรุปการปรับปรุงด้านความปลอดภัยครบทั้ง 4 ข้อ:**
  1. **บังคับรหัสหมดอายุและสถานะบังคับเปลี่ยนกับทุก API ที่ใช้ Session (`apps/accounts/middleware.py`, `apps/core/middleware.py`):**
     - `PasswordRotationMiddleware` ตรวจสอบอายุ 90 วัน, `password_changed_at IS NULL`, และ `must_change_password=True` ของ Local Account กับทุก API ที่ใช้ session (รวม `/api/settings/ciam-sso/`, `/api/settings/ciam-sso/test-connection/`, `/api/settings/ciam-agent/sync-now/`, `/api/auth/sso/break-glass-toggle/`, `/notifications/feed/`, `/settings/overview/health/`, `/profile/theme/`, `/settings/users/telegram/test/` และคำขอที่มี `Accept: application/json` หรือ `XMLHttpRequest`)
     - ตอบกลับ HTTP `403` JSON (`code`/`error_code="PASSWORD_CHANGE_REQUIRED"`, `reason`, `redirect_url="/profile/password/change/"`, `Cache-Control: no-store`) โดยไม่ redirect HTML
     - ยกเว้นเฉพาะ `/profile/password/change/`, `/logout/`, `/static/`, `/media/`, `telegram_webhook` และ `/api/v1/directory/accounts` (เฉพาะเมื่อส่ง `X-Management-API-Key` เท่านั้น); ไม่กระทบ AD Account, `/api/auth/sso/config/`, หรือ Service Integration อื่น และยกเว้น `/profile/password/change/` ใน `MaintenanceModeMiddleware`
  2. **Password Policy ชุดเดียวกันทุกช่องทาง & ห้ามใช้รหัสปัจจุบันซ้ำ (`apps/accounts/password_policy.py`, `config/settings.py`, `apps/accounts/models.py`, `apps/accounts/forms.py`, `apps/accounts/admin.py`):**
     - รวมศูนย์ตัวตรวจที่ `validate_password_complexity`, `validate_local_password`, `LocalPasswordPolicyValidator` (กำหนดใน `AUTH_PASSWORD_VALIDATORS`), `apply_local_password` และ `invalidate_user_sessions`
     - บังคับกติกาเดียวกัน (8–16 ตัวอักษร, ตัวพิมพ์ใหญ่, ตัวพิมพ์เล็ก, ตัวเลข, อักขระพิเศษ, ห้ามมี Username ปะปน, ห้ามใช้รหัสปัจจุบันซ้ำ) ครบทุกช่องทาง: หน้าโปรไฟล์ (`ProfilePasswordForm`), หน้าบังคับเปลี่ยน (`ForcedPasswordChangeForm`), จัดการผู้ใช้ (`UserManagementForm`), Django Admin Add (`PettyCashAdminUserCreationForm`) และ Django Admin Password Change (`PettyCashAdminPasswordChangeForm`)
     - Override `User.set_password()` และ `User.save()` ใน `apps/accounts/models.py` เพื่อซิงก์ `password_changed_at` และ `must_change_password` สม่ำเสมอทุกช่องทาง และตั้ง `password_changed_at` เป็น `readonly_fields` ใน Django Admin
  3. **การ Reset รหัสผ่าน, พฤติกรรม Session, และแผน Migration/Rollout บัญชีเดิม (`apps/accounts/views.py`, `apps/accounts/admin.py`, `apps/accounts/management/commands/audit_local_passwords.py`):**
     - **Admin Reset (UI `user_edit` & Django Admin `user_change_password`):** ตั้ง `must_change_password=True` และอัปเดต `password_changed_at` เฉพาะ Local Account (ไม่กระทบ AD), ตัด session เดิมของบัญชีเป้าหมายทันทีด้วย `invalidate_user_sessions`, และบันทึก `AdminAuditLog` + `TransactionLog` โดยไม่บันทึกรหัสผ่าน
     - **User Self-Change (`/profile/signature/`, `/profile/password/change/`):** คง session ปัจจุบันผ่าน `update_session_auth_hash` และตัด session อื่นของผู้ใช้เดียวกันบนอุปกรณ์อื่นทันที
     - **บัญชีเดิมที่ `password_changed_at IS NULL`:** เลิกใช้วันสร้างบัญชี (`date_joined`) หรือเวลาปัจจุบันแทน โดย `is_password_expired()` คืน `(True, 0)` ทันที (ไม่แต่งวันที่ปลอมลงฐานข้อมูล)
     - **เครื่องมือสำรวจ & แผน Rollout / Rollback:**
       - เพิ่มคำสั่ง read-only `python manage.py audit_local_passwords [--json]` (ใน SQLite ทดสอบในเครื่องพบ 1 บัญชี Local คือ `secadmin` มี `password_changed_at` ครบ, 0 affected; **ต้องรันคำสั่งนี้บน Production DB แบบ read-only ก่อน deploy** เพื่อระบุจำนวนบัญชี Local เดิมและ session จริงที่ได้รับผลกระทบ)
       - **ความเสี่ยง:** บัญชี Local เดิมบน Production ที่ `password_changed_at IS NULL` ทั้งหมดจะถูกบังคับเปลี่ยนรหัสผ่านพร้อมกันทันทีหลังเปิดใช้ (AD/SSO ไม่ได้รับผลกระทบ)
       - **แผน Rollout:** (1) รัน `audit_local_passwords --json` บน Production แบบ read-only, (2) แจ้งผู้ดูแลและผู้ใช้ Local ล่วงหน้าพร้อมเตรียมช่องทางช่วย reset, (3) Deploy ตาม `deploy/deploy.sh` (สำรอง DB ตามขั้นตอนปกติ โดยไม่มี migration ใหม่) และติดตาม `TransactionLog`
       - **แผน Rollback:** เนื่องจากไม่มีการแก้ Database Schema จึงสามารถ rollback release กลับ SHA เดิมก่อนหน้าได้ทันทีโดยข้อมูลไม่เสียหาย
  4. **รายการไฟล์ที่ปรับแก้/เพิ่ม และผลการทดสอบ:**
     - **แก้ไขเพิ่มเติมรอบตรวจ PR #10 (P1 / P2 / CI Secret Scan):**
       - **P1 (`apps/accounts/models.py`):** Override `User.check_password()` ตั้งแฟล็ก `_is_rehashing` ระหว่างตรวจรหัสผ่าน เพื่อแยก Django password hash upgrade (rehash) ออกจากการเปลี่ยนรหัสจริง ไม่ล้าง `must_change_password` และไม่รีเซ็ต `password_changed_at`
       - **P2 (`config/settings.py`, `apps/accounts/password_policy.py`, `apps/accounts/forms.py`):** คง `AUTH_PASSWORD_VALIDATORS` เดิมทั้ง 4 ตัว (`UserAttributeSimilarityValidator`, `MinimumLengthValidator`, `CommonPasswordValidator`, `NumericPasswordValidator`) ร่วมกับ `LocalPasswordPolicyValidator` และเรียกใช้ทุกช่องทางผ่าน `validate_local_password` (ป้องกัน `"Password1!"` และรหัสคล้ายข้อมูลส่วนตัวผู้ใช้)
       - **CI Secret Scan (`apps/accounts/tests_security_ciam.py`, `.gitleaksignore`):** เปลี่ยน dummy M2M key ในเทสเป็น `"test_management_api_key_valid"` และเพิ่ม `.gitleaksignore` เฉพาะ 2 fingerprint ของ test fixture ใน commit `c451872` โดยไม่ปิด scanner ทั้งชุด
     - **ไฟล์ที่เปลี่ยน/เพิ่ม:** `apps/accounts/password_policy.py`, `config/settings.py`, `apps/accounts/models.py`, `apps/accounts/middleware.py`, `apps/core/middleware.py`, `apps/accounts/forms.py`, `apps/accounts/views.py`, `apps/accounts/admin.py`, `apps/accounts/management/__init__.py`, `apps/accounts/management/commands/__init__.py`, `apps/accounts/management/commands/audit_local_passwords.py`, `apps/accounts/tests_security_ciam.py`, `.gitleaksignore`, `handoff.md`, `memory.md`
     - **ผลตรวจล่าสุด (หลังแก้ PR #10 ที่ commit `33f8122`):**
       - **ในเครื่อง (Windows / SQLite):** `manage.py check` ผ่าน, `makemigrations --check --dry-run` (`No changes detected`), `git diff --check` ผ่าน, `apps.accounts` ผ่าน **74/74 tests** (รวม `LocalPasswordPolicyHardeningTests` 10/10 ครอบคลุม rehash P1 ทั้งกรณีหมดอายุ 100 วันและ `must_change_password=True`, รหัสยอดนิยม `"Password1!"`/ข้อมูลคล้ายผู้ใช้ P2 ทุกช่องทาง, วันที่ 89/90, legacy `None`, รหัสผิดทุกเงื่อนไข, รหัสเดิมซ้ำ, create/change/reset UI+Admin, session invalidation, API ก่อน/หลังหมดอายุ, ข้อยกเว้น change/logout, AD และ integration regression) และ `apps.core` ผ่าน **100/100 tests**
       - **GitHub Actions บน PR #10 (`Security & Build Gatekeeper` Run `44229428824`, head `33f8122a`):** ผ่านครบทั้ง 3 jobs ได้แก่ **Leaked Secret Scan** (`completed success`), **Dependency Vulnerability Scan** (`completed success`) และ **Django Tests & Container Build** บน Ubuntu + PostgreSQL 17 (`completed success`: **`Ran 403 tests in 151.030s — OK`**, `No changes detected`, Docker build & deploy script checks ผ่าน)
     - **หมายเหตุขอบเขต & ก้าวต่อไป:**
       - Push ขึ้น `origin/Sec1` (commits: `c451872` → `dd0ad4f` → `33f8122`) และเปิด **PR #10** (https://github.com/ITWA-PCL/pettycash/pull/10) เข้า `main` สถานะ `open`, `merged=False`, `mergeable=True` (`clean`) รอพี่โอ๊ต review เพื่อตัดสินใจ merge และ deploy (หากต้องการบังคับเปลี่ยนรหัสครั้งแรกเมื่อสร้างบัญชีใหม่ หรือเก็บ password history เกินรหัสปัจจุบัน ให้เปิดเป็น requirement แยกในรอบถัดไป)
       - บันทึกรายละเอียดรอบปิดท้ายนี้ไว้ใน `handoff.md` / `memory.md` ในเครื่องก่อน (ยังไม่ commit/push ซ้ำเพื่อไม่ให้ทริกเกอร์ CI รอบใหม่โดยไม่จำเป็น)

## ปิดงาน 14 พฤศจิกายน 2026 — ผู้ใช้อนุมัติ push

- ส่งสำเร็จ commit โค้ด 3cebc3a บน origin/process-flow เปิด PR #9 https://github.com/ITWA-PCL/pettycash/pull/9 เข้า main รอเจ้าของตรวจ ไม่มีการ merge/deploy งานนี้ บันทึกเลข PR เพิ่มเป็น commit เอกสาร

- อนุมัติส่งงานค้างวันที่13–14: จัดแนวโปรไฟล์/ออกจากระบบ, login SSO โทนน้ำเงินแบบปุ่มหลักขนาดบาง44px, มือถือปรับตามความสูงจอให้ปุ่มหลักอยู่ใน viewport (ก่อนเปิดคีย์บอร์ด), สวิตช์ SSO/Break-Glass จุดเดียว, chevron dropdown และ Work location อิงโปรไฟล์/เปลี่ยนได้
- ฐาน main ล่าสุด115b981 มี CIAM ของหัวหน้าอยู่ครบ ไม่แก้ protocol/endpoint/keys/นโยบาย security ส่งเฉพาะ8ไฟล์โค้ด/ทดสอบ/docs ไม่มี .env/DB/export/ภาพตัวอย่าง
- ก่อนส่งตรวจชุดที่เกี่ยวข้องรวม100testsผ่าน20.601วินาที, Chromiumมือถือ5ขนาดปุ่มไม่จม พร้อมหน้าขอเบิกคอม/มือถือ/มืด/สว่าง, read-only audit23GET200, git diff check ผ่าน งานรอบนี้ไม่มี migration ใหม่
- ตรวจ remote process-flow มี merge commit b76397e ที่เนื้อหาเหมือนฐาน7630801 ก่อนหน้านี้ จึงรวมประวัติ branch ตามปกติก่อน push ไม่ force push เปิด PR เข้า main เพื่อเจ้าของตรวจ ไม่ merge/deploy VPS/เปลี่ยน Webhook

## 14 พฤศจิกายน 2026 — sync main ที่มี CIAM ของหัวหน้าแล้ว

- ผู้ใช้ขอเช็กภายใน/ลูกศร dropdown/Work location: เปลี่ยนลูกศร searchable select จากอักขระเล็กเป็น chevron เส้น CSS จัดกึ่งกลางและหมุนเมื่อเปิด เพิ่มลูกศร SVG แบบเดียวกันให้ native single select รองรับมืด ไม่เปลี่ยนกลไกค้นหา/เลือก CSS v20261114-07
- Work location แก้ ModelForm initial จาก setdefault เป็นค่าของ requester สำหรับคำขอใหม่ (model default HQ เคยมีอยู่ก่อนจึงไม่โดน setdefault ทับ) เลือก HQ/BRANCH ตามโปรไฟล์ และเปลี่ยนในคำขอได้โดยไม่แก้โปรไฟล์ คำขอเดิมคงสถานที่ที่บันทึกไว้ เพิ่ม regression 3 เคส
- ชุด demo requirements+expense month/payer 37 tests ผ่าน; Chromium actual claim form จำลองโปรไฟล์ BRANCH ใน memory ตรวจเริ่มกาญจนบุรี เปลี่ยนเป็น HQ ส่ง FormData ถูก ลูกศรหมุน 1440/390/320 สว่าง/มืดไม่มีล้น/JS error CIAM mobile fit 5ขนาดผ่านซ้ำ; read-only audit 23GETทั้งหมด200 ไม่มี migration/ไฟล์อ้างอิงหาย ไม่ส่งฟอร์มหรือออกHTTPจริง ตัวอย่าง work-location-390-light-20261114.png ยังไม่ push

- สี SSO ล่าสุดผู้ใช้ให้คล้าย Login: ใช้ gradient #0c5cbd → #1684df ตัวอักษรขาวเหมือนปุ่มหลัก คงสูง44pxและ layout มือถือที่ตรวจแล้ว CSS v20261114-06 browser5ขนาดปุ่มไม่จมผ่านซ้ำ ยังไม่ push

- ล่าสุดผู้ใช้เน้นมือถือปุ่มต้องไม่จม: SSO เปลี่ยนเป็น var(--blue-100) ฟ้าอมเทา/ขอบบางให้เข้ากับ AD tabs สูง44pxกว้างเต็มเหมือนเดิม มือถือ hero ลด156px และ112pxเมื่อจอสูงไม่เกิน740px ลด gaps/paddingโดยปุ่มยังสูงอย่างน้อย44px ช่องกรอก16pxกัน iOS autozoom เอา autofocus ออกจาก username กันบังคับเลื่อนเมื่อเปิดหน้า คง autocomplete/required/SSO/security ทุกอย่าง CSS v20261114-05
- Chromium ตรวจจริง template 390x844/393x852/375x667/360x640/320x568 เปิดหน้า scrollY=0 ปุ่มหลักอยู่ใน viewport ทุกขนาด ไม่ล้นแนวนอน พร้อมทดสอบ AD/local/password toggle/anti-bot fields/สวิตช์เดิมผ่าน ไม่จำลองคีย์บอร์ด Safari จริง ไม่ล็อก overflow เพื่อให้ยังเลื่อนได้ตอนมีคีย์บอร์ด/ข้อความ error ตัวอย่าง ciam-login-fit-390x844-20261114.png และ ciam-login-fit-320x568-20261114.png ยังไม่ push

- ปรับ SSO ล่าสุดให้บางลงสูง44px (กว้างเท่าปุ่มหลัก) ฟ้าเข้มขึ้น #cfe5fc/hover#bddbf9 ปุ่มหลักเดิม CSS v20261114-04 Chromium 4ขนาดผ่าน ยังไม่ push

- จัดกลางฟอร์มบนมือถือในแนวนอน เว้นเหนือฟอร์มเพียง20px ไม่ center แนวตั้งจนเกิดช่องขาวกว้างและดันปุ่มหลักลงต่ำ

- ดีไซน์ login ล่าสุดอีกครั้งตามผู้ใช้: SSO พื้นฟ้าอ่อน ตัวอักษรน้ำเงิน กว้างเต็มฟอร์ม/สูง52pxเท่าปุ่ม AD/local ซึ่งคงสีน้ำเงินเดิม จัด panel มือถือกึ่งกลางพื้นที่ว่าง ลด gap และรองรับ safe-area iPhone จอ320ลดฟอนต์ปุ่มหลักกันตัดสองบรรทัด CSS v20261114-03 ตรวจ Chromium 1440/768/390/320 ยืนยันขนาดและแนวปุ่มทั้งสองเท่ากัน ไม่มีล้น ยังไม่ push

- ปรับดีไซน์ปุ่ม login ล่าสุดตามผู้ใช้: คืนปุ่มเข้าสู่ระบบหลัก AD/local เป็น gradient สีน้ำเงิน/เงา/ขนาดเดิม เอา override แบบเส้นขอบออก ลด SSO เป็นปุ่มรองเส้นขอบบาง พื้นโปร่ง สูง 40px ความกว้างตามเนื้อหา จัดกลาง ไอคอน/ฟอนต์เล็กลง CSS v20261114-02 ตรวจ Chromium ทั้ง 4 ขนาดผ่านซ้ำ ยังไม่ push

- ปรับดีไซน์ตามรูปผู้ใช้: ปุ่ม login SSO ใช้ SVG shield/arrow แทน emoji โทนน้ำเงินเดียวกับระบบ เอา inline style ออก จัดระยะ divider และฟอร์มให้กระชับ เมื่อมี SSO ให้ปุ่ม AD/local เป็นแบบเส้นขอบเพื่อแยกน้ำหนัก; มือถือลด hero เหลือขั้นต่ำ 200px จัดรูปให้อยู่ในกรอบไม่ทับข้อความและปรับระยะฟอร์ม/ปุ่ม
- หน้า system_settings พบ ciam_sso_enabled/ciam_break_glass_active ถูก render ซ้ำทั้ง generic business fields และสวิตช์ CIAM จึงยกเว้นสองช่องจาก generic loop เหลือสวิตช์เดิมใน CIAM จุดเดียว จัดข้อความ/สี amber ของ Break-Glass/mobile overflow CSS version 20261114-01 ไม่แก้ forms/views/SSO endpoints/เงื่อนไข login
- ตรวจ CIAM+core 63 tests ผ่าน Chromium actual templates 1440/768/390/320px ไม่ล้น ไม่ทับ hero, AD/local/password toggle/timing guard/honeypot อยู่ครบ SSO href เดิม สวิตช์อย่างละ 1 ช่องและสลับได้ ไม่ส่งฟอร์มจริง ตัวอย่าง output/petty-ui-check/ciam-login-390-20261114.png และ ciam-settings-390-20261114.png; preview ใช้ flag ใน memory และ read-only DB ไม่เปิด SSO หรือแก้ค่าเชื่อมต่อจริง ยังไม่ commit/push/deploy

- ผู้ใช้ขอให้ local ตรงกับงานที่หัวหน้า merge ก่อนปรับดีไซน์: fetch main/process-flow พบ main ล่าสุด 115b981 (merge PR#8 Sec1) มี Central IAM/SSO/M2M, password rotation/complexity, bot defense, หน้า login และตั้งค่าใหม่; origin/process-flow ยัง b76397e
- สำรองงานจัดแนวโปรไฟล์/ออกจากระบบ 4 ไฟล์ไว้ output/sync-main-20261114 และ Git stash ชื่อ Preserve local header alignment before CIAM main sync 2026-11-14 จากนั้น fast-forward local process-flow ไป 115b981 ตรง origin/main ไม่มีการแก้ security flow ของหัวหน้า นำ CSS/base และบันทึกวันที่ 13 กลับโดยเก็บบันทึกของหัวหน้าครบ
- อัปเดต image local จาก requirements ใหม่ที่เพิ่ม PyJWT สำรอง PostgreSQL ก่อน migration เป็น output/sync-main-20261114/before-ciam-20261114.dump (128275 bytes, อยู่นอก Git) ใช้ accounts.0014/0015 และ core.0028 สำเร็จ แล้ว recreate web/daily-reminders/log-cleanup ด้วย image ใหม่
- ทดสอบ apps.accounts 64 tests ผ่าน (รวม CIAM 32 tests) ฐานทดสอบแยก; local /login/ HTTP200; diff check ผ่าน ไม่ได้ทดสอบ SSO จริงกับ CIAM หรือคัดลอก key/ค่าจริงจาก VPS ไม่เปลี่ยน Webhook ไม่ push/deploy รอผู้ใช้ระบุจุดดีไซน์
- งานยังไม่ commit: จัดแนวโปรไฟล์/ออกจากระบบเดิม + handoff/memory เท่านั้น โค้ด CIAM เป็นงาน main ของหัวหน้าที่ดึงมาแล้ว

## 14 พฤศจิกายน 2026 — อัปเกรดระบบ Central IAM (Sprint 61) และเชื่อมต่อสถานะ SSO กับ APEX

- **บริบทข้ามโครงการ (Cross-Workspace Status สำหรับกลับมาทำต่อได้ทันที):**
  - รอบงานนี้ดำเนินการพัฒนาในโฟลเดอร์ `D:\Python\Central-IAM` (Push ขึ้น `origin/main` แล้วที่ Commit `b2bb697`) และเตรียมแพตช์ฝั่ง `D:\Python\APEX` (ยังอยู่ใน Local เพื่อรอทีม Dev ของ APEX Push ตาม Process ของทีม)
  - ฝั่ง **`D:\Python\Pettycash`** ไม่มีการแก้ไขโค้ดเพิ่มเติมจากรอบวันที่ 13 พฤศจิกายน 2026

- **สรุป 4 การปรับปรุงหลักที่เสร็จสมบูรณ์และทดสอบผ่าน 100% (Zero Breaking Changes):**
  1. **Zero-System Orphan Identity Cleanup (`Thanasit.C` Fix):** กรองบัญชี 0 ระบบออกจาก `/directory/users` (`directory.py`) และทำความสะอาด `MasterIdentity` ที่ไม่มีระบบผูกเลยใน `scheduler.py` + `initial_data.py`
  2. **Redundant AD Gateway & Multi-VPN Cluster:** รองรับ AD Auth > 1 Server / VPN Channel ใน `SystemSetting("ad_gateway_cluster")` พร้อม Smart Failover (หยุดทันทีเมื่อ 400/401/403/404/422 เพื่อไม่ล็อก AD ซ้ำ), API `/applications/ad-cluster/*` และหน้าแก้ไขจริงใน `/settings` (`settings/page.tsx`)
  3. **SSO App Portal Personalization (`/portal`):** เก็บลำดับการ์ด (`app_order`) จากการ Drag-and-Drop และธีม `light` / `dark` รายบุคคลใน `AdminUser.portal_preferences` (`PUT /api/v1/auth/portal-preferences` + `portal/page.tsx`)
  4. **แก้ไขสถานะ `Apex` Break-Glass และ Whitelist IP (`58.8.188.214` → `157.173.219.153`):**
     - ฝั่ง **CIAM** (`b2bb697`): เปลี่ยน IP Hardcode ทั้งหมดใน `applications/page.tsx`, เพิ่ม Fallback ไปตรวจ `/api/auth/session` ใน `RestApiConnector._probe_spoke_sso`, และไม่ตีความ M2M Ping ล้มเหลวเป็น `DISABLED` (`applications.py`, Auto-heal ใน `initial_data.py`)
     - ฝั่ง **APEX (Local - รอทีม Dev Push):** แก้ไข 3 ไฟล์ ได้แก่ `app/src/security/rbac.js`, `app/src/security/ciam.js`, `app/src/db/postgres.js` เปิด Public Route `GET /api/auth/sso/config` และเพิ่ม `172.18.0.1` ร่วมกับ `157.173.219.153` ใน `ciam_allowed_ips`

- **ผลการตรวจสอบล่าสุด:**
  - Central-IAM Backend: **`pytest` 98/98 passed**
  - Central-IAM Frontend: **`npx tsc --noEmit` 0 errors**
  - APEX Security & Compile: **`node scripts/verify-local.js` 0 errors**

- **ก้าวต่อไปเมื่อกลับมาพัฒนาต่อ:**
  1. Deploy **Central-IAM** บน Production VPS (`/var/www/Ciam`) ด้วย `git pull` แล้ว `docker compose build api web` และ `docker compose up -d api web`
  2. ทดสอบเพิ่ม On-Prem VPN AD Server (#2 Failover) ในหน้า `/settings`, ทดสอบลากวาง + Dark/Light Mode บน `/portal` และยืนยันการ์ด **Apex** เปิดรับ SSO ปกติ
  3. แจ้งทีม Dev ของ **APEX** Push การแก้ไขทั้ง 3 ไฟล์ใน `D:\Python\APEX` ขึ้น Git ตาม Process

---

## 13 พฤศจิกายน 2026 — จัดแนวโปรไฟล์/ออกจากระบบ (local ยังไม่ push)

- ผู้ใช้แจ้งหลัง merge หน้าเว็บเป็นมืด ตรวจ main และหน้า login VPS (release 325c03e) ไม่ได้บังคับมืด ผู้ใช้ยืนยันเปลี่ยนสว่างแล้ว refresh ยังสว่าง จึงคงค่าเริ่มต้น LIGHT และจำการเลือกต่อบัญชีตามเดิม ไม่แก้ theme หรือข้อมูลผู้ใช้
- ปรับโปรไฟล์/ออกจากระบบ: เดิมลิงก์ .88rem แต่ปุ่ม inherit 16px ทำให้ขนาดไม่เท่ากัน ใช้กฎร่วม font/weight/line-height/min-height 38px/inline-flex จัดกึ่งกลาง และจัด form ให้ตรงแนว อัปเดต CSS version 20261113-01 คง logout POST และพฤติกรรมมือถือเดิม
- Chromium ตรวจหัวเว็บจริงจาก template: 1440/520/390/360px โหมดสว่าง/มืด ขนาดฟอนต์/น้ำหนัก/ความสูง/แนวตั้งตรงกัน รูปตัวอย่าง output/petty-ui-check/header-actions-20261113-*; diff check ผ่าน ยังไม่ commit/push/deploy


## 13 พฤศจิกายน 2026 — พัฒนาระบบความปลอดภัยตามมาตรฐาน Central IAM v2.12.0 ครบทั้ง 5 ด้าน

- **1. นโยบายรหัสผ่านท้องถิ่น 90 วันและความซับซ้อน (หมวด G / ข้อกำหนด 13) — เฉพาะ Local Account:**
  - เพิ่มฟิลด์ `password_changed_at` และ `must_change_password` ในโมเดล `User` (migration `accounts.0014`)
  - ตรวจสอบความซับซ้อนเข้มงวด: 8 - 16 ตัวอักษร, พิมพ์ใหญ่ (A-Z) $\ge$ 1, พิมพ์เล็ก (a-z) $\ge$ 1, ตัวเลข (0-9) $\ge$ 1, อักขระพิเศษ $\ge$ 1 และห้ามมี Username ปะปน
  - เพิ่ม `PasswordRotationMiddleware` กักกันสิทธิ์เมื่อรหัสผ่านเกิน 90 วัน หรือติดแฟล็ก `must_change_password` บังคับเข้าหน้า `/profile/password/change/` เท่านั้น (ห้ามข้าม)
  - หน้าเปลี่ยนรหัสผ่านมี Interactive Real-time Checklist และคำนวณอายุรหัสผ่าน 90 วันอัตโนมัติ
  - ยกเว้นบัญชี Active Directory (`is_ad_auth = True`) ให้ใช้นโยบายของ AD ตามข้อกำหนด
- **2. ระบบป้องกันบอทและ Brute-Force 3 ชั้น (หมวด F):**
  - Layer 1: Sliding-Window IP Rate Limiting 10 requests / 60 วินาที พร้อม Corporate IP Whitelist
  - Layer 2: Decoy Honeypot Trap ฟิลด์หลอก `corporate_fax` และ `security_honey` ซ่อนสายตา ปฏิเสธแบบ Silent 401
  - Layer 3: Submission Velocity & Timing Guard ตรวจจับ `form_render_ts` ปฏิเสธคำขอที่เร็วกว่า 400ms (HTTP 400)
- **3. โครงสร้าง Central IAM Settings & Audit Logs (หมวด 1, 2, A):**
  - เพิ่มฟิลด์ OIDC/CIAM ใน `SystemSettings` (migration `core.0028`): `ciam_base_url`, `ciam_client_id`, `ciam_client_secret` (เข้ารหัสด้วย SecretTextField), `ciam_sso_enabled`, `ciam_break_glass_active`, `ciam_auto_provision_group`, `ciam_session_ttl_minutes`
  - สร้างโมเดล `TransactionLog` รองรับมาตรฐาน ISO 27001 Security Audit Trail
  - เปิด REST API `/api/settings/ciam-sso/` (GET Masked secret / PUT) และ `/api/settings/ciam-sso/test-connection/`
- **4. ระบบยืนยันตัวตน Single Sign-On OIDC / PKCE S256 (หมวด B & 5):**
  - รองรับ OIDC PKCE S256 (`/api/auth/sso/authorize-url/`), Asymmetric RS256 JWKS Signature Verification (`/auth/sso/callback/`), Auto-provisioning ผู้ใช้ใหม่ด้วยสิทธิ์ต่ำสุด (Least Privilege), และ RFC 9700 Seamless Portal Bounce (`/auth/start/`)
  - สวิตช์ฉุกเฉิน Break-Glass (`/api/auth/sso/break-glass-toggle/`)
  - ปรับ Responsive หน้า Login: แสดงปุ่ม SSO กะทัดรัดด้านบนสำหรับ Desktop, ด้านล่างสำหรับ Mobile, และ Clean Standard Login เมื่อปิด SSO
  - Seamless Logout: หากเข้าผ่าน SSO จะ Redirect กลับสู่ Central IAM Portal (`https://ciam.windowasia.com/portal`) อัตโนมัติ
- **5. การซิงก์บัญชีและระงับสิทธิ์ 1-Click Offboarding แบบ Mode C (หมวด D):**
  - พัฒนา `apps/core/ciam_agent.py` สำหรับส่ง Reverse Heartbeat ทุก 120s และรับคำสั่ง `DISABLE_USER`, `ENABLE_USER`, `PROVISION_USER`, `REQUEST_FULL_SYNC`
  - มี Guardrail ป้องกันการระงับสิทธิ์บัญชีผู้ดูแลระบบฉุกเฉิน (`admin`, `superadmin`, `emergency_admin`)
  - เพิ่มปุ่ม `[ ⚡ ซิงก์บัญชีผู้ใช้กับ CIAM ทันที ]` บนหน้ารายการผู้ใช้และหน้าตั้งค่าระบบ (`/api/settings/ciam-agent/sync-now/`)
- ผลการทดสอบ: ผ่านครบทั้ง 26 tests ใน `tests_security_ciam` และชุดทดสอบ `apps.accounts` รวม 58 tests ผ่าน 100%

## 13 พฤศจิกายน 2026 — ข้อกำหนดการ Push โค้ด

- **ข้อกำหนดสำคัญ (ยืนยันโดยผู้ใช้):** ในส่วนการทำงานของเราจะ push เข้าที่ branch `Sec1` เท่านั้น ห้าม push เข้า `main` หรือ branch อื่นโดยตรง
- **ขั้นตอนการส่งงาน (SOP) เมื่อทีม Sec1 แก้เสร็จ:**
  1. `git status` — ตรวจว่าอยู่บน branch `Sec1` เสมอ (หากไม่ใช่ให้หยุดทันที) และตรวจรายการไฟล์ว่า **ไม่มี** `.env`, รหัสผ่าน, ไฟล์ฐานข้อมูล หรือข้อมูลจริงปนเปื้อน
  2. `git add .` และ `git commit -m "security: อธิบายสิ่งที่แก้"`
  3. `git push -u origin Sec1` — push ขึ้น GitHub เฉพาะ branch `Sec1` เท่านั้น

## ปิดงาน 12 พฤศจิกายน 2026 — อนุมัติส่ง Git

- ส่งโค้ดสำเร็จ commit 794dfbd ขึ้น origin/process-flow เปิด PR #5: https://github.com/ITWA-PCL/pettycash/pull/5 (รอเจ้าของตรวจ/อนุมัติ) ไม่มีไฟล์งานค้างนอก commit หลังส่ง บันทึกเลข PR เพิ่มเป็น commit เอกสารแยก

- ผู้ใช้อนุมัติ push งานค้างทั้งหมดวันนี้: Web Health อัปเดตเอง, กฎเดือนค่าใช้จ่ายสิ้นเดือน + 5 วันพร้อมเตือน, ส่วนลงนามข้อความรอบสุดท้ายและ CFO เฉพาะอนุมัติจริง, ลบผู้บริหารตามสายเดิมจาก Excel รวมการแก้แยกผู้อนุมัติ Budget ชื่อซ้ำ
- ตรวจ GitHub จริงก่อนส่ง: PR #4 merge แล้ว main เป็น b6307ee และเนื้อหาเหมือนฐาน local a57b050 จึง fast-forward ฐาน process-flow ไปที่ merge commit ก่อนส่งงานใหม่ ไม่ได้ merge/deploy งานรอบนี้
- ผลตรวจล่าสุด 358 tests ผ่านใน PostgreSQL ฐานทดสอบแยก, Chromium ปฏิทิน/ลงนาม/Web Health ผ่าน, ตรวจ model ไม่มี migration เพิ่ม, diff ไม่มี whitespace error ไม่รวม .env/ข้อมูลผู้ใช้/ไฟล์แนบ/ไฟล์ export/ภาพตัวอย่างใน commit
- ส่งผ่าน process-flow → PR ใหม่เข้า main เพื่อให้เจ้าของตรวจตามข้อตกลง ไม่เปลี่ยน Webhook ไม่ส่งข้อความ Telegram ไม่แก้ฐานข้อมูลจริง และไม่ deploy VPS

## 12 พฤศจิกายน 2026 — ล็อกเดือนค่าใช้จ่ายหลังสิ้นเดือน + 5 วัน (local ยังไม่ push)

- ตรวจเตรียมส่งล่าสุด: แก้ key ช่องลงนามผู้อนุมัติ Budget ให้แยกตาม actor_id แทนชื่อ ป้องกันชื่อซ้ำแล้วรวมช่อง ปรับ security test เดิมให้ตรวจว่าหน้าบิลไม่มีรูปแล้ว แต่หน้าโปรไฟล์ยังใช้ URL รูปลายเซ็นที่คุมสิทธิ์ตามเดิม
- ตรวจรวมรอบสุดท้ายหลังแก้ทั้งหมด 358 tests ผ่าน 96.234 วินาที (ฐานทดสอบแยก), makemigrations --check --dry-run ไม่มีการเปลี่ยน model, Chromium ปฏิทิน/ลงนาม/Web Health ผ่านซ้ำ local login HTTP200 ยังไม่ commit/push/deploy และไม่ได้ตรวจ VPS โดยตรง

- รายงาน Excel: ลบคอลัมน์ “ผู้บริหารตามสาย (เดิม)” จากชีตสรุปคำขอทั้งหัวตาราง ข้อมูล และความกว้าง เหลือถึง CFO คอลัมน์ U ตัวกรอง/หัวข้อรวมปรับตามจำนวนคอลัมน์อัตโนมัติ ไม่ลบข้อมูลผู้บริหารเก่าในฐานข้อมูล

- ข้อ 2 ปรับล่าสุดตามผู้ใช้ (แทนตารางประวัติด้านล่าง): หัวข้อ “ลงนาม” ช่องแนวนอนคล้ายเดิม ไม่มีรูป แสดงผู้ขอเบิก/ผู้อนุมัติ Budget ที่เกี่ยวข้อง/ผู้ตรวจสอบหรือผู้บริหาร/ผู้อนุมัติบัญชี/ผู้จ่ายเงิน/ผู้รับเงิน ใช้ชื่อและวันเวลาสุดท้ายของแต่ละบทบาท CFO แสดงเฉพาะมี APPROVED จริง ไม่แสดงจากการรับทราบอย่างเดียว รวมส่วนต่างเข้าบทบาทเดียวใช้ครั้งสุดท้าย ตัดรายการลงยอดใช้จริงและปิดรายการออก เก็บ audit log เดิมครบ
- ตรวจหลังปรับล่าสุด 15 tests ผ่าน (final signoffs+supplemental receipt) Chromium กับ HTML บิลจริง 6 ช่องไม่มีรูป คอม/มือถือไม่ล้น ตรวจภาพแล้วและสร้าง PDF ตัวอย่าง output/petty-ui-check/print-final-signoffs-20261112.png ยังไม่ push/deploy

- ข้อ 2 ผู้ใช้ยืนยันหน้าบิลเปลี่ยนส่วนลายเซ็นเป็น “ประวัติดำเนินการ” ทุกขั้นตอนเฉพาะรอบสุดท้าย: ตารางขั้นตอน/ผู้ดำเนินการ/วันที่เวลา ไม่มีรูปหรือช่องลายเซ็น ใช้ event จริง ไม่เติมชื่อผู้อนุมัติที่ยังไม่ได้กด รองรับ Budget/หัวหน้า/ผู้บริหาร/ผจก.บัญชี/CFO อนุมัติหรือรับทราบ/จ่ายเงิน/รับเงิน/ลงยอดจริง/ส่วนต่าง/ปิดรายการ และระบบรับเงินอัตโนมัติ
- ตัดรอบก่อนส่งกลับแก้ไขตาม SUBMITTED จาก DRAFT/RETURNED เก็บการอนุมัติล่าสุดของแต่ละขั้นตอน หากแก้ยอดก่อนจ่ายให้ทิ้งอนุมัติบัญชี/CFO เดิมที่ถูกแทนที่ เก็บอนุมัติหัวหน้าที่ยังใช้ได้ ส่วนต่างเก็บรอบอนุมัติล่าสุดและแยกจ่าย/รับเงินต้นกับส่วนต่าง ไม่แก้ audit log จริง
- ตรวจ 50 tests ผ่าน (ใหม่ 4 tests รวม workflow และ supplemental receipt) Chromium กับ HTML บิลจริงจาก read-only DB มี 6 แถว/CFO/ไม่มีรูป/คอมมือถือไม่ล้น พร้อมสร้าง PDF ทดสอบและดูภาพแล้ว: output/petty-ui-check/print-history-20261112.png ยังไม่ push/deploy

- ผู้ใช้ยืนยันเปลี่ยนจากย้อนหลัง 5 วันตามวันที่เกิดรายการ เป็นตรวจช่องค่าใช้จ่ายของเดือน: เดือนปัจจุบันเลือกได้ตลอด เดือนก่อนหน้าได้ถึงวันที่ 5 ของเดือนถัดไป วันที่ 6 ปิด และเลือกล่วงหน้าได้ ยกเลิกข้อจำกัดย้อนหลัง 5 วันของวันที่เกิดรายการ
- ตรวจทั้ง ModelForm และตอนส่งอนุมัติ ป้องกันแบบร่างที่เก็บไว้จนเดือนหมดอายุ เดือนที่พ้นกำหนดในปฏิทินแสดงจางและขีดทับ เมื่อกดขึ้นคำเตือนภาษาไทย รวมถึงตรวจค่าที่เลือกไว้แล้วทันทีเมื่อเปิดหน้า กฎนี้ใช้กับการส่งแบบร่าง/ส่งใหม่หลังตีกลับด้วย
- ทดสอบส่วนที่เกี่ยวข้อง 34 tests ผ่าน ครอบคลุมวันที่ 5/6 เดือนปัจจุบัน วันสิ้นเดือน ข้ามปี กุมภาพันธ์ปีอธิกสุรทิน และแบบร่างหมดอายุตอนส่ง Chromium ตรวจคำเตือนและล้างคำเตือนเมื่อเลือกเดือนที่ใช้ได้ผ่าน ไม่มี migration/แก้ข้อมูลเก่า/ส่ง Telegram/สลับ Webhook ยังไม่ push/deploy
- ทดสอบรวมหลังแก้ 352 tests ผ่าน (96.758 วินาที)
- ผู้ใช้พบปฏิทินยังเลือกตุลาคมได้: ThaiMonthWidget.render ไม่รวม self.attrs ทำให้ data-min-month หาย แก้ใช้ build_attrs เพิ่ม assertion HTML จริงวันที่ 5/6 ชุดเฉพาะ 34 tests ผ่านซ้ำ และ Chromium กับ HTML จาก ClaimRequestForm จริงยืนยันตุลาคมกดแล้วเตือน/ค่าไม่เปลี่ยน พฤศจิกายนเลือกได้ โหลด web local ใหม่แล้ว

> ใช้ภาษาไทยในการบันทึกต่อจากนี้ คงชื่อไฟล์ คำสั่ง รหัสสถานะ และชื่อทางเทคนิคตามจริง อ่านบันทึกวันที่ล่าสุดก่อน เพราะข้อกำหนดเก่าอาจถูกปรับแล้ว

## 11 พฤศจิกายน 2026 — Web Health ค้างกำลังวัดเมื่อเปิดครั้งแรก (local)

- ก่อนแก้ ตรวจเดโม่ local ชุดเต็ม345tests/21GET/รายงานและไฟล์ผ่าน บริการครบ/ไม่มีerrorล่าสุด Webhook ผู้ใช้สลับเองแล้วชี้ tsc17api.waapps.net และมี callback ยืนยันสำเร็จ10:09:59น. Botไม่มีpending/error6ชั่วโมง Tunnellogin200 ADยังพัก PR#4ยังopen VPSยังrelease92577f5 ไม่ใช่งานnavigation/gzipใหม่
- ผู้ใช้พบ CPU แสดงกำลังวัดครั้งแรกและต้องreload: เดิมใช้ counter ในglobalของworkerและไม่มีfetchค่าที่สอง เพิ่ม endpoint GETสำหรับadmin /settings/overview/health/ แบบno-store อ่านCPU/memory/DBโดยไม่โหลดรายงานทั้งหน้า เพิ่มrawcgroup counter+monotonic clockให้browserคำนวณข้ามworkerได้ ไม่เพิ่มsleepหรือblockการrender
- การ์ดเดิมโหลดค่าอัตโนมัติทันที เก็บตัวอย่างถัดไปหลัง500msเมื่อCPUยังรอ จากนั้นอัปเดตทุก5วินาที ใช้web-health.js?v=20261111-01 หยุดpoll/abortเมื่อออกจากหน้า พักเมื่อซ่อนtab กรณีไม่มีcounterหรือเครือข่ายผิดพลาดขึ้นตรวจสอบไม่ได้ ไม่มีการเติมCPU0แทนค่าที่ยังไม่รู้ หน้าตา/flow/ข้อมูลคำขอไม่เปลี่ยน
- ตรวจเฉพาะส่วนเกี่ยวข้อง9testsผ่าน (ใหม่6รวมของเดิม3) ครอบคลุมcold sample/no sleep/counter reset/unsupported/adminGET/no-store; ChromiumจริงกับtemplateDjangoในread-only DB ผ่านคอม/มือถือ/มืด จำลองทุกresponseมาจากcoldworkerแล้วยังขึ้นตัวเลขโดยไม่reload, memory/DBupdate, ออกจากหน้าหยุดpoll, unsupported/networkfailureผ่าน หลักฐาน output/petty-ui-check/*web-health*20261111* ยังไม่รันชุดเต็มหลังเพิ่ม6tests ไม่ได้ส่งข้อความหรือเปลี่ยนWebhookในรอบแก้ งานใหม่นี้ยังไม่commit/push/deploy

## ปิดงาน 10 พฤศจิกายน 2026 — อนุมัติส่ง Git

- ผู้ใช้สั่ง push พร้อมสรุปงานวันนี้แล้ว ยกเลิกข้อพัก push ของงานวันที่ 10 ด้านล่าง ส่งผ่าน process-flow → PR ใหม่ให้เจ้าของตรวจ ไม่รวม merge/deploy หรือเปลี่ยนค่า VPS
- ตรวจ GitHub จริง: PR #3 ถูกเจ้าของ merge เมื่อ 7 พ.ย. ฐาน main ปัจจุบัน 92577f5 ตรง release ที่วัดจาก VPS local เดิม fetch เฉพาะ process-flow จึงดึง ref main เพิ่ม และ fast-forward ฐาน local โดย source เดิมไม่ต่างกัน ไม่ได้ merge PR ใหม่หรือ deploy
- งานส่งรอบนี้: navigation มี progress/status รับคลิกล่าสุด ย้อนกลับลื่น และเอากรอบคลิกออกแล้ว; dashboard tracker หยุด timer/listener เมื่อออกจากหน้า; nginx gzip/static cache ลด CSS ~80% ไม่เปลี่ยนหน้าตา/flow/DB ไม่มี migration เพิ่ม ไม่ cache หน้าข้อมูลการเงิน
- ผลตรวจส่งงาน: PostgreSQL 345 tests ผ่าน, GET 21 จุด/รายงาน/ไฟล์อ้างอิงผ่าน, Chromium จำลองเน็ตช้า/กดซ้ำ/Back/download/POST และหน้าจอจริงคอม/มือถือ/มืดผ่าน, nginx1.28 syntax/compression/cache/304/private/mediaผ่าน รายละเอียดและหลักฐานอยู่หัวข้อด้านล่าง
- รอบหน้าหลังหัวหน้าอนุมัติ merge/deploy: ตรวจ gzip/Cache-Control บนโดเมนจริงและวัดความเร็วซ้ำ ลอง navigation/Back ด้วยแต่ละบทบาท AD ยังพักรอผู้ใช้พร้อม ไม่ถือว่าการวัด anonymous เป็นการผ่าน UAT หลังล็อกอิน และไม่ต้องทดสอบ 11 ข้อใหม่ทั้งหมดหากไม่มี flow เปลี่ยน

## 10 พฤศจิกายน 2026 — ปรับจังหวะเปลี่ยนหน้าใน local

- ผู้ใช้อนุมัติเตรียมปรับ static delivery ต่อจากผลวัด VPS โดยไม่เปลี่ยน flow/หน้าตา และยังไม่ push: deploy/nginx.conf เปิด gzip เฉพาะ /static/ ระดับ5 ขั้นต่ำ1KB กำหนด Vary Accept-Encoding รองรับหลัง proxy; staticมี ?v= cache24ชม./ต้องเปลี่ยนversionเมื่อแก้ ส่วนไม่ใส่version revalidateทุกครั้ง 304 คง release headerที่locationให้ถูกnginx1.28 ไม่ cache404 ไม่เปิดcache/gzipเพิ่มที่หน้าการเงินหรือ private media
- ทดสอบ nginx:1.28-alpine จริงใน projectจำลอง pettycash-static-check-20261110 พร้อม mock upstream ไม่มีenv/DBจริงและลบcontainer/networkทดสอบแล้ว: nginx -t ผ่าน gzip CSS116134→23412 bytes (-79.8%), navigationJS5885→2133 (-63.8%), searchableJS6072→1833 (-69.8%); แตกgzipเทียบbyteเดิมตรงทุกไฟล์, identity fallback, proxy/Vary, versioned/unversionedCache-Control, 304, static404ไม่cache, media404, releaseheader, upstreamprivate no-storeสดทุกrequestผ่าน หลักฐาน output/petty-ui-check/static-delivery-results-20261110.json ยังไม่แก้ VPS หรือสรุป latencyใหม่ ไม่มีmigration/DB/flowเปลี่ยน

- วัด VPS ตามคำขอล่าสุดแบบ anonymous GET ไม่มี cookie/login/ข้อมูลเปลี่ยนและยังไม่ push: 19 GET VPS + 6 local + 13 VPS ใช้ connection เดิม ผลใหม่ทุก connection login median TTFB/total 1.045s (6 รอบ), CSS 1.462s (6 รอบ), JS .712s (4 รอบ); DNS median ~10ms, TCP connect cumulative ~230ms, TLS cumulative ~492ms เมื่อใช้ connection ซ้ำ login median .303s (4 reused), JS .226s (5 reused), CSS .450s (3 reused) ทุก request สำเร็จ 200 ยกเว้น root anonymous 302 ไป login ตามปกติ ไม่มี timeout; local login median .063s
- เฉพาะไฟล์ที่วัด ไม่มี Content-Encoding แม้ client ส่ง Accept-Encoding ผ่าน --compressed และ CSS ~114,607 bytes ไม่มี Cache-Control header พบ release 92577f5e606469a35a3cd383ccab9487a8188815 บน response; ยังไม่ได้ fetch remote Git หรือแก้ production ไม่มีสิทธิ์สรุปว่าตรงกับ local HEAD
- ข้อสรุปการวัด: connection/network มีส่วนชัดเจน; login reused ช้ากว่า static JS ประมาณ .077s แต่ส่วนต่างไม่ใช่ pure Django/DB time แยก CPU/DB/proxy ภายในไม่ได้ และ curl ใช้ HTTP/1.1 จึงไม่แทน Chrome HTTP/2 หรือหน้า authenticated แนะนำพิจารณาบีบอัด text assets/ตั้ง cache เฉพาะ static + งาน navigation local ที่เตรียมไว้ ไม่ cache หน้าการเงิน ยังไม่ได้แก้ nginx/แอปเพิ่มจากการวัดหรือปรับสเปก VPS หลักฐาน D:\Python\output\petty-ui-check\vps-timing-20261110.json และ vps-reused-timing-20261110.json

- ตรวจระบบรอบล่าสุดตามคำขอผู้ใช้: PostgreSQL ชุดเต็ม 345 tests ผ่าน (99 วินาที) ไม่มี migration/model ค้าง ตรวจ view GET 21 จุดรวมหน้าแรก/รายการ/สร้าง/คิว/ตั้งค่า/BU-Budget/รายละเอียดทั้ง 4 ใบ/Export ได้ 200 ใช้ transaction READ ONLY ปิด outgoing HTTP และ mock เฉพาะการเขียน audit ของ export ในสคริปต์ตรวจ ZIP/XML รายงาน Excel อ่านผ่าน ไม่พบไฟล์ลายเซ็น/แนบ/สลิปที่อ้างใน DB แต่หาย และ static finder พบทรัพยากรหลักครบ (รูปแบรนด์อยู่ img/ ที่ mapping ไป static/img ไม่ใช่ไฟล์หาย) บริการ local ครบ 5 ตัว DB healthy; log 30 นาทีล่าสุดไม่พบ traceback/HTTP500/DB error ไม่ได้ทดสอบ AD หรือส่ง Telegram จริง ยังไม่พบข้อแก้เพิ่มจากรอบตรวจนี้
- ผู้ใช้ขอเอากรอบลิงก์ตอนคลิกออก ลบ style .is-navigation-target แล้ว คง progress และจังหวะเปลี่ยนหน้าเดิม CSS version 20261110-02; งานวันที่ 10 นี้ยังไม่ commit/push/VPS

- ผู้ใช้แจ้งชุดที่อัปขึ้นจริงใช้งานได้แล้ว ยกเว้น AD ที่พักตรวจฝั่ง server ตามคำขอ ไม่สรุปว่าเป็นความผิดฝั่ง AD แน่นอน ตรวจ local เทียบ 7 ข้อด้วย 67 tests ผ่าน ไม่มี migration ค้าง หน้า login 200 ค่า local ออกก่อน 3 วัน/ยืม 1 วัน
- ปรับตามอาการกดลิงก์แล้วนิ่ง: แยก navigation ออกจาก base เป็น static/js/page-navigation.js แสดงแถบตอบรับทันทีและข้อความเมื่อรอนานกว่า 350ms คงหน้าเดิมระหว่างรอ สลับเนื้อหาแบบเคลื่อนไหวเบา 140ms รองรับ reduced motion; ยกเลิกคำขอเดิมและป้องกันผลเก่าทับคลิกล่าสุด รองรับปุ่มย้อนกลับ/Back และ full navigation เมื่อ session เปลี่ยน ไม่ prefetch หรือ cache หน้าการเงิน ไม่เปลี่ยน POST และให้ export/download/preview/print ใช้ทางเดิม
- หยุด interval และ visibility listener ของ dashboard tracker เมื่อออกจากหน้า ลดคำขอพื้นหลังที่สะสมเมื่อกลับหน้าหลักหลายรอบ CSS/JS version 20261110-01
- ตรวจ: Chromium จำลองเครือข่ายช้า/กดซ้ำ/Back/anchor/download/POST/cache no-store/mobile/reduced-motion ผ่าน รวมตรวจ tracker ไม่เหลือ interval หลังออก; หน้าจอจริง Django home/Budget คอม/มือถือ/มืด ภาษาไทย ไม่มี overflow/JS error ผ่าน; Django tracker/settings 16 tests ผ่าน; diff check ผ่าน อ่านข้อมูล local เพื่อ render ด้วย PostgreSQL read-only transaction เท่านั้น ไม่เปลี่ยนข้อมูลจริงหรือส่ง Telegram
- หลักฐาน UI/สคริปต์อยู่ D:\Python\output\petty-ui-check\*navigation*20261110* และ real-navigation-*.png การวัด render ใน container ชั่วคราวเป็น local/cold start ไม่ใช่ latency ของ VPS ยังไม่ได้ตรวจเครือข่าย/เวลาตอบกลับ VPS โดยตรง งานปรับหน้าใหม่นี้ยังไม่ commit/push/deploy

## 7 พฤศจิกายน 2026 — Import Excel และตั้งค่าผ่านเว็บ (งานในเครื่อง ยังไม่ commit/push)

- อนุมัติล่าสุดหลังตรวจความพร้อม: ผู้ใช้สั่งให้ commit/push ชุดงานนี้ขึ้น ITWA-PCL/pettycash branch process-flow แล้ว ส่งตรวจเข้า main ตามข้อตกลงเดิม ไม่รวมการ merge/deploy หรือเปิด scheduler บน VPS ข้อความ “ยังไม่ push” ด้านล่างเป็นสถานะก่อนคำอนุมัติครั้งนี้

- ตรวจความพร้อมก่อน push รอบล่าสุด: แก้รูปเซ็นโปรไฟล์/หน้าพิมพ์ให้ผ่าน Django ตรวจ login และสิทธิ์ แทน raw /media/ ที่ nginx VPS ปิดอยู่ ลายเซ็นในใบพิมพ์จำกัดเฉพาะผู้ลงนามในใบเสร็จสิ้นที่เปิดฟังก์ชันพิมพ์ แก้หน้าพิมพ์เมื่อผู้ลงนามบางช่องว่าง เพิ่มทดสอบสิทธิ์/ไฟล์หาย/ปิดพิมพ์/ใบยังไม่จบ 7 กรณี
- Excel เปลี่ยนเป็น bulk create/update ครั้งละ 500 ลด query ต่อแถว ทดสอบ 1,000 Budget ทั้งเพิ่ม/แก้ไม่เกิน 35 queries ต่อครั้ง เว็บเพิ่ม/แก้/ลบ master และ CLI ใช้ lock เดียวกับ import เพื่อไม่ชนระหว่าง preview/confirm เก็บ owner เดิมเมื่อ merge
- เตรียมตัวรันงานเวลาใน deploy/compose.yml เป็น profile schedulers ปิดค่าเริ่มต้น เปิดด้วย PC_SCHEDULERS_ENABLED=true โดยผู้ดูแล VPS มีตัวเลือกใน server profile ขั้นสูง ต้องติดตั้ง trusted deploy.sh รุ่นใหม่นี้ก่อนใช้: หยุดงานก่อน backup/migrate เริ่มหลัง public readiness ผ่าน daily-reminders ตรวจรับเงิน/แจ้งเตือนทุก 5 นาที log-cleanup ทุก 24 ชม. ไม่ได้เปิดหรือแก้ VPS จริง
- ข้อความ AD secret mismatch ให้ไปแก้หน้าตั้งค่าระบบแทน .env/restart และ export รักษา AD_ORIGIN_IP เดิม เพิ่ม .gitattributes กำหนด .sh เป็น LF ตอนเข้า Git
- ผลตรวจ: PostgreSQL ชุดเต็ม 344 tests ผ่าน หลังเก็บ AD/export เพิ่มตรวจเฉพาะ 32 tests ผ่าน รวมกรณีใหม่ Origin IP/scheduler opt-in (ไฟล์ทดสอบปัจจุบันรวม 345 กรณี); makemigrations --check ไม่มีค้าง; build deploy/Dockerfile ผ่าน; Compose schema ผ่าน default 4 บริการ/เปิด profile 6 บริการ; Bash syntax launcher ผ่าน ไม่มี start/deploy จริง
- ตอนขึ้น VPS: หัวหน้ารัน deploy ใหม่/core0026/0027 พร้อม backup และเก็บ Django Secret Key เดิม จากนั้นใส่ URL/AD/Telegram ในเว็บและกดเชื่อม Webhook แยก ค่าการเชื่อมต่อมีผลทันที แต่ server profile รอผู้ดูแลนำไปติดตั้ง ไม่เปลี่ยนรหัสผ่าน PostgreSQL จริงให้เอง scheduler ต้องอนุมัติเปิดต่างหาก ยังต้องลอง AD/Telegram จริงหลัง deploy; รอบนี้ไม่ส่งข้อความจริง ยังไม่ commit/push/merge/deploy ตามคำสั่งผู้ใช้

- รีวิวหน้าตั้งค่าล่าสุด: ผู้ใช้ขอให้เหลือค่าที่ต้องใช้จริง จัดส่วนเชื่อมต่อเป็น URL เว็บ / AD 3 ค่า / Telegram 2 ค่า ย้ายสวิตช์ AD/TG ไปอยู่กับส่วนตน พับ AD Origin IP และ Group Chat ID เป็นตัวเลือกเพิ่ม แสดงสถานะค่าครบโดยอ่านจาก DB/environment ไม่ยิงเครือข่าย และ prefill AD URL/App ID จากค่าเซิร์ฟเวอร์เดิมเมื่อ DB ว่าง
- ค่า bootstrap ยังเก็บไว้ตามคำขอเดิม แต่พับใน “ตั้งค่าขั้นสูงสำหรับผู้ดูแล VPS” ทั้งหน้าหลักและหน้า server profile เปิดอัตโนมัติเมื่อมีข้อผิดพลาดการกรอก แบ่งกลุ่ม DB/ความปลอดภัย/เครือข่าย ไม่ลบหรือเปลี่ยนค่าเดิม ใส่คำอธิบายว่าใช้ทั่วไปไม่ต้องกรอกซ้ำ มีลิงก์กลับการตั้งค่าที่ใช้ประจำ ตรวจเฉพาะส่วนที่ปรับ 20 tests ผ่านพร้อม Chromium คอม/มือถือ/light/dark ปุ่ม Webhook ที่อยู่นอก main form ยังทำงาน ไม่มี JS error หรือ overflow ชุดเต็มก่อนเปลี่ยน UI นี้ 334 tests ผ่าน ยังไม่ commit/push/VPS
- ปรับตามรีวิวหน้าจอล่าสุด: แยกนำเข้า BU และ Budget เป็นสองแท็บ/สองปุ่ม มีแม่แบบชีตเดียวแยกกัน ใช้ไฟล์เก่าสองชีตได้โดยอ่านเฉพาะชีตที่เลือก อัปโหลดลากวาง เลือกโหมดเป็นการ์ด สรุปผล ตรวจตารางพร้อมค้นหา/แบ่งหน้า ไม่มี native Choose File โหมด replace ลบ/แทนที่เฉพาะตารางที่เลือก ไม่แตะอีกส่วน แยก session/token/state ระหว่างสองชนิดแล้ว
- ผลหลังแยกส่วน: ชุดเต็ม 334 tests ผ่าน ตรวจ Chromium BU/Budget ทั้งหน้าเลือกและ preview ไฟล์เดิม 78/264 รวมค้นหา แบ่งหน้า เปลี่ยนไฟล์/โหมดแล้วซ่อน preview เก่า ยืนยันและคอม/มือถือ light/dark ผ่าน ไม่มี overflow/JS error เมนูพร้อมดูในตัวรัน localhost:8000 แล้ว CSS version 20261107-03 ยังไม่ commit/push/VPS
- อัปเดตการเปิดดูในเครื่อง: ผู้ใช้แจ้งไม่เห็นเมนูใหม่เพราะ localhost:8000/tsc17api ยัง bind D:\petty-cash เดิม จึง build image pettycash-local-review:20261107 สำรอง DB ก่อน migration แล้วสลับ web/daily-reminders/log-cleanup ให้ bind D:\Python\pettycash-process-flow และ mount media เดิมแยก ใช้ฐาน PostgreSQL เดิมเฉพาะในเครื่องพร้อม core 0026/0027 แล้ว ไม่ได้เปลี่ยน VPS
- ไฟล์สำรอง: D:\Python\output\pettycash-local-backups\before-web-settings-20261107-084736.dump ตรวจ archive และเทียบก่อน/หลังครบ: ผู้ใช้ 12, คำขอ 4, การจ่าย 5, ประวัติ flow 37, BU 78, Budget 264 ตรวจ localhost/tsc17api login 200 และหน้าใหม่ 4 หน้าได้ 200/พบเมนูจริงสำหรับ Admin
- คำสั่งตัวรัน local ปัจจุบัน: docker compose -p petty-cash -f D:\petty-cash\docker-compose.yml -f D:\Python\output\pettycash-local-review-20261107.yml up -d --no-deps --no-build web daily-reminders log-cleanup ห้ามใช้ compose เดิมล้วนเพื่อสลับกลับโค้ดเก่าที่อ่าน field เข้ารหัสไม่ได้โดยไม่ตรวจขั้นตอน rollback ก่อน ไฟล์ override/backup อยู่นอก Git ยังไม่ commit/push ตามเดิม
- ผู้ใช้สั่งทำข้อ 2 นำเข้า BU/Budget ตาม Excel เดิมแล้ว และขอค่าการเชื่อมต่อบนหน้าเว็บ รวมถึงค่าตั้งต้นเซิร์ฟเวอร์ด้วย คำสั่งสำคัญ: ยังไม่ขึ้น Git รอทำเสร็จค่อยส่งพร้อมกัน ห้าม commit/push/merge/deploy ในรอบนี้
- อัปเดตฐาน process-flow เฉพาะในเครื่องแบบ fast-forward ถึง origin/main d311364 ซึ่งเป็นโค้ดที่เคยตรวจพบขึ้น VPS แล้ว (PR #1/#2 ถูกเจ้าของ merge) ไม่ได้ push branch ที่ขยับหรือเรียก workflow
- ทำหน้า Budget/BU → Import Excel มีแม่แบบเดิม 2 ชีต ตรวจตัวอย่างก่อนยืนยัน เลือก merge เพิ่ม/อัปเดตหรือ replace master ตามไฟล์ จำกัด .xlsx 5 MB/10,000 แถวต่อชีต ตรวจสิทธิ์แบบ master เดิม มี audit และ transaction ตรวจ session/token/อายุ/ข้อมูลเปลี่ยนหลัง preview รวมถึงกันยืนยันซ้ำ ไม่แก้ snapshot คำขอเก่า
- ตั้งค่าเว็บเพิ่ม URL หลัก, Bot Token, Group ID, Webhook Secret ใช้ฐานข้อมูลก่อน environment; AD ตั้งผ่านเว็บเหมือนเดิม ค่าลับเข้ารหัสและไม่แสดงกลับ ไม่ลง log เป็น URL ที่มี token ช่องว่างเก็บค่าเดิม มีปุ่ม POST/CSRF ลงทะเบียน webhook แยก ไม่ยิง Telegram จากการบันทึกค่าปกติ ลิงก์ข้อความใหม่/ปุ่มเปิดเว็บอ่าน URL ปัจจุบัน ข้อความเก่าไม่แก้ย้อนหลัง
- ผู้ใช้ตอบว่าต้องการแก้ bootstrap ผ่านเว็บด้วย จึงเพิ่มหน้า “ค่าตั้งต้นเซิร์ฟเวอร์” เก็บชุดค่ารอใช้งานแบบเข้ารหัสและดาวน์โหลด production.env ได้ มี PostgreSQL/Redis/Secret Key/Allowed Hosts/CSRF/Traefik ต้องให้ผู้ดูแล VPS นำไฟล์ไปใช้และ recreate container ตามกระบวนการเดิม ไม่แก้ live process, Docker หรือฐานข้อมูลให้เอง ไม่เปิด Debug บน production
- เพิ่ม cryptography และ SecretTextField ผูกกับ DJANGO_SECRET_KEY มี SECRET_KEY_FALLBACKS สำหรับหมุนคีย์ migration core 0026 เข้ารหัส AD เดิมและเพิ่ม Telegram secrets; core 0027 เก็บ server profile ทดสอบกับ PostgreSQL test DB/SQLite ก่อน และใช้กับฐานในเครื่องหลังสำรองเพื่อเปิดให้ผู้ใช้ดูแล้วตามบันทึกด้านบน ยังไม่ได้ migrate VPS
- ข้อมูลที่ส่งออกก่อนหน้าอยู่นอก repo: Admin export 5 พ.ย. และ BU 78/Budget 264 export 6 พ.ย. ไม่มี secret จริงหรือไฟล์ export ดังกล่าวเข้า source งาน 4 พ.ย. พบ VPS มีเฉพาะบัญชีหัวหน้าและไม่มี Thanaphat.C ผู้ใช้แจ้งภายหลังว่าเข้าได้แล้ว ไม่ต้องสร้างบัญชีซ้ำ
- ตรวจ Chromium 4 หน้าจาก template จริง: ตั้งค่า, server profile, import และ preview ไฟล์เดิม 78/264 ผ่าน คอม/มือถือ light/dark ไม่มี overflow/JS error ช่องค่าลับว่าง มี dialog ยืนยัน ทดสอบ production settings และ migration เข้ารหัส AD ไป/กลับบน SQLite แยกผ่าน ตรวจไฟล์ environment ใน container จำลองอ่านอักขระพิเศษและ fallback JSON ถูกต้อง ไม่มี live DB/network action
- ผลชุดเต็มล่าสุด 327 tests ผ่านทั้งหมดบน PostgreSQL test DB แยก check/makemigrations ผ่าน ตรวจ migration AD ย้อนกลับ/ไปข้างหน้าและ production profile ด้วย SQLite แยกผ่าน ตรวจไฟล์ environment ใน container จำลองผ่านจริง (ผล config แบบ normalized อาจ escape $ จึงตรวจถึงค่า runtime ด้วย) งาน source ยังไม่ได้ commit หรือ push

## ปิดงาน 2 พฤศจิกายน 2026 — ย้าย repo แล้ว รอตรวจ PR และ UAT

- ผู้ใช้ยืนยันให้อัปเดตงานต่อจากนี้ที่ ITWA-PCL/pettycash บน process-flow เท่านั้น ส่งผ่าน PR เข้า main ให้เจ้าของโครงการกับโก้ตรวจ การอนุมัติ PR ยังต้องตามด้วยการ merge จึงเข้า main และการ deploy เป็นอีกขั้นที่ต้องอนุมัติ ไม่ใช้วิธี push main ของ repo เดิม
- ฐานโค้ดทั้งหมดขึ้น repo ใหม่แล้ว PR #1 https://github.com/ITWA-PCL/pettycash/pull/1 ตรวจล่าสุดยัง open และ merged=false ไม่มี merge/deploy ในงานวันนี้ งานต่อทำที่ D:\Python\pettycash-process-flow สำเนาเดิม D:\petty-cash อยู่ครบ
- ชุดทดสอบจากโค้ด repo ใหม่ผ่านครบ 306 เคสใน container ชั่วคราวกับ PostgreSQL test DB แยก โปรแกรมและ assets เทียบ Git blob กับ source เดิมตรงทั้งหมด ย้ายเฉพาะไฟล์ commit ไม่รวม .env ฐานข้อมูลหรือไฟล์แนบจริง ไม่ส่ง Telegram ทดลองจริง
- แก้เครื่องหมาย U ของ PETTYCASH-DEV-HANDOFF.md ในสำเนาเก่าตามคำขอโดยเพิ่ม /PETTYCASH-DEV-HANDOFF.md ใน D:\petty-cash\.git\info\exclude เฉพาะเครื่อง ไฟล์ยังอยู่ ส่วน repo ใหม่ track ไฟล์นี้ตามปกติ ไม่ลบไฟล์หรือเปลี่ยน .gitignore กลาง
- วันนี้เป็นงานย้ายฐานโค้ด/ตั้งกระบวนการส่งงาน ไม่มีข้อกำหนด Flow ใหม่เพิ่ม ยังรอผู้ใช้ UAT ข้อ 1 และ 3–7 หลังเดโม่ ข้อ 2 นำเข้า Excel Budget พักรอรูปแบบไฟล์ชัดเจน
- รอบถัดไปตรวจผล review PR #1 และแก้เฉพาะประเด็นที่ได้รับ จากนั้นให้ผู้ใช้เริ่มเทสย้อนหลัง 5/6 วัน ใบตีกลับวันเดิม ค้างข้ามวันเงินต้น/ส่วนต่าง ลำดับ ผจก.บัญชี→CFO เอกสารใบก่อน เลข HO/BR และรับเงิน 3/1 วัน อย่าเริ่ม merge/deploy หรือสร้างข้อมูลทดสอบจริงเอง

## 2 พฤศจิกายน 2026 — ย้ายฐานโค้ดเข้าสู่กระบวนการ PR ของ ITWA-PCL

- ผู้ใช้อนุญาตให้นำโค้ดปัจจุบันทั้งระบบไปตั้งต้นบน process-flow ของ https://github.com/ITWA-PCL/pettycash และเปิด PR เข้า main ให้เจ้าของโครงการกับโก้ตรวจ ยึด PETTYCASH-DEV-HANDOFF.md การ merge/deploy ยังต้องอนุมัติเป็นรายครั้ง ไม่ push ตรงเข้า main ตามกระบวนการเก่า
- โฟลเดอร์พัฒนาของ repo ใหม่คือ D:\Python\pettycash-process-flow, origin เป็น ITWA-PCL/pettycash, branch process-flow สำเนาเดิม D:\petty-cash ยังอยู่ครบและไม่ได้สลับ remote/branch เพื่อไม่กระทบระบบเดิมที่อ้างอิงโฟลเดอร์นั้น
- ตั้งต้นจากไฟล์ที่ commit bc290bb ของ repo เดิมบนประวัติ 084fd57 ของ repo ใหม่ ไม่รวมประวัติ Git เดิม .env ฐานข้อมูล ไฟล์แนบ หรือ runtime data เพิ่มเอกสารขอบเขตการทำงานและคำอธิบาย PR ใน README เท่านั้น ไม่แก้ Flow หรือ Security เพิ่มในงานย้ายนี้
- ทดสอบโค้ดจากโฟลเดอร์ repo ใหม่ผ่าน container ชั่วคราว 306 เคสผ่านทั้งหมดบนฐานทดสอบ PostgreSQL แยก ปิด Telegram token/group สำหรับรอบนี้ ไม่เริ่มเว็บใหม่หรือทำ migration กับข้อมูลจริง
- เปิด PR #1 แล้ว: https://github.com/ITWA-PCL/pettycash/pull/1 จาก process-flow → main ฐานโค้ด commit 4e238a7 รอเจ้าของโครงการกับโก้ตรวจ ยังไม่ได้ merge/deploy และ main/security คงอยู่ที่ฐานเดิม
- ตัวเชื่อมต่อ GitHub สร้าง PR ถูก 403 Resource not accessible by integration จึงใช้ Git credential ของเครื่อง (บัญชี Thanaphat14-wa ที่ push branch นี้ได้) เปิด PR ผ่าน API สำเร็จ ไม่แสดงหรือเก็บ token ในไฟล์
- ข้อ 1 และ 3–7 หลังเดโม่อยู่ในฐานโค้ดนี้แล้ว ข้อ 2 นำเข้า Excel Budget ยังพัก ผู้ใช้ยังไม่ได้ทำ UAT ชุดใหม่ ไม่ถือว่าการย้าย repo หรือผล automated tests เป็นการผ่าน UAT

## ปิดงาน 30 ตุลาคม 2026 — หยุดวันนี้ รอผู้ใช้เริ่มเทสรอบถัดไป

- ผู้ใช้ขอพอแค่นี้ ยังไม่ได้ไล่ทดสอบจริงหลังแก้ชุดล่าสุด ห้ามสรุปว่า UAT ผ่านแล้ว ไม่เริ่มสร้างคำขอหรือส่ง Telegram ทดลองแทนผู้ใช้เอง
- งานหลังเดโม่ข้อ 1 และ 3–7 ลงระบบแล้ว ข้อ 2 นำเข้า Excel Budget ยังพักรอรูปแบบไฟล์ เลือกเดือนค่าใช้จ่ายล่วงหน้าได้ ใบตีกลับคงวันที่เดิมที่เคยผ่านเกณฑ์ได้
- คงช่องตั้งรหัสเอกสารสองที่ให้แก้ได้: สำนักงานใหญ่ HO / กาญจนบุรี BR และลบย่อหน้าอธิบายรูปแบบเลขใต้หัวข้อกฎการดำเนินงานตามคำขอล่าสุดแล้ว ช่องตั้งค่ายังอยู่ครบ
- โค้ดขึ้น origin/main แล้ว: 0502513 งานข้อ 1/3–7, db7494c ช่องตั้งรหัสสองที่, c9ffb9b ลบข้อความอธิบาย ใช้ migration ครบถึง core 0025 / claims 0028
- หลักฐานการตรวจ: ชุดเต็ม 304 เคสผ่านก่อนเพิ่มช่อง prefix; หลังเพิ่มช่อง prefix ชุดที่เกี่ยวข้อง 23 เคสผ่าน (เพิ่มใหม่ 2 เคส) และตรวจฟอร์มหลังจัดลำดับอีก 4 เคสผ่าน ไม่ได้อ้างว่ารันเต็ม 306 เคสแล้ว Chromium คอม/มือถือ light/dark ผ่านในชุดข้อ 1/3–7 การลบย่อหน้าเป็นการแก้ข้อความอย่างเดียว ตรวจ diff แล้ว
- ข้อมูลเดโม่ตรวจล่าสุดคงเดิม 4 ใบ, การจ่าย 5, ประวัติ flow 35 ไม่เปลี่ยนเลข/ยอด/สถานะย้อนหลัง และไม่ส่ง Telegram ทดลองจริง
- เริ่มรอบหน้าไล่ทีละข้อ: (1) ย้อนหลัง 5 วันได้/6 วันไม่ได้และใบตีกลับวันเดิม; (3–4) ใบก่อนค้างเงินต้น 3,000 + ใบใหม่ 2,500 และค้างส่วนต่าง 1,500 + ใหม่ 3,501 ตรวจ ผจก.บัญชี → CFO → จ่าย พร้อมยอด/ไฟล์ใบก่อนบนเว็บและ Telegram; (5) ใบใหม่ HO/BR และแก้ prefix มีผลเฉพาะเลขใหม่; (6) สถานที่มีสองตัวเลือก; (7) ออกก่อน 3 วัน ยืม/ส่วนต่าง 1 วัน ไม่จำเป็นต้องเริ่ม UAT เดิม 1–11 ซ้ำทั้งหมด

## 30 ตุลาคม 2026 — ตั้งรหัสสำนักงานใหญ่/กาญจนบุรีได้อีกครั้ง

- ผู้ใช้ขอคืนช่องตั้งค่าเผื่อเปลี่ยนภายหลัง เพิ่มคู่ “รหัสเอกสารสำนักงานใหญ่” HO / “รหัสเอกสารกาญจนบุรี” BR ในกฎการดำเนินงาน ตัวออกเลขใช้ค่าที่ตั้ง ไม่แก้เลขเอกสารเก่า รูปแบบรายเดือนและลำดับ 4 หลักคงเดิม
- รับอังกฤษ/ตัวเลขสูงสุด 12 ตัว แปลงตัวใหญ่และห้ามสองที่รหัสซ้ำ เปลี่ยนกลับรหัสเดิมจะนับ counter ต่อ เลขเดิมคงเดิม ใช้ migration core 0025/claims 0028 แล้ว
- ทดสอบที่เกี่ยวข้อง 23 เคสผ่าน ตรวจ migration ไม่มีตกหล่น รอบผู้ใช้เช็กได้ที่ตั้งค่าระบบ ข้อ 2 นำเข้า Excel ยังพักตามเดิม

## 30 ตุลาคม 2026 — ปรับข้อ 1 และ 3–7 เสร็จ รอผู้ใช้ทดสอบจริง

- คำสั่งล่าสุดผู้ใช้ให้เริ่มแก้แล้ว ข้อ 2 นำเข้า Excel Budget ยังพักไว้ตามเดิม หัวข้อด้านล่างที่ระบุว่ายังห้ามแก้เป็นประวัติก่อนอนุญาต
- วันที่เกิดรายการย้อนหลังไม่เกิน 5 วัน รวมวันสุดท้าย ตรวจตอนกรอกและส่งจริง ใบตีกลับหลังเกินกำหนดอนุญาตส่งใหม่เมื่อคงวันที่เดิมที่เคยผ่านเกณฑ์ ตามคำตอบผู้ใช้ ไม่จำกัดเดือนค่าใช้จ่ายล่วงหน้า
- ยอดอนุมัติยังรวมยอดวันเดียวกันตามกฎเดิม เพิ่มเฉพาะค้างจ่ายจริงข้ามวันของคนเดียวกันทั้งเงินต้นและส่วนต่าง หักที่จ่ายแล้ว ไม่รวมเงินต้นซ้ำ ตัวอย่าง 3,000 ค้าง + 2,500 ใหม่ = 5,500 ต้อง ผจก.บัญชี → CFO → บัญชีจ่าย
- บันทึกรายละเอียดที่มาของยอด ณ ยื่นเป็น JSON แยก initial/excess ข้อความ Telegram ใหม่ทั้ง bot/group แสดงใบก่อนตามข้อมูลที่บันทึกไว้ หน้าเว็บมีแผงเทียบใบก่อนพร้อมรายการและพรีวิว/ดาวน์โหลดเอกสารในหน้าเดียว สิทธิ์ไฟล์จำกัดเฉพาะเอกสารที่อ้างอิงของผู้ขอเดียวกันและผู้เกี่ยวข้อง ใบเก่าไม่มีรายละเอียด snapshot ไม่แต่งย้อนหลัง
- เลขใหม่ HO/BR-ปี พ.ศ. 2 หลักเดือน 2 หลักลำดับ 4 หลัก เช่น HO-69110001 แยกสำนักงานใหญ่/สาขาและรีเซ็ตทุกเดือน กันเลขชนด้วย transaction/row lock และคง counter หลังลบ ไม่เปลี่ยนเลขเก่า
- ฟอร์มคำขอไม่มี “อื่นๆ” แล้ว เก็บประวัติเก่าไว้ ตั้งค่าออกก่อนรอรับเงิน 3 วัน (เดิม 7) ยืม/ส่วนต่างคง 1 วัน เปลี่ยนเฉพาะค่าเดิม 7 ไม่ทับค่าที่ตั้งต่างออกไป
- migration claims 0027/core 0024 ใช้กับระบบแล้ว ตรวจข้อมูลเดโม่คงเดิม: BR-69102901 COMPLETED 300/300; 02 COMPLETED 4750/4750; 03 COMPLETED 6000/6500; 04 PAID 500/500; การจ่าย 5 ประวัติ flow 35 ไม่มีเลขเดือนใหม่ถูกจอง ไม่มีการส่ง Telegram ทดสอบจริง
- ผลทดสอบ 304 เคสผ่านบนฐานแยก ตรวจปฏิทิน/หน้าสร้าง/เอกสารใบก่อนจริงด้วย Chromium คอมและมือถือ light/dark ผ่าน ไม่มีหน้าเกินขอบหรือ JS error ตรวจ migration ไม่มีตกหล่น
- ให้ผู้ใช้ทดสอบรอบหน้า: ค้างข้ามวันเงินต้นและส่วนต่าง, กด ผจก.ก่อน CFO, ตรวจข้อความและไฟล์ใบก่อน, ย้อนหลัง 5/6 วันและส่งใบตีกลับวันเดิม, เลข HO/BR ใบใหม่ และรอรับเงินออกก่อน 3 วัน ไม่จำเป็นต้องไล่ UAT เดิม 1–11 ใหม่ทั้งหมด ข้อ 2 รอไฟล์/กติกานำเข้าชัดเจนต่อไป

## 30 ตุลาคม 2026 — เพิ่มรายละเอียดใบก่อนในข้อความ Telegram เท่านั้น

- ผู้ใช้แยกงานนี้ออกจาก7ข้อใหม่ ขอให้ผู้อนุมัติรวมCFOเห็นเลขใบและยอดรอบแรก/ใบก่อนทั้งหมดที่ทำให้ยอดรอบ2/3เกิน5000 จึงเพิ่มในข้อความขั้นอนุมัติทั้งใบและรอจ่ายที่snapshotเกินเกณฑ์ ทั้งbot/group ไม่ต้องย้อนไปหาแต่ละใบ
- แสดงยอดพร้อมฐานที่นับของใบก่อน แยกยอดใบนี้และรวมล่าสุด นับคน/วันที่ขอเดียวกันตามสูตรเดิม ไม่เอาตัวเองซ้ำหรือใบสถานะที่ไม่เข้ากฎ และกันใบที่ยื่นหลังรอบปัจจุบันเมื่อมีประวัติเวลา รอบส่วนต่างใช้ยอดจริงรวม ไม่บวกส่วนต่างซ้ำ
- รายละเอียดเป็นข้อมูลล่าสุด ไม่สร้างsnapshotย้อนหลัง ถ้าใบก่อนเปลี่ยน/ลบแล้วรวมไม่ตรงยอดณอนุมัติ จะแสดงคำเตือนและคงsnapshotเดิม ไม่เดาตัวเลขที่หาย ไม่มีmigrationหรือเปลี่ยนกติกาอนุมัติ
- เจ้าของBudgetคงเห็นเฉพาะยอดตน รับเงิน/ปิดงาน/รับทราบไม่เพิ่มรายละเอียดนี้ ข้อความยาวแบ่งต่อเนื่องไม่ตัดใบ มีปุ่มเฉพาะส่วนท้าย ชุดเฉพาะ35เคสผ่านและตัวอย่างอ่านBR-69102903ได้300+4750+6500=11550 ไม่ส่งจริงหรือเปลี่ยนใบเดโม่
- ผลทดสอบรวม286เคสผ่านทั้งหมดในฐานทดสอบแยก diffผ่าน ไม่มีmigrationหรือการเปลี่ยนข้อกำหนด7ข้อ มีผลกับข้อความใหม่ ไม่ส่งย้อนหลังเอง

## รายการหลังเดโม่ 7 ข้อ — รอยืนยันให้เริ่มปรับพร้อมกัน ห้ามทำปนกับงาน Telegram

1. ย้อนหลังไม่เกิน5วันนับวันที่เกิดรายการ→วันที่ยื่น (วันที่5ยังได้) ไม่ใช่อายุเดือน เลือกเดือนค่าใช้จ่ายล่วงหน้าได้
2. นำเข้าExcelBudgetพักไว้ รอรูปแบบ/กติกาข้อมูลซ้ำชัดเจน
3. CFOเห็นเอกสารใบก่อนที่นำมารวมกับใบใหม่
4. รวมยอดยังไม่จ่ายของคนเดียวกันข้ามวัน ถ้าเกิน5000ต้องผ่านผจก.บัญชี→CFO→บัญชีจ่าย ยังไม่ลงกฎนี้ในงานข้อความ
5. HO/BR-ปีพ.ศ.2หลักเดือน2หลักลำดับ4หลัก เช่นHO-69110001 แยกเลขวิ่งและเริ่ม0001ทุกเดือน ไม่เปลี่ยนเลขใบเก่า
6. เอาอื่นๆออกจากตัวเลือกสถานที่ เก็บข้อมูลเก่า
7. ออกก่อนรอรับเงิน3วันแทน7 ส่วนยืม/ส่วนต่างยัง1วัน

- ผู้ใช้ยังไม่สั่งแก้7ข้อดังกล่าว ปุ่มTelegramไม่มีอายุเป็นจำนวนวัน แต่หมดสิทธิ์ตามคน/ขั้น/รอบ ส่วนรับเงินอัตโนมัติเป็นคนละเงื่อนไข เก็บข้อกำหนดไว้ก่อน ไม่ทำเพิ่มเอง

## 30 ตุลาคม 2026 — แก้ Telegram ใช้ปุ่มเก่าหรือ callback ซ้ำแล้วข้าม CFO

- ผู้ใช้ทักถูก: แม้Logมีชื่อCFOหลังผจก. แต่callbackของผจก.เมื่อส่งซ้ำและหลายบทบาทใช้TelegramIDเดียวกันถูกระบบเดาว่าเป็นCFOได้ จำลองได้ทั้งเงินต้น/ส่วนต่างและแจ้งบัญชีโดยไม่กดปุ่มCFOใหม่ ชุดเดิม62เคสไม่ครอบคลุมIDร่วม จึงห้ามสรุปจากลำดับLogอย่างเดียว
- ปุ่มใหม่pa:<UUID>:<action>มีข้อมูลผูกคำขอ ผู้รับ และรอบ/ขั้นอนุมัติไว้ในTelegramApprovalPrompt ทุกปุ่มอนุมัติ/ปฏิเสธ/ส่งกลับ/ย้อนใช้รหัสเดียวของผู้รับในรอบนั้น ตรวจภายใต้การล็อกคำขอ ไม่เลือกตัวแทนบทบาทจากIDร่วมเอง ปุ่มของผจก.ใช้แทนCFOไม่ได้แม้ส่งมาคนละcallbackID
- TelegramCallbackReceiptกันcallback_idซ้ำแบบถาวรและtransactionเดียวกับการอนุมัติ ล้มเหลวแล้วrollbackจึงretryได้ การส่งซ้ำพร้อมกันมีผลครั้งเดียว ส่วน Budget หลายคนยังอนุมัติคนละpromptได้ครบก่อนหัวหน้า
- ปุ่มpcอนุมัติรุ่นเก่าปฏิเสธเพื่อความปลอดภัย ต้องใช้ข้อความใหม่หรือเปิดเว็บ ไม่ส่งย้อนหลังเอง การรับเงิน/รับทราบ/ลิงก์จ่ายเดิมยังใช้ได้ ไม่แก้ยอดหรือประวัติคำขอเดโม่ ไม่เปลี่ยนTelegramIDของผู้ใช้
- ลงmigration0026เพิ่ม2ตารางแล้ว model/migration/systemcheckผ่าน เว็บlogin200 ฐานจริงยัง4คำขอ(3เสร็จ1รอรับเงิน) การจ่าย5 ประวัติ35 ระหว่างพัฒนาไม่ส่งTelegramจริง
- เพิ่ม13regressionsรวมส่งพร้อมกันจริง2เคส ปรับtestเดิมใช้ปุ่มระบุรอบและIDคนละการกด และคืนกลุ่มสิทธิ์หลังTransactionTestCaseเพื่อไม่ให้ฐานทดสอบที่เก็บไว้ขาดdata migration ทดสอบรวมใหม่บนtest_petty_cashสะอาด ไม่ได้ล้างสิทธิ์ผู้ใช้จริง
- ผลสุดท้าย275เคสผ่านทั้งหมดบนฐานทดสอบสะอาด รวมการส่งพร้อมกันทั้งcallbackIDเดิมและคนละIDบนปุ่มผจก.เดิม ไม่มีmigrationตกค้าง/diffผิดปกติ ตัวทดสอบลบเฉพาะฐานทดสอบหลังจบ คงคำขอเดโม่จริงเดิม

## ปิดงาน 29 ตุลาคม 2026 — เดโม่จบแล้ว พักงานแก้ไข

- ผู้ใช้ยืนยันเดโม่จบแล้ว มีจุดปรับไม่มาก แต่ยังไม่ให้แก้วันนี้ รายละเอียดรายการใหม่ยังไม่ได้ส่ง ห้ามเดา/เริ่มแก้หรือถือว่าผู้ใช้รับรองทุกedge caseแล้ว รอบหน้ารอรายการจากผู้ใช้และไล่แก้เป็นข้อ
- วันนี้ตรวจความพร้อมหลังผู้ใช้เปิดDockerเอง: เว็บ/DB/Redis/Tunnel/webhookปกติ Telegrampending0 ไฟล์ครบ งานอัตโนมัติทำงาน ไม่มีmigrationค้าง full262testsผ่าน พร้อมตรวจExcelจริงและChromium ผู้ใช้ยืนยันADloginได้
- ก่อนเดโม่ผู้ใช้สั่งล้างคำขอทดสอบ5ใบและข้อมูลที่เกี่ยวข้องแล้ว คงผู้ใช้/BU/Budget/ตั้งค่า/Auditไว้ครบ นี่เป็นสถานะก่อนเดโม่เท่านั้น ยังไม่ได้อ่านฐานข้อมูลหลังเดโม่ จึงห้ามสรุปว่าตอนนี้ยังเหลือ0ใบหรือจะล้างคำขอใหม่เอง
- ไม่มีโค้ดflowใหม่ในวันนี้ มีเพียงตรวจระบบ/ล้างตามคำสั่ง/บันทึกงาน โค้ดล่าสุด0e65b55และdocsก่อนสรุป47f183aอยู่origin/mainแล้ว รอบปิดงานนี้แก้เฉพาะmemory/handoff ไม่ทดสอบหรือเปลี่ยนข้อมูลเพิ่มตามที่ผู้ใช้ขอพัก
- ผู้ใช้ถามGitHubบัญชีที่ใช้ ตรวจoriginเป็นhttps://github.com/Thanaphat14-wa/petty-cash.git เจ้าของrepoคือThanaphat14-wa แต่เครื่องไม่มีghจึงไม่ยืนยันบัญชีsessionบนbrowser อย่าเก็บหรืออ่านtoken/รหัสผ่าน
- จุดต่อ: รับรายการปรับหลังเดโม่ก่อน แล้วเช็กสถานะข้อมูลปัจจุบันแบบอ่านอย่างเดียวเมื่อจำเป็น รักษาคำขอที่สร้างระหว่างเดโม่ไว้จนกว่าจะได้รับคำสั่ง ไม่ตั้งเตือนหรือเริ่มงานใหม่เอง

## 29 ตุลาคม 2026 — ตรวจพร้อมเดโม่และล้างคำขอทดสอบตามคำสั่ง

- ตอนเริ่มตรวจDocker Engineยังไม่พร้อม เว็บ502 ผู้ใช้เลือกเปิดDockerเอง หลังเปิดครบ5บริการ เว็บ/login200 webhookupdateว่างมีsecret200 Telegrampending0ไม่มีerror CFOตั้งและactive ไม่มีmigrationค้าง RedisPONG ADTCPถึงgateway ผู้ใช้ยืนยันต่อมาว่าADloginได้จริง
- ตรวจไฟล์แนบ/สลิปไม่มีหาย สายอนุมัติผู้ขอครบ งานเตือนมีmarker29ต.ค. ล้างLogทำงานและไม่มีเกินอายุ autoรับเงินdry-run0 เปิดExcelจริง3แผ่นผ่าน subtotal15220ก่อนล้าง ตรวจChromiumการ์ดและพรีวิวผ่าน และfull262testsผ่านในtest DBแยก โค้ด1–11มีการทดสอบครบ แต่ไม่เหมารวมว่าUATทุกedge caseผู้ใช้ยืนยันหมดแล้ว วันที่รายการยังเลือกได้ตามที่ตกลง ไม่ได้ล็อกวันนี้
- ผู้ใช้สั่งลบreqทั้งหมดเพื่อเริ่มเดโม่ใหม่ ตรวจเป้าหมายก่อนลบ: ID36–40 เลขBR-69102201/02 และBR-69102401/02/03 ของThanaphat.C ทั้งหมดCOMPLETED ตรวจ7ไฟล์อยู่ใต้MEDIA_ROOTและโฟลเดอร์ของIDที่เลือกเท่านั้น
- รันclear_test_claimsแบบระบุID/requester/countชัดเจน บันทึกactorAdmin: ลบ5คำขอ ประวัติflow44 การจ่าย6 ไฟล์แนบ5แถว/ไฟล์จริงรวมสลิป7ไฟล์ และแจ้งเตือนเว็บ45รายการแล้ว เหลือclaims/payments/attachments/history/claim-notificationsทั้งหมด0
- ข้อมูลหลักคงเดิม: users12 BU78 Budget264 settings1 AuditLogกลางคงอยู่และมีCLEAR_TEST_CLAIMSใหม่ ไม่มีbackupใหม่ของข้อมูลที่ลบ คืนจากหน้าเว็บไม่ได้ ข้อความเก่าในTelegramไม่ได้ลบหรือส่งซ้ำ ปุ่มคำขอเก่าจะไม่พบคำขอ
- สถานะปัจจุบันพร้อมเริ่มคำขอเดโม่ใหม่ อย่าอ้างว่าฐานยังมี5ใบหรือให้ตรวจคำขอIDเดิม โค้ดไม่เปลี่ยน ไม่มีmigration และไม่ได้restartบริการแทนผู้ใช้

## ปิดงาน 27 ตุลาคม 2026 — สรุปและจุดต่อ

- ตรวจระบบ: เว็บ/login ฐานข้อมูล Redis Cloudflared และwebhookใช้งานได้ Telegrampending0 ไม่มีmigrationค้าง ตัวแจ้งเตือนทำงานวันนี้ รับเงินอัตโนมัติdry-run0 คำขอ5ใบปิดครบ ADตรวจเฉพาะTCPถึงgateway ไม่ได้ล็อกอินจริง
- ซ่อมlog-cleanupที่containerRunningแต่คำสั่งล้มเพราะimageเก่าขาดopenpyxl: build/recreateเฉพาะตัวนี้ ไม่restartเว็บ ทดสอบretentionบนimageใหม่ผ่าน แล้วล้างAuditเกิน30วัน120รายการ notifications0 ตามที่ผู้ใช้อนุญาต เหลือเกินอายุ0 คืนจากหน้าเว็บไม่ได้ ไม่มีbackupใหม่ในงานนี้
- จำนวนข้อมูลธุรกิจหลังล้างคงเดิม: คำขอ5 การจ่าย6 ไฟล์แนบ5 ประวัติflow44 งานล้างกลับเข้ารอบทุก24ชม.ตามค่าเดิม ต้องดูLogประกอบRunningและrebuildทุกimageที่เกี่ยวข้องเมื่อเปลี่ยนdependencies
- จัดการ์ดตรวจสายอนุมัติใหม่ มีจำนวนคน ชื่อ/แผนก badgeปัญหา ปุ่มแก้ และสถานะครบสีเขียว รองรับคอม/มือถือ light/dark
- แก้คำเตือนtest.hrขาดผู้บริหารซึ่งเกิดจากการเช็กexecutiveตามflowเก่า ทั้งที่สายอนุมัติปัจจุบันครบแล้ว ไม่แก้userจริง ตรวจactiveผู้อนุมัติ/ผจก.บัญชีและผู้จ่ายจริง รองรับผู้จ่ายสำรอง CFOยังตั้งส่วนกลาง ไม่เปลี่ยนflow
- ผลล่าสุด262automated testsผ่านในtest DBแยก และChromiumการ์ดใหม่ผ่าน ไม่มีmigrationหรือTelegramทดสอบจริง โค้ดล่าสุด0e65b55pushแล้วก่อนสรุปนี้ ไม่มีงานแก้โค้ดค้าง
- รอบหน้าตรวจตัวล้างLogรอบถัดไปและหน้าการ์ดใหม่ แล้วเก็บUATที่ยังไม่ยืนยันครบ: ผจก.บัญชีส่งกลับ→หัวหน้าใหม่, ส่งกลับส่วนต่าง/ปุ่มเก่าไม่จ่ายเงินต้นซ้ำ, บัญชีเบิกเองสลับผู้จ่าย, หลายBudgetต่างแผนกมากกว่า1ฝ่าย, autoรับเงิน1/7วัน และเดือนค่าใช้จ่ายต่างเดือนเบิก ตรวจExcelรุ่นแก้Repairหากผู้ใช้ยังไม่ได้ยืนยัน ไม่ให้เริ่มเทส1–11ซ้ำทั้งหมด
- ข้อจำกัดเดิม: สาเหตุCloudflaredไม่เริ่มอัตโนมัติรอบก่อนยังไม่ยืนยัน; auditกลางเก็บ30วัน ไม่มีsnapshotแบบร่างทุกช่องหรือauditเปิดไฟล์ ประวัติภายในลบตามคำขอ ยังไม่ได้เปลี่ยนนโยบายเหล่านี้ และไม่ถือว่าUAT1–11ผ่านครบ

## 27 ตุลาคม 2026 — จัดการ์ดสายอนุมัติและแก้เตือนผู้บริหารเก่า

- test.hrไม่ได้ตั้งค่าผิด ผู้อนุมัติ/ผจก.บัญชี/ผู้จ่ายครบ แต่หน้าadminยังเช็กexecutiveแบบflowเดิม จึงเตือน“ขาดผู้บริหาร”ผิด แก้ให้ไม่บังคับช่องเก่า ไม่ได้เติม/เปลี่ยนuserจริงหรือลบfieldที่ใบเก่าอ้างอิง
- ตรวจผู้อนุมัติและผจก.บัญชีที่เปิดใช้งาน พร้อมผู้จ่ายจริงผ่านclaim_payer() รองรับบัญชีที่ใช้ผู้จ่ายสำรอง ไม่เตือนขาดaccountantผิดกรณีมีสำรองถูกต้อง และแจ้งผู้จ่ายเอง/ปิดใช้งาน/สำรองไม่ถูกต้องตามlogicเดิม
- ปรับเป็นการ์ด“ตรวจสอบสายอนุมัติ” มีจำนวนคน ชื่อ/แผนก ป้ายรายการที่ต้องแก้ ปุ่มแก้ชัดเจน และสถานะครบสีเขียว พร้อมบอกCFOตั้งค่าส่วนกลาง รองรับมือถือ/โหมดมืด bumpCSScacheversion ไม่มีเปลี่ยนflowหรือสิทธิ์
- 6testsเฉพาะผ่าน ตรวจChromiumหน้าจริงและfixtureมีรายการ/ไม่มีรายการที่1440/390ทั้งlight/darkผ่าน ไม่ล้นจอ ไม่มีJSerror ไม่มีแก้ข้อมูลผู้ใช้จริงระหว่างพัฒนา
- ทดสอบรวมผ่าน262เคสในtest DBแยก ไม่มีmigrationและdiff checkผ่าน

## 27 ตุลาคม 2026 — เช็กระบบและซ่อมตัวล้างLog

- เว็บ/login200 ฐานข้อมูลปกติ RedisPONG CloudflaredRunning webhookทดสอบด้วยupdateว่างที่มีsecretได้200 Telegrampending0 URLถูกต้อง Error530ที่getWebhookInfoเป็นประวัติ24ต.ค. ไม่ใช่ปัญหาปัจจุบัน ไม่มีmigrationค้าง
- แจ้งเตือนประจำวันมีmarkerวันนี้ รับเงินอัตโนมัติเปิด1/7วัน dry-run0 คำขอ5ใบเสร็จสิ้นทั้งหมดไม่มีค้าง ADเชื่อมต่อTCPได้ ยังไม่ได้ทดสอบล็อกอินจริง
- พบเฉพาะlog-cleanupขาดopenpyxlเพราะimageเก่า แม้containerRunningแต่คำสั่งล้มเหลว ผู้ใช้อนุญาตให้อัปเดตและแจ้งก่อนว่าจะลบLogเกิน30วันตามค่าตั้ง
- build imageใหม่เฉพาะlog-cleanup ทดสอบLogRetentionTestsบนimageใหม่ผ่าน1เคสในtest DBแยก แล้วup --no-depsเฉพาะserviceนี้ ไม่restartเว็บหรือบริการอื่น openpyxl3.1.5/system checkผ่าน ไม่ต้องแก้โค้ดหรือrequirements
- ผลล้างจริง: ลบAuditLogเกิน30วัน120รายการ notifications0 เหลือเกินอายุ0 ไม่มีbackupใหม่ในงานนี้และคืนLogจากหน้าเว็บไม่ได้ ข้อมูลธุรกิจเทียบก่อน/หลังเท่าเดิม: คำขอ5 การจ่าย6 ไฟล์แนบ5 ประวัติflow44
- ตัวล้างกลับเข้ารอบเดิมทุก86400วินาทีแล้ว เวลาปรับdependenciesครั้งหน้าต้องbuild/recreateทุกimageที่ใช้ ไม่ใช่restartอย่างเดียว และตรวจLogประกอบสถานะRunning ไม่มีส่งTelegramทดสอบจริง

## ปิดงาน 24 ตุลาคม 2026 — สรุปงานวันนี้

- กู้Telegram webhookโดยเปิดCloudflaredกลับมา ตรวจpending0และhealth callbackสำเร็จ พบเหตุการณ์serviceหยุดผิดปกติและเครื่องปิด/เปิด แต่ยังไม่ยืนยันสาเหตุไม่เริ่มอัตโนมัติ ยังไม่ได้เปลี่ยนนโยบายservice
- ปรับยอดสะสมCFO: ใบปิดแล้วใช้ยอดจริงรวมศูนย์ ใบค้างยังใช้ยอดขอ/ส่วนต่างที่ทราบ ข้อมูลเก่าไม่มียอดจริงfallbackยอดขอ ตัวอย่าง100ใช้80+4950=5030 ไม่ใช่5050 สูตรใหม่ใช้ในการส่ง/คำนวณรอบใหม่ ไม่เปลี่ยนsnapshotหรืออนุมัติย้อนหลัง
- Telegramขั้นอนุมัติแสดงยอดสะสมและเหตุผลเกินเกณฑ์ รอจ่ายแสดงยอดสะสมที่ใช้อนุมัติ ปิดงานแสดงยอดจริงสะสมเฉพาะใบปิดของคน/วันที่ขอเดียวกัน รอรับเงินไม่ใส่ซ้ำ เจ้าของBudgetยังเห็นเฉพาะส่วนของตน และCFOรับทราบไม่เพิ่มยอดสะสม ทั้งbot/groupใช้รูปแบบเดียวกัน ไม่ส่งย้อนหลัง
- หน้าเว็บแยกยอดสะสมณยื่นจากยอดจริงสะสมของวันที่ขอเบิก เช่น5050เทียบ5030 ใช้สิทธิ์เห็นยอดจริงเดิมและสูตรยอดจริงร่วมกับข้อความTelegram
- จัดExcel3แผ่น: สรุปคำขอ1แถวต่อใบ รายการค่าใช้จ่าย1แถวต่อรายการ ประวัติจ่าย1แถวต่อจ่ายจริง แยกยอดขอ/จริง/จ่าย/ส่วนต่าง/คืน ไม่บวกยอดคำขอซ้ำ ใช้ตัวกรอง/สิทธิ์เดิม มีหัวรายงาน สีแถว ล็อกหัวและSUBTOTALตามแถวที่แสดง
- ผู้ใช้พบExcelRepairหลังรุ่นแรก แก้โดยถอดstructuredTableและใช้worksheetfilterชั้นเดียว คงสี/ข้อมูล/สูตร ตรวจด้วยMicrosoft Excelจริงแบบread-onlyครบ3แผ่นและคำนวณได้ ผู้ใช้ต้องดาวน์โหลดใหม่ ไฟล์เก่าไม่เปลี่ยนเอง
- ผลสุดท้าย256automated testsผ่านในtest DBแยก พร้อมตรวจExcelจริง โค้ดล่าสุดecef778pushแล้วก่อนสรุปนี้ ไม่มีmigrationหรือเปลี่ยนข้อมูลคำขอระหว่างพัฒนา
- UATที่เห็นเพิ่มวันนี้: BR-69102401ยืม100ใช้80ปิดแล้ว และBR-69102402ออกก่อน4950ผ่านCFOปิดแล้ว ผู้ใช้ส่งภาพBR-69102403ยืม4000ใช้5500 ผจก.บัญชี/CFOอนุมัติส่วนต่าง จ่าย1500และยืนยันรับส่วนต่างปิดแล้ว จึงไม่ควรให้เทสhappy pathส่วนต่างซ้ำโดยไม่มีเหตุ
- รอบหน้าตรวจไฟล์Excelที่ดาวน์โหลดใหม่และข้อความใหม่ก่อน จากนั้นเก็บกรณียังไม่เห็นยืนยันครบ: ผจก.บัญชีส่งกลับแล้วเริ่มหัวหน้าใหม่, ส่งกลับส่วนต่างไม่จ่ายต้นซ้ำ/ปุ่มรับเงินเก่า, บัญชีเบิกเองสลับอีกคนจ่าย, หลายBudgetต่างแผนกมากกว่า1ฝ่าย, รับเงินอัตโนมัติ1/7วัน และเดือนค่าใช้จ่ายต่างเดือนเบิก ไม่อ้างว่าUAT1–11ผ่านครบแล้ว
- ข้อจำกัดLogยังเหมือนเดิม: เก็บกลาง30วัน ไม่มีsnapshotทุกช่องของแบบร่าง/ไม่มีauditเปิดไฟล์ ประวัติภายในคำขอลบตามคำขอ ยังไม่ได้รับงานแก้ส่วนนี้

## 24 ตุลาคม 2026 — แก้ Excel ต้อง Repair ตารางรายงาน

- ผู้ใช้เปิดไฟล์ใหม่แล้วExcelแจ้งซ่อมและลบTable/AutoFilterทั้ง3แผ่น ตรวจrecovery logยืนยันจริง การทดสอบopenpyxlเปิดกลับก่อนหน้าไม่เพียงพอสำหรับExcelจริง
- ตัดstructured Tableและตัวกรองชั้นซ้อนออก ใช้worksheet AutoFilterชั้นเดียวและลงสีแถวเอง ข้อมูล/3แผ่น/ยอดรวมSUBTOTAL/ล็อกหัว/รูปแบบเดิมคงอยู่ เพิ่มตรวจZIP/XMLห้ามมีtable partsและต้องมีfilterเดียวต่อแผ่น
- ชุดเฉพาะ10เคสผ่าน และเปิดด้วยMicrosoft Excelจริงผ่านCOMอินสแตนซ์แยกแบบซ่อน/read-only ครบ3แผ่นยังมีfilter คำนวณยอดขอรวม15220ได้ ไม่แตะไฟล์ที่ผู้ใช้เปิดหรือเซฟทับไฟล์ดาวน์โหลดเดิม
- ให้ผู้ใช้ดาวน์โหลดExcelใหม่จากเว็บ ไฟล์เก่ายังคงโครงสร้างเดิม ไม่ใช่ปัญหาข้อมูลคำขอ ตัวช่วยทดสอบอยู่D:/Python/output/validate-petty-report.ps1นอกrepo ไฟล์ทดสอบที่สร้างอยู่Windows Tempเท่านั้น
- ผลทดสอบรวมสุดท้ายผ่าน256เคส ไม่มีmigration ไม่แก้ข้อมูลคำขอ และdiff checkผ่าน

## 24 ตุลาคม 2026 — จัดระเบียบ Excel report

- ปุ่มExcelเดิมส่งออก3แผ่น: สรุปคำขอ1แถวต่อใบ / รายการค่าใช้จ่าย1แถวต่อรายการ / ประวัติจ่ายเงิน1แถวต่อการจ่าย แก้ปัญหายอดรวมคำขอซ้ำทุกบรรทัด
- แยกยอดขอ ยอดจริง จ่ายตามประวัติ ส่วนต่างที่จ่าย คืนแล้ว ต้องคืน และต้องจ่ายเพิ่มชัดเจน ยอดจ่ายรวมรวมส่วนต่างแล้ว ห้ามบวกซ้ำ มีหมายเหตุ เงินคืน/ค้างจ่ายคำนวณเมื่อมีประวัติจ่ายเงินต้น ยอดไม่ทราบเว้นว่างไม่แทนศูนย์ ไม่สมมุติข้อมูลเก่า
- มีชื่อรายงาน วันเวลาส่งออก ตัวกรองที่ใช้ หัวตารางสีน้ำเงิน แถวสลับสี ล็อกหัวกรอง ยอดรวมท้ายแผ่น รูปแบบวันที่/เงิน และตั้งพิมพ์แนวนอน ยังคงสิทธิ์/ตัวกรองเดิมและAudit Export
- เก็บรายชื่อผู้เกี่ยวข้องท้ายแผ่นสรุป รายการแยกBU/Budget/ผู้อนุมัติBudget ส่วนจ่ายแยกรอบ/วิธี/ผู้จ่าย/ชื่อสลิป ไม่ใส่pathภายในหรือแนบไฟล์สลิปในExcel
- เพิ่ม6regressionsและปรับ3export testsเดิม ผ่าน9เคสรวม ครอบคลุมหลายรายการ เงินส่วนต่าง/คืน ข้อมูลว่าง/ศูนย์/legacy ตัวกรอง/สิทธิ์ ไฟล์ว่าง รูปแบบและป้องกันข้อความกลายเป็นformula ไม่มีแก้ข้อมูลจริงระหว่างพัฒนา
- ผลสุดท้ายผ่าน255เคสทั้งหมด และตรวจชุดreport/เดือนซ้ำ10เคสหลังเปลี่ยนท้ายตารางเป็นSUBTOTALตามแถวที่กรองในExcel ปรับtestเดือนเดิมให้ตรงคอลัมน์ใหม่ ทดสอบสร้าง/เปิดรายงานข้อมูลจริง5ใบในหน่วยความจำผ่านทั้ง3แผ่น ไม่มีmigrationหรือแก้ข้อมูลจริง

## 24 ตุลาคม 2026 — เพิ่มยอดสะสมใน Telegram รอจ่ายและปิดงาน

- ผู้ใช้เห็นเคสBR-69102403ยืม4000ใช้5500แล้วเห็นควรเพิ่มยอดสะสมในข้อความรอจ่าย/ปิดงาน แต่ไม่ใส่ซ้ำตอนจ่ายแล้วรอรับเงิน
- รอจ่าย: “ยอดสะสมสำหรับอนุมัติวันที่ ... รวมคำขอนี้” ใช้ snapshot ที่อนุมัติ (ส่วนต่างใช้excess_daily_total; เงินต้นใช้daily_requested_total) ไม่มี snapshot ไม่เดาตัวเลข และไม่บอกให้อนุมัติCFOซ้ำในขั้นรอจ่าย
- ปิดงาน: “ยอดใช้จริงสะสมของวันที่ขอเบิก” รวมเฉพาะใบปิดที่มียอดจริงของผู้ขอ/วันเดียวกัน พร้อมคำอธิบาย ใช้สูตรร่วมกับหน้าเว็บ ไม่ใช่ยอดสะสมตอนอนุมัติ
- รอรับเงินและCFOรับทราบยังไม่แสดงยอดสะสม เจ้าของBudgetยังเห็นเฉพาะส่วนของตน ทั้งbot/groupได้ข้อความเดียวกัน ไม่ส่งข้อความเก่าย้อนหลัง ไม่เปลี่ยนข้อมูลคำขอจริง
- เพิ่ม4testsและปรับregressionการแสดงตามสถานะ ชุดเฉพาะ28เคสผ่านทั้งหมด ไม่มีTelegramจริงระหว่างทดสอบ
- ทดสอบรวมผ่าน249เคสในtest DBแยก ไม่มีmigrationและdiff checkผ่าน ข้อความมีผลตั้งแต่แจ้งเตือนครั้งถัดไป

## 24 ตุลาคม 2026 — เพิ่มยอดใช้จริงสะสมบนหน้ารายละเอียด

- เพิ่ม “ยอดใช้จริงสะสมของวันที่ขอเบิก” แยกจากยอดสะสม ณ ยื่น พร้อมคำอธิบายว่านับเฉพาะคำขอผู้ขอคนเดียวกัน วันขอเดียวกัน ที่ปิดแล้วและมียอดจริง ไม่รวมใบค้าง/ข้อมูลเก่าไม่มียอดจริง ยอดศูนย์นับได้
- กรณีตัวอย่างแสดงยอดจริงสะสม5030 เทียบ snapshot5050 เดิม ไม่เปลี่ยนประวัติอนุมัติหรือเกณฑ์CFO ทั้งสองใบของวันเดียวกันจะแสดงยอดจริงสะสมทั้งวันเท่ากัน
- ใช้สิทธิ์เดิมสำหรับข้อมูลยอดจริง (ผู้ขอ/บัญชีผู้รับผิดชอบ/ผจก.บัญชี/Admin) ผู้อนุมัติที่ดูรายละเอียดได้แต่ไม่มีสิทธิ์ยอดจริงไม่เห็นยอดรวมใหม่นี้ ไม่มีการเปลี่ยนยอดจริงในคำขอระหว่างพัฒนา
- เพิ่ม4regressions เรื่องยอด/ประวัติเดิม ขอบเขตวัน-ผู้ขอ-สถานะ-ยอดว่าง-ศูนย์ ยอดอัปเดต และสิทธิ์ ตรวจHTMLของBR-69102402แบบอ่านอย่างเดียวด้วย
- ทดสอบรวมผ่าน245เคสในtest DBแยก ไม่มีmigration ไม่ส่งTelegramจริง และdiff checkผ่าน

## 24 ตุลาคม 2026 — ยอดสะสมหลังคืนเงินและข้อความอธิบาย CFO

- ผู้ใช้พบ BR-69102401 ขอ100 ใช้จริง80 ปิดแล้ว แต่ BR-69102402 ขอ4950 ยังสะสม5050 จึงปรับคำขอที่ COMPLETED ให้ใช้ยอดจริงรวม (รวมศูนย์) ถ้าเก่าไม่มียอดจริงใช้ยอดขอ คำขอยังค้างยังนับยอดขอ/ส่วนต่างที่ทราบแล้วไม่หักเงินทอนก่อนปิด
- คำนวณใหม่กรณีนี้เป็น80+4950=5030 ยังเกิน5000และต้องผ่านCFO; ไม่เปลี่ยนขอบเขตผู้ขอ/วัน/สถานะหรือกติกาเคยผ่านCFOต้องอนุมัติยอดแก้อีกครั้ง
- Telegram bot/group แสดงยอดสะสมตามวันที่คำขอ รวมใบปัจจุบัน และเหตุผลเกินเกณฑ์ในขั้นหัวหน้า/ผจก.บัญชี/CFO/ส่วนต่างเท่านั้น ขั้นส่วนต่างใช้ snapshot ส่วนต่าง เจ้าของBudgetยังเห็นเฉพาะยอดของตน ไม่ใส่ยอดสะสมในจ่าย/รับเงิน/ปิดงาน/รับทราบ
- สำคัญ: ไม่แก้ snapshot ณ ยื่นของคำขอเก่า ข้อมูลอนุมัติหรือ Telegram ย้อนหลัง BR-69102402 ที่ปิดแล้วจึงยังแสดง snapshot เดิม5050 ยอดที่ส่งคำขอ/ส่งใหม่/แก้ยอดครั้งถัดไปใช้สูตรใหม่ ไม่ส่งข้อความจริงระหว่างทดสอบ
- ทดสอบรวมผ่าน241เคส และตรวจชุดข้อความซ้ำผ่าน7เคส ครอบคลุม80+4950=5030 ยอดจริงศูนย์ ข้อมูลเก่าไม่มียอดจริง ยอดค้าง/ส่วนต่าง เกณฑ์5000พอดี และซ่อน/แสดงยอดเฉพาะขั้นที่กำหนด ไม่มีmigration
- เริ่มวันแก้ webhook: เปิด Cloudflared service กลับสำเร็จ รายการค้างTelegramเหลือ0 และ health callback ยืนยันสำเร็จ พบปิดเครื่องเมื่อวานและ service crash หลายวัน สาเหตุไม่ขึ้นอัตโนมัติยังไม่ยืนยัน ยังไม่เปลี่ยนนโยบายบริการ

## ปิดงาน 22 ตุลาคม 2026 — สรุปวันนี้และจุดต่อรอบหน้า

- วันนี้ผู้ใช้เริ่ม UAT ข้อ 1–11 และแจ้ง flow โดยรวมตรงความต้องการ แต่ยังไม่ยืนยัน UAT ครบทุกกรณี
- ปรับ Telegram เจ้าของ Budget ให้เห็นเฉพาะยอด/รายการของตน; ปรับข้อความช่วงเคลียร์/แก้ยอด/ปิดงานให้ใช้ยอดจริง รับเงิน คืนเงินและส่วนต่างอย่างชัดเจน; ตัดยอดสะสมรายวันจากข้อความ แต่ยังใช้คำนวณเกณฑ์ CFO เหมือนเดิม
- เพิ่ม BU ค้นหาในสร้าง/แก้ผู้ใช้, ปฏิทินเดือนภาษาไทยบังคับเลือก *, Budget ขึ้นก่อนและซ่อน BU จากผู้ใช้ทั่วไปในหน้าข้อมูลหลัก, เพิ่มลบ BU พร้อมยืนยันและตรวจสิทธิ์
- เพิ่มบัญชีแก้ยอดออกก่อนก่อนจ่ายพร้อมประวัติและส่งอนุมัติใหม่เมื่อเข้าเกณฑ์; เตือนชัดเจนเมื่อเลือกโอนแต่ยังไม่แนบสลิป; ประวัติจ่ายแสดงวิธีจ่ายเข้มและพรีวิว/ดาวน์โหลดสลิปในหน้าเดิม
- Telegram มีส่งกลับทุกขั้นอนุมัติและย้อนเมนูเหตุผลได้ ส่วนต่างส่งกลับแก้ยอดจริง ไม่ยื่นจ่ายเงินต้นใหม่; เติม Log กลางอนุมัติ Telegram ให้ตรงเว็บและกันซ้ำ
- ผลตรวจล่าสุดผ่าน 237 automated tests ในฐานข้อมูลทดสอบแยก; UI สำคัญตรวจ Chromium รวมมือถือแล้ว ไม่มีแก้คำขอจริงหรือส่ง Telegram จริงระหว่างทดสอบพัฒนา โค้ดล่าสุด 657647d push แล้วก่อนสรุปนี้
- รอบหน้าทดสอบข้อความใหม่ใน bot/group, กลับเมนูแล้วอนุมัติ/ปฏิเสธ/ส่งกลับทั้งเงินต้นและส่วนต่าง, บัญชีแก้ยอดก่อนจ่ายกรณีธรรมดา/เข้าเกณฑ์ CFO/ยอดสะสม/แท็บเก่า, แนบสลิปและพรีวิว/ดาวน์โหลด, ตรวจ Log กลางหลังอนุมัติผ่าน Telegram พร้อมไล่ UAT ข้อ 2–11 ที่ยังไม่ได้ยืนยันครบ
- ข้อจำกัดที่รับทราบแต่ยังไม่ได้แก้: Log กลางเก็บ 30 วัน; แก้แบบร่างไม่มี snapshot ทุกช่อง; การเปิดไฟล์ไม่มี audit; ลบคำขอแล้วประวัติภายในหายตาม ไม่ใช่งานที่ถือว่าพัฒนาเสร็จในวันนี้

## 22 ตุลาคม 2026 — เติม Log กลางเมื่ออนุมัติผ่าน Telegram

- เพิ่ม APPROVE_CLAIM ใน Log กลางให้เหมือนอนุมัติผ่านเว็บ ครอบคลุม Budget หัวหน้า ผู้บริหารเดิม ผจก.บัญชี CFO และส่วนต่าง โดยประวัติในคำขอยังคงเดิม
- ทดสอบครบ 7 ขั้นตอน ผู้กด/เลขคำขอถูกต้อง กดซ้ำไม่เกิด Log ซ้ำ คนไม่มีสิทธิ์และการเปิด/ย้อนเมนูไม่สร้าง Log อนุมัติ ผ่านชุดเฉพาะ 13 เคส ไม่ส่ง Telegram จริง ไม่แก้ข้อมูลคำขอหรือสร้าง Log ย้อนหลัง
- ทดสอบรวมผ่านทั้งหมด 237 เคสใน test DB แยก ไม่มี schema เปลี่ยนและ diff check ผ่าน
- ยังไม่ได้เปลี่ยนอายุเก็บ Log (ปัจจุบัน 30 วัน) หรือเพิ่มประวัติแก้แบบร่างทุกช่อง/การเปิดไฟล์ รวมถึงนโยบายลบประวัติตามคำขอ

## 22 ตุลาคม 2026 — ประวัติการจ่ายเงินและพรีวิวสลิป

- ปรับคำว่าโอนเงิน/เงินสดเป็นสีเข้มตัวหนา พร้อมแสดงชื่อสลิปและปุ่มพรีวิว/ดาวน์โหลดรูปแบบเดียวกับไฟล์แนบ
- พรีวิวรูปและ PDF ในหน้าเดิม ใช้แผงเดียวกับไฟล์แนบ ตรวจสิทธิ์เดิมก่อนเปิดไฟล์ ไม่เปิดข้อมูลการจ่ายให้ผู้ที่ไม่มีสิทธิ์ ดาวน์โหลด URL เดิมยังใช้ได้
- เพิ่มทดสอบ 6 เคสเรื่องสิทธิ์ ชนิดไฟล์ headers และไฟล์หาย รวมทั้งหมดผ่าน 235 เคสใน test DB แยก ทดสอบ Chromium ผ่านทั้งพรีวิว ปิดด้วย Escape ดาวน์โหลด และมือถือ ไม่มี JS error
- ไม่เปลี่ยนข้อมูลคำขอ/ยอดจ่ายจริง ไม่ส่ง Telegram และไม่มี migration ผู้ใช้ลองรีเฟรชหน้าคำขอแล้วพรีวิวสลิปจริงได้เลย

## 22 ตุลาคม 2026 — เอายอดสะสมรายวันออกจาก Telegram ทั้งหมด

- ผู้ใช้ยืนยันไม่เอาบรรทัด “ยอดขอสะสมหลังแก้ยอด ... 6,170.00 บาท” จึงตัดทั้งยอดสะสมหลังแก้และ ณ ยื่น จากข้อความ bot/group ทุกสถานะ ไม่ใช่เฉพาะตอนเคลียร์เงิน ยอดของคำขอ/ใช้จริง/รับเงิน/คืนเงินยังแสดงเหมือนเดิม
- ยังเก็บและคำนวณยอดสะสมต่อคน/วันเพื่อตัดสิน CFO ตามเดิม ไม่แตะข้อมูลคำขอ/หน้าเว็บรายละเอียด/flow ไม่มี migration และไม่แก้ข้อความเก่าย้อนหลัง
- ทดสอบเฉพาะส่วนผ่าน31เคส เพิ่ม regression วนทุกสถานะและก่อน/หลังแก้ยอดว่า 6,170 ไม่อยู่ในข้อความ แต่ snapshot ยัง 6,170 และยังต้องผ่าน CFO
- ทดสอบรวมผ่าน229เคสทั้งหมดใน test DB แยก และ diff check ผ่าน

## 22 ตุลาคม 2026 — Telegram ส่งกลับทุกขั้น + ย้อนกลับจากเมนูเหตุผล

- เพิ่ม “ส่งกลับแก้ไข” ทุกขั้นอนุมัติ: เจ้าของ Budget / ผู้อนุมัติผู้ขอ / ผู้บริหารเดิม / ผจก.บัญชี / CFO / ผจก.บัญชีและ CFO ส่วนต่าง ไม่เพิ่มในรับทราบ/จ่ายเงิน/รับเงินที่ไม่ใช่การอนุมัติ
- เมนูเหตุผลส่งกลับและไม่อนุมัติมี “ย้อนกลับไปเลือกอนุมัติ / ไม่อนุมัติ” แก้ปุ่มในข้อความคำขอเดิมเพื่อเก็บรายละเอียดครบ ไม่เปลี่ยนสถานะ/ไม่ส่ง group/ไม่สร้างแจ้งเตือนงานใหม่ขณะเปิดหรือย้อนเมนู ถ้าแก้ keyboard ไม่สำเร็จมี fallback เป็นข้อความตรงพร้อมลิงก์
- ย้อนเฉพาะก่อนเลือกเหตุผลเพื่อดำเนินการสำเร็จ ไม่ใช่ undo คำขอที่ส่งกลับหรือปฏิเสธไปแล้ว ตรวจสิทธิ์/ขั้นตอนล่าสุดก่อนคืนปุ่มและก่อนบันทึกจริง กัน callback เก่า/กดซ้ำ
- ส่งกลับขั้นอนุมัติแรกยังไป RETURNED ตามเดิม แต่ส่งกลับขั้นส่วนต่างไป PENDING_CLEARANCE ให้แก้ยอดจริง/หลักฐาน คงเงินต้นที่จ่ายแล้ว ไม่เปิดใบเบิกต้นฉบับให้ยื่นจ่ายเงินต้นซ้ำ ล้างอนุมัติส่วนต่างรอบเก่า ส่งยอดใหม่แล้วกลับ ผจก.บัญชี → CFO ตามเกณฑ์ ใช้ shared handler เดียวกับเว็บแบบล็อก row/บันทึกประวัติใน transaction
- แจ้งเตือนแก้ยอดที่ส่งกลับยังใช้สรุปยอดจริง/รับเงิน/ต้องคืน และสรุปคนอนุมัติไม่เอารอบก่อนตีกลับมาปนรอบใหม่
- ทดสอบใหม่11เคสครอบคลุม7ช่วงผู้อนุมัติ รวมย้อนแล้วอนุมัติ/ไม่อนุมัติ/สิทธิ์/สถานะเก่า/ส่วนต่าง/เว็บ ผ่าน และ regression workflow เดิม36เคสผ่าน ไม่มีส่ง Telegram หรือแก้คำขอจริงระหว่างพัฒนา
- ผลทดสอบรวมรอบสุดท้ายผ่าน 228 เคสทั้งหมด, migration drift/diff check ผ่าน ปรับ test เมนูเดิมให้คาดหวังแถวที่4คือย้อนกลับ ปุ่มส่งกลับขั้นอื่นมีผลในข้อความใหม่ ไม่ส่ง root keyboard เก่าย้อนหลังเอง แต่เปิดเมนูเหตุผลจากข้อความเดิมจะใช้ handler ใหม่ทันที

## 22 ตุลาคม 2026 — ข้อความช่วงเคลียร์เงินให้ชัดทุกขั้น

- ตรวจ BR-69102203 แล้วข้อมูลถูก: รับเงิน 100 ลงจริง 45 บัญชีแก้เป็น 50 คืน 50 ปัญหาเป็นการแสดงข้อความก่อนจบยังโชว์ยอดขอ100/ยอดสะสม550 และตอนจบยอด100ซ้ำ ผู้ใช้ยืนยันให้ปรับตามนี้
- ช่วงรอตรวจ/แก้ยอด/รออนุมัติส่วนต่าง/จ่ายส่วนต่างและรับเงิน/เสร็จสิ้น แสดงยอดใช้จริงรวม+รายรายการเป็นยอดจริง ไม่แปะยอดขอซ้ำในวงเล็บ ใช้ “รับเงินแล้ว” หนึ่งบรรทัด และไม่แสดงยอดสะสมรายวันช่วงเคลียร์ ส่วนตอนยื่น/อนุมัติเริ่มต้น/Budget ยังเหมือนเดิม
- ก่อนปิดเป็น “ต้องคืนเงิน” หลังปิดเป็น “คืนเงินแล้ว”; ส่วนต่างยังไม่จ่ายเป็น “ต้องจ่ายเพิ่ม” ที่บันทึกจ่ายแล้วเป็น “จ่ายเพิ่มแล้ว” ถ้ายังรอผู้ขอยืนยันรับส่วนต่าง ใช้ “จ่ายเงินแล้วรวม” ไม่อ้างว่ารับแล้ว
- ตัวอย่าง 100/45 รอตรวจ → ต้องคืน55; บัญชีแก้45→50 → ต้องคืน50; เสร็จสิ้น → รับเงิน100 ใช้จริง50 คืนแล้ว50 ยอดรับ100แสดงครั้งเดียว
- แก้เฉพาะการ render แจ้งเตือน bot/group ไม่แตะยอด/flow/ข้อมูลจริง และไม่แก้หรือส่งข้อความเก่าย้อนหลัง ทดสอบเฉพาะส่วน17เคสผ่าน รวม endpoint แก้ยอดแล้วปิดตามเคสจริง/ส่วนต่าง/ข้อมูลเก่า/initial Budget
- ผลทดสอบรวมผ่าน 217 เคสทั้งหมดใน test DB แยก และ diff check ผ่าน ไม่มี migration หรือแก้ยอดคำขอจริง

## 22 ตุลาคม 2026 — แจ้งเตือนเสร็จสิ้นเน้นยอดใช้จริง/เงินทอน

- ผู้ใช้ขอให้ข้อความตอนจบรวมยอดใช้จริงให้ชัด โดยเฉพาะกรณีบัญชีแก้ยอด/มีเงินทอน แก้ shared notify ตอน COMPLETED ทั้ง bot/group: “ยอดใช้จริงรวม” เป็นยอดหลัก แยก “ยอดเบิกตามคำขอ”, “ยอดจ่ายรวม” เมื่อมี ledger, “ส่วนต่างที่จ่ายเพิ่ม” และ “เงินทอนคืน”
- ตัวอย่าง 200 ใช้จริง 138 → ยอดใช้จริงรวม 138 / ยอดเบิก 200 / เงินทอนคืน 62 ยอดศูนย์แสดง 0 ไม่แทนด้วยยอดเบิก รายการใช้ยอดจริงรายรายการพร้อมยอดขอในวงเล็บ
- เอายอดสะสมรายวันออกเฉพาะข้อความเสร็จสิ้น ไม่แตะข้อความก่อนอนุมัติ/ก่อนจ่าย คำนวณเงินทอนจากประวัติจ่ายทั้งครั้งแรก+ส่วนต่างเทียบยอดจริง ข้อมูลเก่าที่ไม่มียอดจริงระบุว่าไม่บันทึก ไม่สร้างยอดจริง/เงินคืนขึ้นเอง; ledger เก่าที่ขาด initial ใช้ยอดคำขอเดิมประกอบ และหากไม่มีหลักฐานจ่ายส่วนต่างจะไม่เรียกว่าจ่ายแล้ว
- ใช้ทุกทางที่จบงานผ่าน notify เดียวกัน เช่น บัญชีปิดงาน/ผู้ขอรับเงิน/ระบบรับอัตโนมัติ ไม่เปลี่ยนยอดใน DB หรือ flow และไม่แก้/ส่งข้อความเก่าย้อนหลัง
- เพิ่ม 10 tests ครอบคลุมเงินทอน/จ่ายเพิ่ม/ยอดศูนย์/แก้ยอด/ข้อมูลเก่า/รายรายการ/ข้อความสถานะอื่น และ endpoint ปิดงานจริง ผ่านแล้ว ไม่ส่ง Telegram จริงระหว่างพัฒนา
- ผลทดสอบรวมผ่าน 214 เคสทั้งหมดใน test DB แยก และ diff check ผ่าน ไม่มี schema เปลี่ยน

## 22 ตุลาคม 2026 — เตือนเมื่อโอนเงินแต่ไม่แนบสลิป

- แก้กรณีกดบันทึกแล้วเงียบ เพราะ file input ที่ hidden ถูกตั้ง required ทำให้ native validation บล็อกก่อน submit แต่แสดง tooltip ไม่ได้
- เพิ่มข้อความแนะนำว่าโอนต้องแนบสลิป และข้อความแดง “กรุณาแนบสลิปการโอนก่อนบันทึกจ่ายเงิน” ใต้ช่องแนบ เมื่อ invalid/พยายามส่งไม่ครบให้เลื่อนและโฟกัสปุ่มแนบ พร้อมหยุดก่อนเปิดยืนยัน
- แนบไฟล์แล้วซ่อนคำเตือน; ล้างไฟล์แล้วกดส่งจะเตือนอีก; เปลี่ยนเงินสดล้างคำเตือนและไม่บังคับสลิป มีการ sync ค่าเมื่อเปิดหน้า และใช้คีย์บอร์ดเปิด picker ได้ เงื่อนไข server เดิมยังคงอยู่
- ใช้กับออกก่อน/ยืม/ส่วนต่างทั้งหมด เพิ่ม regression ตรวจทั้งสามกรณี และ Chromium ทดสอบจริงผ่านทุกจุดรวมมือถือ/ไม่มี JS error กดยกเลิกทุก dialog (zero POST) ไม่มีจ่ายเงินจริง/แนบไฟล์ลงระบบจริงระหว่างพัฒนา
- ผลตรวจรวมผ่าน 204 เคสทั้งหมดใน test DB แยก และ diff check ผ่าน

## 22 ตุลาคม 2026 — บัญชีแก้ยอดเบิกออกก่อนก่อนจ่ายเงิน

- ผู้ใช้ยืนยัน: กรอกผิดเล็กน้อย เช่น 200 → 250 ให้บัญชีแก้แล้วจ่ายต่อได้ ถ้ายอดใหม่/ยอดสะสมเข้าเกณฑ์ CFO หรือคำขอนี้เคยต้องผ่าน CFO ให้กลับ ผจก.บัญชี → CFO อนุมัติยอดใหม่ก่อนจ่าย ไม่เริ่มที่หัวหน้า/Budget ใหม่ในกรณีนี้
- เพิ่ม “แก้ไขยอดก่อนจ่าย” แบบกางได้ใกล้ส่วนจ่ายเงิน สำหรับเบิกออกก่อนใน PENDING_PAYMENT ที่ยังไม่มีการจ่าย/ยอดจริง ให้บัญชีผู้รับผิดชอบหรือ Admin ที่ไม่ใช่ผู้ขอแก้รายรายการ มีการยืนยันและหมายเหตุ ไม่แก้วันขอเบิก/เดือนค่าใช้จ่าย ไม่แก้หลังจ่าย/ปิดรายการ และไม่เปลี่ยนฟังก์ชันแก้ยอดจริงของเบิกยืมเดิม
- เก็บประวัติ AMOUNT_CORRECTED + CORRECT_REQUESTED ยอดก่อน–หลังรวมและแยกรายการ พร้อมแจ้งผู้ขอ/group ตรวจค่าทั้งหมดก่อนเขียน ไม่บันทึกครึ่งหนึ่งหากบางรายการผิด
- ยอดที่ต้องอนุมัติใหม่ล็อกผู้ขอเพื่อคำนวณยอดสะสม ล้าง timestamp อนุมัติ/รับทราบรอบเก่า ส่ง ผจก.บัญชีก่อน CFO; กรณีเคยผ่าน CFO แม้แก้ลดก็ยังต้องผ่านอีกรอบตาม flow เดิม ข้อความอนุมัติไม่นับการอนุมัติยอดเก่าเป็นยอดใหม่
- ป้องกันฟอร์มเก่า/กดซ้ำด้วย amount_revision ทั้งแก้ยอดและจ่าย หลังแก้ต้องเปิดยอดล่าสุดก่อนจ่าย จ่ายเป็นยอดเต็มที่แก้แล้ว ไม่ใช่ส่วนต่าง และรอผู้ขอยืนยันรับเงินตามปกติ
- ลง claims.0025 เพิ่ม flag/ตัวนับและชื่อประวัติ ไม่มีแก้ยอดคำขอจริงหรือสร้างคำขอจริงระหว่างพัฒนา Chromium ทดสอบเปิดส่วนแก้/กรอก/ข้อมูลฟอร์ม/ยืนยันแล้วกดยกเลิก (zero POST)/มือถือ ผ่าน ไม่มี JS error
- รอผู้ใช้ UAT: 200 → 250 แล้วจ่าย/รับเงิน; 4,000 → 5,500 รอ ผจก.บัญชี → CFO; ยอดสะสมต่อวันเกิน 5,000; เคยผ่าน CFO แล้วแก้ลด; ฟอร์มจ่ายจากแท็บเก่าต้องไม่จ่ายโดยไม่ตรวจยอดใหม่
- ผลทดสอบรวมรอบสุดท้ายผ่านทั้งหมด 203 เคส ใน test DB แยก, migration drift/diff check ผ่าน; หน้าเว็บจริงเปิดตรวจและกดยกเลิกเท่านั้น ไม่มีส่งแก้ยอดจริง

## 22 ตุลาคม 2026 — เพิ่มลบ BU

- เพิ่มปุ่ม “ลบ” ข้าง “แก้ไข” ในตาราง BU พร้อม dialog ยืนยัน ระบุว่านำออกจากรายการให้เลือก ไม่เปลี่ยนข้อมูลคำขอเดิม
- ลบได้เฉพาะเจ้าหน้าที่บัญชี ผจก.บัญชี Admin และ CFO ที่ตั้งไว้; POST เท่านั้น มี CSRF และตรวจสิทธิ์ server ไม่ใช่แค่ซ่อนปุ่ม
- บันทึก DELETE_BU พร้อมผู้ลบ/รหัส/ชื่อ ใน transaction เดียวกับการลบ กดซ้ำ/ไม่พบรหัสเป็น 404 ไม่สร้างประวัติซ้ำ ค่า BU ที่บันทึกในผู้ใช้/คำขอ/รายการเก่าไม่ถูกลบตาม ไม่มี migration
- ทดสอบเฉพาะส่วนผ่าน 13 เคส รวมสิทธิ์ทุกบทบาท/GET/login/CSRF/คงข้อมูลเดิม/ประวัติ และ Chromium เปิด dialog แล้วกดยกเลิกผ่าน ไม่ได้กดยืนยันลบ BU จริงระหว่างพัฒนา
- ทดสอบรวมทั้งระบบผ่าน 190 เคส ไม่มี migration เปลี่ยน และ diff check ผ่าน

## 22 ตุลาคม 2026 — Budget ขึ้นก่อน / จำกัดการเห็น BU หน้าข้อมูลหลัก

- ย้ายส่วนเพิ่มข้อมูลและตาราง Budget ขึ้นก่อน BU ในหน้า master data
- ผู้ใช้ทั่วไปเห็นชื่อหน้า “Budget” และเฉพาะ Budget แผนกตัวเอง ไม่เห็นข้อมูล/ค้นหา/ตาราง BU หรือข้อความ Distribution Rule โดยฝั่ง view ไม่ส่งรายการ BU มาให้ด้วย
- เจ้าหน้าที่บัญชี ผจก.บัญชี Admin และ CFO ที่ตั้งค่าไว้ยังเห็นและจัดการ Budget/BU ได้ตามสิทธิ์เดิม ตรวจ POST ป้องกันการแก้ข้อมูลจากผู้ใช้ทั่วไปเหมือนเดิม
- ปรับเฉพาะหน้าข้อมูลหลักตามภาพ ไม่เปลี่ยนช่อง BU ในฟอร์มเบิกหรือหน้าข้อมูลผู้ใช้
- ทดสอบ BudgetSettingsTests ผ่าน 7 เคส และ Chromium หน้า actual finance/ทั่วไปผ่านการเรียง Budget ก่อน BU/ซ่อน BU/ค้นหา/มือถือ/ไม่มี JS error ไม่แก้ข้อมูลจริงระหว่างตรวจ
- ทดสอบรวมทั้งระบบผ่าน 184 เคส และ diff check ผ่าน

## 22 ตุลาคม 2026 — แก้ตามผู้ใช้: ปฏิทินเดือนไทย + บังคับเลือก *

- ผู้ใช้ต้องการปฏิทินเหมือนเดิม ไม่ต้องการแยก dropdown เดือน/ช่องปี จึงเปลี่ยนเป็นช่องเดียว เปิดป๊อปอัปเลือก 12 เดือนไทย เลื่อนปีได้ แสดงปี พ.ศ. และปุ่ม “เดือนนี้” โดยยังเก็บ/ส่งค่า YYYY-MM และแสดงชื่อเดือนไทยในหน้ารายละเอียด/Telegram/ใบพิมพ์/Excel
- บังคับเลือกในสร้าง/แก้ไขคำขอ มี * และ native validation ที่ช่องแสดงผล พร้อมตรวจ server; `can_submit` กันแบบร่าง/คำขอตีกลับที่ไม่มีเดือนส่งอนุมัติ ข้อมูลเก่าไม่ถูกเติมเดือนไปเองและคำขอที่กำลังเดิน flow ไม่ถูกส่งกลับ
- รองรับแท็บเก่าที่ส่งแบบเดือน/ปีแยก; ไม่มี migration หรือแก้คำขอจริงระหว่างพัฒนา
- ทดสอบเฉพาะส่วนผ่าน 14 เคส และ Chromium ผ่านปฏิทิน/12 เดือน/เลื่อนปี/เลือกซ้ำ/ปิด Escape/required/ค่า ISO/จอคอมและมือถือ ไม่มี JS error
- ทดสอบรวมทั้งระบบผ่าน 183 เคส ไม่มี migration เปลี่ยนและ diff check ผ่าน

## 22 ตุลาคม 2026 — เดือนค่าใช้จ่ายภาษาไทย

- ผู้ใช้ขอให้ตัวเลือกเดือนและค่าที่แสดงเป็นไทย เปลี่ยนจาก native month picker ที่ขึ้น Jan/Feb ตามภาษาเครื่อง เป็น dropdown เดือนไทย (ค้นหาได้) + ช่องปี พ.ศ.
- รายละเอียด/ใบพิมพ์/Telegram bot และ group/Excel แสดง “ตุลาคม 2569” แทน “10/2026” ผ่าน formatter เดียว ข้อมูลเก่าแสดงใหม่อัตโนมัติ ไม่แก้วันที่ย้อนหลัง ไม่เปลี่ยนวันที่ขอเบิกหรือเกณฑ์ยอดสะสม CFO และไม่มี migration
- ยังเลือกครั้งเดียวต่อคำขอ ไม่บังคับเหมือนเดิม แต่ถ้าเริ่มกรอกต้องกรอกเดือน+ปีครบ; ตรวจเดือน/ปีผิดช่วง และรองรับ POST YYYY-MM จากแท็บเก่าที่เปิดค้าง
- ทดสอบเฉพาะส่วนเกี่ยวข้องผ่าน 17 เคส และ Chromium หน้าเบิกจริงผ่านทั้งเดือนไทย/ปี พ.ศ./ค่าที่ส่ง/จอคอมและมือถือ ไม่มี JS error ไม่สร้างคำขอจริงระหว่างตรวจ
- ผลทดสอบทั้งระบบผ่าน 182 เคส ไม่มี migration เปลี่ยนและ diff check ผ่าน

## 22 ตุลาคม 2026 — ผลเทสข้อ 1 และปรับข้อความ/BU

- ผู้ใช้แจ้งว่า flow ข้อ 1 โดยรวมตรงตามต้องการ แต่ข้อความหาเจ้าของ Budget แสดงยอดทั้งคำขอทำให้สับสน จึงปรับให้แสดงเฉพาะรายการที่ผู้รับคนนั้นต้องอนุมัติ พร้อมยอดรวมรายการของเขาและชื่อแผนก ไม่แสดงยอดสะสมทั้งวันในข้อความขั้นนี้ ทั้ง bot/group ใช้ข้อความที่ปรับแล้ว ส่วนผู้อนุมัติของผู้ขอและขั้นถัดไปยังเห็นทั้งคำขอเหมือนเดิม
- ตัวอย่างคำขอ IT 100 + HR 200: แจ้ง HR เป็น “ยอดขออนุมัติ Budget (แผนก HR): 200.00 บาท” และแสดงเฉพาะรายการ HR ไม่ใช่ยอดรวม 300 บาท ข้อความเก่าที่ส่งแล้วไม่แก้ย้อนหลัง/ไม่ส่งซ้ำเอง
- Dropdown BU หน้าสร้างและแก้ไขผู้ใช้ค้นหาได้แล้ว ใช้ component เดียวกับหน้าเบิก ทดสอบ Chromium จริงค้นหา/เลือก ECOM และค่าใน FormData ถูกต้องทั้งสองหน้า ไม่มี JS error หรือหน้าล้นบนมือถือ
- เพิ่ม regression tests 4 เคสสำหรับข้อความแยกผู้อนุมัติและคงยอดรวมในขั้นถัดไป ไม่ส่ง Telegram จริงหรือแก้ข้อมูลคำขอระหว่างตรวจ ยังรอผู้ใช้เทสข้อความใหม่และข้อ 2–11 ต่อ
- ผลตรวจรวม: automated tests ผ่าน 181 เคสทั้งหมดใน test DB แยก และ git diff --check ผ่าน

## ปิดงาน 20 ตุลาคม 2026 — พร้อมให้ผู้ใช้ไล่เทส

- ผู้ใช้ขอหยุดวันนี้ และจะกลับมาเทสจริงวันที่ 21 ตุลาคม 2026 ข้อ 1–11 ทำครบในส่วนพัฒนาแล้ว ยังไม่ถือว่า UAT ผ่านครบ
- โค้ดล่าสุด 0d51ab6 push origin/main แล้ว; automated tests ผ่าน 177 เคส, migrations ลงแล้ว, system check/migration drift ผ่าน ไม่สร้างคำขอจริงเพิ่มระหว่างพัฒนา
- พรุ่งนี้ไล่ทั้งเบิกออกก่อนและเบิกยืม บนเว็บ/Telegram ทุกบทบาท:
  1. Budget ต่างแผนก/หลายแผนกอนุมัติครบก่อนหัวหน้าผู้ขอ; ไม่อนุมัติแล้วกลับแก้/ลบรายการและส่งใหม่
  2. ผจก.บัญชีส่งกลับ → ผู้ขอแก้ → ตรวจ Budget ที่เกี่ยวข้อง → ผู้อนุมัติของผู้ขอ → ผจก.บัญชี
  3. จ่ายเงินสดไม่บังคับสลิป; โอนต้องแนบสลิป ทั้งเงินครั้งแรกและส่วนต่าง
  4. รับเงินเอง/รับอัตโนมัติ: ออกก่อน 7 วัน, ยืมครั้งแรก 1 วัน, ส่วนต่าง 1 วัน; ระบบตรวจทุก 5 นาทีและเคารพสวิตช์ตั้งค่า
  5. บัญชีแก้ยอดจริงก่อนปิด, ส่วนต่าง → ผจก.บัญชี → CFO เมื่อเข้าเกณฑ์; ยอดสะสมต่อคน/วันและ Manager ขึ้นไปยังใช้เกณฑ์ CFO ตาม flow
  6. จ่ายส่วนต่างแล้วรอรับเฉพาะส่วนต่างก่อนปิด; ปุ่มรอบเก่า/กดซ้ำไม่ยืนยันผิดรอบ
  7. เดือนค่าใช้จ่ายแยกจากวันที่เบิก บันทึก/แก้ไขแล้วยังคงอยู่ และแสดงในรายละเอียด/Telegram/ใบพิมพ์/Excel
  8. Kan เบิกให้ HQ จ่าย และกลับกัน ทั้งครั้งแรก/ส่วนต่าง; จ่ายให้ตัวเองไม่ได้แม้เป็น Admin
- เทสจริงแล้วพบปัญหาค่อยแก้ตามผล ไม่เพิ่ม scope เอง

## อัปเดต 20 ตุลาคม 2026 — ข้อ 10–11

- ข้อ 10 เพิ่ม “ค่าใช้จ่ายของเดือน” เลือกเดือน/ปีครั้งเดียวต่อคำขอ แยกจากวันที่ขอเบิก ใช้ระบุข้อมูล ไม่เปลี่ยนวันรวมยอด CFO; ยังไม่บังคับและไม่เติมข้อมูลเก่าย้อนหลัง แสดงในรายละเอียด ใบพิมพ์ Telegram bot/group และคอลัมน์ท้าย Excel
- ข้อ 11 เพิ่ม “ผู้จ่ายสำรองเมื่อเบิกเอง” ในสร้าง/แก้ไขผู้ใช้และ Django Admin เลือกบัญชีที่ active อีกคน เมื่อบัญชีเบิกเองจะส่งให้อีกคนจ่ายทั้งครั้งแรก/ส่วนต่าง ถ้าไม่ได้ตั้งสำรองยังใช้บัญชีเดิมที่ผูกไว้ได้หากเป็นคนละคน; ขาดผู้จ่าย/เลือกตัวเอง/ผู้จ่าย inactive จะส่งคำขอไม่ได้
- กันจ่ายเงินให้ตัวเองฝั่ง server แม้เป็น Admin และซ่อนฟอร์มจ่าย; Telegram callback จ่ายแบบเดิมไม่เปลี่ยนสถานะ ต้องเปิดเว็บเลือกวิธีจ่าย/แนบสลิปเหมือนเดิม
- ตั้ง test.accounting.kan และ test.accounting.hq ให้เป็นผู้จ่ายสำรองของกันและกันแล้ว ไม่ hardcode ใน flow; migration accounts.0013 + claims.0024 ลงแล้ว ไม่สร้างคำขอทดสอบจริง
- รอ UAT: วันที่เบิกคนละเดือนกับค่าใช้จ่าย/แก้แบบร่างแล้วข้อมูลยังอยู่; Kan เบิกให้ HQ จ่าย และสลับกัน; ตรวจส่วนต่างยังจ่ายโดยอีกคนและผู้ขอกดรับเงินตามข้อ 9
- ผลตรวจ: automated tests 177 เคสผ่านทั้งหมดใน test DB แยก, system check ผ่านและไม่มี migration ค้าง; ยังไม่ถือว่าผู้ใช้เทสหน้าเว็บ/Telegram จริงครบแล้ว

## อัปเดต 20 ตุลาคม 2026 — ข้อ 9 ยืนยันรับเงินส่วนต่าง

- ข้อ 9: จ่ายส่วนต่างแล้วอยู่ `PAID` รอผู้ขอยืนยันรับเฉพาะส่วนต่าง จากนั้น `COMPLETED`; ไม่ส่งกลับไปรอลงยอดจริงอีกครั้ง. คำขอเสร็จสิ้นเดิมไม่เปิดกลับมา
- รอ 1 วัน (24 ชั่วโมง) นับจาก event `SUPPLEMENTAL_PAID` ล่าสุด; งาน `auto_confirm_receipts` ตรวจทุก 5 นาทีตาม scheduler เดิม เมื่อครบกำหนดจึงบันทึกว่าเป็นระบบรับอัตโนมัติและปิดรายการ. ส่วนต่างใช้ 1 วันคงที่ แม้ปรับระยะเวลารับเงินยืมครั้งแรก; สวิตช์ `auto_receive_enabled` ยังควบคุมการรับอัตโนมัติทุกกรณี
- ปุ่ม Telegram และฟอร์มเว็บผูก `payment_event_id` กับรอบจ่าย; ปุ่ม/ฟอร์มรับเงินรอบแรกไม่สามารถยืนยันส่วนต่างได้. Legacy callback `receive` รองรับเฉพาะรอบแรก ส่วนรอบใหม่ใช้ `receive-<payment event id>`
- เปลี่ยนชื่อประวัติ `SUPPLEMENTAL_PAID` เป็น “จ่ายเงินส่วนต่าง”; ใช้ `RECEIVED`/`AUTO_RECEIVED` พร้อมยอดเงินและหมายเหตุแยกรอบยืนยัน. ใบพิมพ์อ้างอิงการรับเงินรอบล่าสุดเพื่อแยกผู้ขอกดเอง/ระบบอัตโนมัติ
- หน้าเว็บ, Telegram, tracker, แจ้งเตือนและสรุปงานค้างแสดงรอยืนยันรับเงินส่วนต่าง; CFO ที่เป็นกรณีรับทราบยังกดได้ระหว่างรอผู้ขอรับส่วนต่าง
- ก่อนแก้ข้อ 9 ตรวจฐานข้อมูลจริงมีคำขอ 0; ตั้งค่า auto เปิด, เงินยืมรอบแรก 1 วัน, เงินสดย่อย 7 วัน. ไม่สร้างคำขอทดสอบจริงระหว่างพัฒนา
- ข้อ 10–11 ยังรอทำ: เลือกเดือนค่าใช้จ่ายครั้งเดียวต่อคำขอ, ผู้จ่ายสำรองที่ตั้งในข้อมูลผู้ใช้เมื่อเจ้าหน้าที่บัญชีเบิกเอง
- UAT ข้อ 9: ยืม → รับเงินครั้งแรก → ลงใช้จริงเกิน → อนุมัติส่วนต่างตามเกณฑ์ → จ่ายเพิ่ม → ผู้ขอยืนยันส่วนต่างจึงปิด; ตรวจยอดยืนยันเป็นส่วนต่าง, ปุ่มรอบเก่า/กดซ้ำไม่ปิดผิดรอบ, auto ครบ 24 ชั่วโมง, CFO รับทราบยังทำได้, ใบพิมพ์และประวัติแยก manual/auto
- ทดสอบทั้งระบบผ่าน 165 เคส; ลง `claims.0023_supplemental_payment_receipt_label` แล้ว. Scheduler `daily-reminders` Running และตรวจ auto แบบ dry-run พบ 0 รายการครบกำหนด. ยังรอ UAT ของผู้ใช้/Telegram จริง

## ปิดงาน 19 ตุลาคม 2026 — ข้อ 8 และข้อมูล BU/Budget

- ข้อ 1–7 ลงโค้ดแล้ว: อนุมัติ Budget ข้ามแผนกก่อนผู้อนุมัติผู้ขอ, Budget ไม่อนุมัติส่งกลับแก้ไข, accounting manager ส่งกลับแล้วเริ่มอนุมัติใหม่, วิธีจ่ายโอนบังคับสลิป/เงินสดไม่บังคับ, ยืนยันรับเงินสดย่อย 7 วัน/เงินยืม 1 วัน, บัญชีแก้ยอดใช้จริงก่อนปิดหรือก่อนจ่ายส่วนต่างพร้อมประวัติ (ผู้ใช้ยืนยันไม่วนอนุมัติเมื่อบัญชีแก้ยอดที่อนุมัติส่วนต่างแล้ว)
- ข้อ 8: ยอดสะสมแยกผู้ขอตาม `request_date`; ใบที่ยื่นแล้วและยอดใช้จริงที่ขอเพิ่มแล้วนับในยอดสะสม รวมใบเสร็จสิ้น; ไม่รวม DRAFT/RETURNED/REJECTED/CANCELLED. เกินเกณฑ์ที่ snapshot ไว้ตอนส่งคำขอ (ปกติ 5,000; เท่ากับยังไม่เกิน) ใบปัจจุบันต้องผ่าน CFO หลังผู้จัดการบัญชี ไม่ย้อนเปลี่ยนเส้นทางใบก่อนหน้า. ล็อกแถวผู้ขอระหว่างคำนวณและส่งคำขอเพื่อกันส่งพร้อมกันแล้วนับยอดตกหล่น
- ส่วนต่าง: ผู้จัดการบัญชีอนุมัติก่อน CFO; CFO ต้องอนุมัติถ้าคำขอเดิมเข้าเกณฑ์อยู่แล้ว, ผู้ขอ Manager ขึ้นไป, ยอดใช้จริงเกินเกณฑ์ หรือยอดสะสมรวมส่วนต่างเกินเกณฑ์. ตัวอย่าง 4,000 → 5,500 และ 6,000 → 7,000 ต้องผ่าน CFO รอบส่วนต่างแยกจากรอบแรก. ยอดเล็กที่ไม่เข้าเกณฑ์ยังเป็น CFO รับทราบหลังผู้จัดการบัญชี
- ข้อ 9–11 ยังไม่ทำ: ยืนยันรับเงินส่วนต่างภายใน 1 วันแล้วปิด, เลือกเดือนค่าใช้จ่ายครั้งเดียวต่อคำขอ, ผู้จ่ายที่เบิกเองต้องให้อีกบัญชีจ่าย. ปัจจุบันจ่ายส่วนต่างแล้วปิดตาม flow ก่อนข้อ 9
- นำเข้า `BU + Budget.xlsx`: BU 78 และ Budget 264 รายการใน 21 แผนก; BU dropdown แสดง Distribution Rule อย่างเดียว. Budget ไม่มีจำนวนเงิน/รอบงบแล้ว. บัญชี/ผู้จัดการบัญชี/CFO/Admin เพิ่มแก้ master ได้. ผู้ใช้ทั่วไปอ่าน Budget เฉพาะแผนกตัวเอง แต่แบบเบิกเลือกแผนกอื่นได้ตาม flow อนุมัติ
- หน้า master เป็นตารางค้นหา/แบ่งหน้า 10,20,50; หน้าเบิก dropdown ค้นหาได้ทุกช่องรวมแถวเพิ่มใหม่ และทำงานกับ partial navigation
- ล้างคำขอทดสอบเดิม 10 ใบ, แจ้งเตือน 71, ไฟล์แนบ 10 ตามผู้ใช้สั่งแล้ว; ณ ก่อน migration ข้อ 8 ฐานข้อมูลจริงมีคำขอ 0 ใบ. ไม่สร้างคำขอจริงเพื่อทดสอบระบบ
- UAT ต่อ: สะสม 3,000+2,000 (ยังไม่ต้อง CFO) แล้วเพิ่ม 0.01 (ต้อง CFO), ต่างคน/ต่างวันไม่นับรวม; เงินยืม 4,000 ใช้ 5,500; 6,000 ใช้ 7,000 ให้ CFO กดสองรอบ; ส่วนต่างไม่เข้าเกณฑ์ยังรับทราบ; เทียบเว็บ/Telegram/Dashboard และตรวจบัญชีแก้ยอดไม่วนอนุมัติ
- ตรวจครบทั้งระบบผ่าน 155 เทสต์ รวมเว็บและ Telegram; `claims.0022_daily_totals_and_excess_cfo` ลง Docker DB แล้ว. ยังต้องให้ผู้ใช้ทดสอบ Bot จริงและคำขอจริงในรอบ UAT
- โค้ดขึ้น GitHub `main` แล้วถึง `d9a329e`; ผู้ใช้ให้หยุดทำฟีเจอร์วันนี้ และเลื่อนข้อ 9–11 ไปวันที่ 20 ตุลาคม 2026. ไม่มีการตั้ง reminder อัตโนมัติ

### เริ่มงาน 20 ตุลาคม 2026

1. ข้อ 9: เมื่อจ่ายเงินส่วนต่างแล้วต้องรอผู้ขอยืนยันรับเงินอีกครั้ง ภายใน 1 วัน; ไม่กดให้ระบบถือว่ารับแล้วและปิดรายการ. เพิ่มรอบนี้ให้เว็บ/Telegram/งานอัตโนมัติ/ประวัติตรงกัน ปัจจุบันยังจ่ายส่วนต่างแล้วปิดทันที
2. ข้อ 10: คงการเลือกวันที่คำขอเดิม เพิ่มช่อง “ค่าใช้จ่ายของเดือน…” เลือกครั้งเดียวทั้งคำขอ เพื่อแยกเดือนที่ใช้เงินจริง เช่น ยื่นเดือน 10 เป็นค่าใช้จ่ายเดือน 11
3. ข้อ 11: ตั้งผู้จ่ายสำรองในข้อมูลผู้ใช้ เมื่อเจ้าหน้าที่บัญชีเป็นผู้ขอเบิกเอง ต้องให้อีกบัญชีเป็นผู้จ่าย ห้ามจ่ายตัวเอง; ตัวอย่าง `test.accounting.kan` ↔ `test.accounting.hq` แต่ให้ตั้งค่าได้สำหรับผู้ใช้จริง ไม่ hardcode ชื่อ test
4. ผู้ใช้ยังไม่ได้ทำ UAT หลังล้างข้อมูล: ใช้รายการทดสอบข้อ 8 ด้านบนร่วมกับ flow ข้าม Budget/คืนแก้ไข/วิธีจ่าย/ยืนยันรับเงิน; automated tests ไม่แทนการทดสอบ Telegram จริง

## ปิดงาน 16 ตุลาคม 2026 — สถานะล่าสุด

- ปรับลำดับ **CFO รับทราบ**: คำขอทั่วไปและยอดใช้จริงเกินส่งแจ้งเตือน/เปิดปุ่มรับทราบหลังผู้จัดการบัญชีกดอนุมัติเท่านั้น ไม่แจ้งพร้อมคิวผู้จัดการบัญชี; ก่อนถึงขั้นนี้เว็บและ Telegram กดรับทราบไม่ได้ ส่วนกรณี CFO ต้อง **อนุมัติ** ยังใช้ flow เดิม
- เพิ่มเทสต์ลำดับรับทราบและสิทธิ์ก่อน/หลังผู้จัดการบัญชีอนุมัติ; automated tests ทั้งระบบผ่าน **121 รายการ**; โค้ด push ขึ้น `main` แล้วที่ `42e932f`
- ผู้ใช้พบปุ่ม Telegram กดไม่ได้และลิงก์คำขอขึ้น Cloudflare `Error 1033` สาเหตุที่ยืนยันได้คือ Windows Service `Cloudflared` หยุด: เครื่องปิด 15 ต.ค. 19:15 แล้วเปิด 16 ต.ค. 08:01 แต่บริการไม่ได้กลับมาทำงานเอง แม้ตั้ง `Automatic`; เหตุที่ไม่เริ่มอัตโนมัติยังไม่ทราบแน่ชัด **ไม่ใช่ข้อผิดพลาดของ flow ปุ่ม**
- หลังเปิดบริการกลับ `Cloudflared` เป็น `Running`, Telegram webhook มี pending update 0 และ Django รับ `POST /telegram/webhook/` ตอบ HTTP 200 แล้ว; ค่า `last_error_message: 530` ที่ Telegram ยังแสดงเป็นประวัติข้อผิดพลาดเดิม ไม่ใช่หลักฐานว่าขณะนี้ยังล่ม
- งานใหม่จากเดโมมีประมาณ **10 ข้อ** แต่ผู้ใช้ยังไม่ได้ส่งรายละเอียดและจะทยอยส่งภายหลัง จึงยังไม่ตีความหรือเริ่มแก้รายการเหล่านั้น

### เริ่มงานครั้งถัดไป

1. รับข้อปรับจากผู้ใช้ทีละข้อ ถ้ากติกาไม่ชัดให้ถามก่อนลงมือ และทดสอบผลกระทบต่อเว็บ/Telegram ตามขอบเขตของข้อนั้น
2. ทดสอบคำขอใหม่บน Telegram จริงอีกครั้งเพื่อยืนยันจังหวะข้อความ CFO หลังผู้จัดการบัญชีอนุมัติ ทั้งคำขอปกติและส่วนต่าง; เทสต์อัตโนมัติผ่านแล้วแต่ยังไม่ได้ยืนยัน UAT ครบสองกรณี
3. พิจารณาย้าย Tunnel ไปเครื่องที่เปิดตลอดหรือเพิ่มการตรวจ/กู้บริการหลังบูต ก่อนพึ่งพา Telegram webhook ในงานจริง; อย่าสรุปว่าระบบพร้อม production จากการเปิด Tunnel กลับเพียงครั้งเดียว

## ปิดงาน 15 ตุลาคม 2026 — บันทึกก่อนหน้า

- วันนี้เพิ่มตัวเลือก Budget **รายเดือน/รายปี** ต่อรายการ และแสดงยอดรวมเทียบเป็นรายปี (`รายเดือน × 12 + รายปี`) ในหน้า Budget ของฉัน; งบเดิมถือเป็นรายปีจาก migration `core.0020` ที่ลงใน Docker DB แล้ว ช่องชื่อ/จำนวนเงิน/รอบงบประมาณอยู่แถวเดียวบนจอกว้างและเรียงลงบนมือถือ
- Budget ยังเป็นข้อมูลอ้างอิงของผู้ใช้แต่ละคน **ไม่ผูกหรือหักยอดตามคำขอเบิก** และยอดเทียบรายปีไม่ใช่ยอดคงเหลือหรือยอดแยกตามปีงบประมาณ
- ปรับ Dashboard ให้เห็นความคืบหน้าคำขอที่ค้างแบบอัตโนมัติบนหน้าแรก; เมื่อไม่มีคำขอค้างจะซ่อนส่วนติดตามทั้งหมด รวมถึง card ที่เกี่ยวข้อง
- บังคับกรอก Description, BU, Department, Budget และ Requested amount ทุกแถวของรายการเบิก; ปรับ infographic ให้ตรงกับ flow ปัจจุบัน
- เพิ่มค่าใน System Settings สำหรับยืนยันรับเงินเบิกยืมอัตโนมัติเมื่อผู้ขอยังไม่กดภายในจำนวนวันที่ตั้งไว้ (ค่าเริ่มต้น 3 วัน) และเก็บงานระยะห่าง UI ของการตั้งค่า; เปิด/ปิดการบังคับลายเซ็นครั้งแรกและปุ่มพิมพ์ได้จากงานวันที่ 14 ต.ค.
- ผลตรวจล่าสุด: automated tests **120 รายการผ่าน**, `makemigrations --check --dry-run` ไม่พบ migration ค้าง, `git diff --check` ผ่าน; การจัดหน้า Budget รอบสุดท้ายเป็น CSS หลังชุดทดสอบ แต่ไม่ได้เปลี่ยนกฎธุรกิจ
- ยังไม่ได้ยืนยัน UAT ด้วยผู้ใช้จริงสำหรับฟีเจอร์วันนี้ โดยเฉพาะการแสดงผล Budget บนจอหลายขนาด, live tracking และงานตั้งค่ายืนยันรับเงินอัตโนมัติ; ควรทดสอบก่อนใช้งานจริง
- โค้ดก่อนอัปเดต handoff อยู่บน GitHub branch `main` ถึง `9338ce9`; การอัปเดตเอกสารนี้ให้ดู commit ถัดไป

### เริ่มงานครั้งถัดไป

1. ลองเพิ่ม/แก้ Budget รายเดือนและรายปีในหน้าเว็บจริง ตรวจยอดเทียบรายปี, งบเดิม และเลย์เอาต์ desktop/mobile
2. ทดสอบคำขอที่ค้างและคำขอเสร็จสิ้นว่ากล่องติดตามบน Dashboard แสดง/ซ่อนถูกต้อง และตรวจข้อบังคับทุกช่องของรายการเบิก
3. ทดสอบ auto-confirm รับเงินเบิกยืมด้วยระยะเวลาสั้นในสภาพทดสอบ รวมทั้งปิดฟังก์ชัน แล้วตรวจประวัติ/การแจ้งเตือนและไม่ให้กระทบเบิกเงินสดย่อย
4. ก่อน production ยังต้องทบทวน UAT ทุกบทบาท, Telegram จริง, การตั้งค่าโดเมน/HTTPS และ backup; ยังไม่มีการยืนยันว่า production พร้อมใช้งาน

## ผล UAT 8 ตุลาคม 2026 — Dashboard และการแก้ยอดแบบร่าง

- ผู้ทดสอบยืนยันว่าการ์ดสถานะที่มอบหมายงานให้เจ้าหน้าที่บัญชีและลิงก์รายการตรงตามที่ต้องการแล้ว; ถือว่าพฤติกรรม Dashboard ส่วนนี้ผ่าน UAT เบื้องต้น
- ผู้ทดสอบสร้าง/แก้แบบร่าง 7,000 → 4,000 บาทแล้วพบว่า CFO เปลี่ยนจากขั้นบังคับอนุมัติเป็นรับทราบถูกต้อง; เคสแก้ยอดข้ามเกณฑ์ผ่าน UAT เบื้องต้น ส่วนเกณฑ์ปัจจุบันคือ **ไม่เกิน 5,000 บาทรับทราบ, เกิน 5,000 บาทอนุมัติ** สำหรับผู้ขอระดับพนักงาน
- งานที่ควรทดสอบต่อเป็นลำดับแรก: เบิกยืมเกิน 5,000 บาทให้เดินครบผู้อนุมัติ → ผู้จัดการบัญชี → CFO → จ่ายเงิน → ผู้ขอยืนยันรับ → ลงยอดใช้จริง → ปิดรายการ; แล้วทดสอบยอดใช้จริงเท่ากัน/ต่ำกว่า/เกิน, หลักฐาน, ส่งกลับแก้ไข, ไม่อนุมัติ และยกเลิกคืนเงินครบ
- `UAT_CHECKLIST.md` ปรับตาม flow ล่าสุดแล้ว; ใช้เป็นรายการทดสอบหลักแทนฉบับ 23 กันยายนที่มีขั้นผู้บริหารตามวงเงินแบบเก่า

## อัปเดต 8 ตุลาคม 2026 — การ์ดสถานะของผู้รับงาน

- แก้ Dashboard ให้การ์ดสถานะงานรอนับคำขอที่ผู้ใช้รับมอบหมายด้วย ไม่ใช่เฉพาะคำขอที่ตนเป็นผู้ขอ: รอผู้อนุมัติ, รอบัญชีอนุมัติ, รอ CFO อนุมัติ/รับทราบ, รอจ่ายเงิน, รอบัญชีตรวจยอดใช้จริง และรออนุมัติส่วนต่าง
- ลิงก์ของการ์ดเปิดหน้ารายการที่กรองตรงกับจำนวนบนการ์ด; การ์ดเสร็จสิ้นยังนับผู้ขอหรือเจ้าหน้าที่บัญชีที่ผูกไว้ และการ์ดยกเลิกนับผู้ขอหรือผู้ที่กดยกเลิก โดยไม่รวมผู้ที่เคยอนุมัติอย่างเดียว
- การ์ดสรุปด้านบน `คำขอของฉัน` และ `รายการเสร็จสิ้น` เปิดรายการที่ตรงกับตัวเลขด้วย; ชื่อส่วน pipeline สำหรับผู้ใช้ทั่วไปเป็น `ติดตามคำขอและงานของคุณ`
- เทสต์ Dashboard ครอบคลุมงานที่มอบหมายและตรวจตัวเลขเทียบจำนวนรายการที่เปิดได้ทุกการ์ดแล้ว; เทสต์ทั้งระบบผ่าน 102 เคส ยังต้อง UAT บัญชีที่ผูกกับคำขอใหม่ เช่น `BR-69100801` ว่า `รอบัญชีตรวจ` ขึ้น 1 และกดไปเจอรายการ

## สรุป 7 ตุลาคม 2026 — ผล UAT 5 คำขอ และงานต่อ 8 ตุลาคม

- ทดสอบจริง 5 คำขอและปิดรายการทั้งหมดแล้ว: `BR-69100601` เบิกออกไปก่อน 2,000 บาท (พนักงาน), `BR-69100701` เบิกออกไปก่อน 7,000 บาท (พนักงาน/CFO อนุมัติ), `BR-69100702` เบิกออกไปก่อน 1,500 บาท (Manager/CFO อนุมัติ), `BR-69100703` เบิกยืม 200 บาท ใช้จริง 138 บาท (คืนส่วนต่าง), `BR-69100704` เบิกยืม 200 บาท ใช้จริง 250 บาท (ผู้จัดการบัญชีอนุมัติส่วนต่าง; CFO รับทราบแยกสองเรื่อง)
- ยืนยันสาเหตุเคส `BR-69100701`: ผู้ทดสอบสร้างแบบร่าง 7,000 บาท แล้วแก้รายการเป็น 6,000 บาทก่อนส่ง; หน้าแก้โหลดรายการล่วงหน้าไว้ ทำให้ยอดรวมและข้อมูล BU/แผนก/Budget บนหัวคำขออาจคำนวณจาก cache เก่า แก้โค้ดให้ดึงค่าล่าสุดจากฐานข้อมูลและเพิ่มเทสต์ regression แล้ว แต่คำขอที่ปิดไปยังคงยอดรวม/ยอดจ่าย 7,000 บาทกับรายการย่อย 6,000 บาท **ไม่แก้ย้อนหลัง** และไม่ถือว่าเคส UAT นี้ผ่าน
- ปุ่ม `พรีวิว` ไฟล์แนบในหน้ารายละเอียดเปิดแผงลอยด้านขวาในหน้าเดิมแล้ว รองรับภาพและ PDF; ปุ่มดาวน์โหลดยังคงเดิม และ endpoint PDF อนุญาตฝังเฉพาะหน้าในโดเมนเดียวกัน
- เทสต์อัตโนมัติทั้งระบบผ่าน 100 เคสหลังแก้บั๊กแบบร่าง ณ 7 ต.ค. 2026 แต่ยังต้อง UAT หน้าเว็บ/Telegram และตรวจความถูกต้องของข้อมูลจริง
- **เริ่ม 8 ต.ค. 2026:** (1) สร้างคำขอใหม่ทดสอบแก้แบบร่าง 7,000 → 6,000 และ 7,000 → 4,000 ตรวจยอดรวม/BU/เส้นทาง CFO; (2) เบิกยืมใช้จริงเท่ายอดยืม; (3) เบิกยืมเกิน 5,000 บาท ตรวจลำดับผู้อนุมัติ → ผู้จัดการบัญชี → CFO; (4) เบิกยืมไม่แนบไฟล์ตอนสร้าง แต่ต้องแนบตอนลงยอดใช้จริง; (5) ส่งกลับแก้ไข/ไม่อนุมัติ/ยกเลิกหลังคืนเงินครบ; (6) หลายรายการคนละ Budget และพรีวิวภาพ/PDF ในหน้าเดิม
- ยัง **ไม่ได้ตั้งการแจ้งเตือนอัตโนมัติ** สำหรับ 8 ต.ค. เพราะเซสชันนี้ไม่มีเครื่องมือสร้าง Scheduled task; รายการข้างต้นเป็น handoff ไม่ใช่การแจ้งเตือนที่จะเด้งเอง

## อัปเดต 7 ตุลาคม 2026 — การ์ดสถานะ CFO

- ขั้นเคลียร์เงินยืมของผู้ขอเหลือกรอก `ยอดใช้จริง` แยกแต่ละรายการกับไฟล์แนบเท่านั้น; ไม่ต้องกรอกรายละเอียดใช้จริง/สรุป/เหตุผลยอดเกินอีกแล้ว ต้องมีไฟล์อย่างน้อย 1 ไฟล์โดยนับไฟล์ที่แนบตอนยื่นคำขอด้วย; ช่องแนบใช้ picker แบบเดียวกับฟอร์มสร้างคำขอ ปุ่มส่งยอดเล็กลง
- หากยอดใช้จริงเกินยอดยืม การส่งยอดจะเข้าผู้จัดการบัญชีอนุมัติส่วนต่างอีกครั้ง และ CFO รับทราบโดยไม่บังคับกด ก่อนเจ้าหน้าที่บัญชีจ่ายเพิ่มและปิดรายการ; เทสต์อัตโนมัติทั้งระบบผ่าน 99 เคส ยังรอ UAT บนหน้าเว็บจริง
- Dashboard แสดง 14 การ์ดเป็น 2 แถว แถวละ 7 ใบบนจอใหญ่; จอแคบยังปรับจำนวนคอลัมน์ตามขนาดหน้าจอ
- แทนการ์ด `รอผู้บริหาร` ของ flow เก่าด้วย `รอ CFO อนุมัติ` ซึ่งนับเฉพาะคำขอที่ผู้จัดการบัญชีอนุมัติแล้วและ CFO ยังไม่กด; `รอบัญชีอนุมัติ` นับเฉพาะส่วนที่ผู้จัดการบัญชียังไม่กด จึงไม่ซ้ำกับการ์ด CFO อนุมัติ
- เพิ่ม `รอ CFO รับทราบ` สำหรับทั้งการรับทราบคำขอปกติและยอดใช้จริงเกิน (ไม่บังคับก่อน flow เดินต่อ); ถ้าคำขอเดียวค้างทั้งสองเรื่อง การ์ดนับหนึ่งคำขอ
- ชื่อการ์ด `รอหัวหน้า` เปลี่ยนเป็น `รอผู้อนุมัติ`; กดการ์ดบัญชี/CFO จะเปิดหน้ารายการที่กรองให้ตรงกับตัวเลข
- การ์ด CFO ทดสอบอัตโนมัติผ่านแล้ว; ยังรอ UAT การแสดงผลจริงบนเบราว์เซอร์ของผู้ใช้

## ปิดงาน 6 ตุลาคม 2026 — เตรียม UAT ต่อพรุ่งนี้

- Flow ปัจจุบัน: คำขอทุกยอดเริ่มที่ **ผู้อนุมัติ** ที่เลือก/ผูกไว้ แล้วไปผู้จัดการบัญชี; หากยอดรวมเกิน 5,000 บาท หรือผู้ขอระดับ Manager/ผู้บริหาร ต้องให้ CFO กดอนุมัติหลังผู้จัดการบัญชี ก่อนถึงเจ้าหน้าที่บัญชี (ยอดไม่เกินเกณฑ์ของพนักงาน CFO รับทราบอย่างเดียว)
- ชื่อช่องเลือกและชื่อในรายละเอียดคำขอใช้คำว่า `ผู้อนุมัติ` แล้ว
- แก้หน้าแก้ไขแบบร่างที่มีไฟล์แนบ: ฟอร์มลบไฟล์ไม่ซ้อนในฟอร์มหลักอีก ทำให้ปุ่มบันทึกทำงาน; ปุ่ม `บันทึกแบบร่าง` อยู่ฝั่งซ้ายบนจอใหญ่ และปรับเวอร์ชัน CSS เพื่อให้เบราว์เซอร์โหลดสไตล์ใหม่
- ลบข้อมูลคำขอทดสอบเดิม 8 รายการ พร้อม 8 รายการย่อย, 50 ประวัติอนุมัติ, ไฟล์แนบ 4 ไฟล์ และการแจ้งเตือนที่ลิงก์ถึงคำขอ 51 รายการ; ตรวจแล้วเหลือคำขอ 0 รายการ ณ เวลาลบ บัญชีผู้ใช้/ตั้งค่าระบบ/Audit Log ไม่ถูกลบ และข้อความ Telegram เดิมยังอยู่
- ทดสอบอัตโนมัติทั้งระบบผ่าน 97 เคสหลังปรับ flow; หลังแก้แบบร่าง ชุดคำขอผ่าน 51 เคส; ยังไม่ได้ UAT ด้วยผู้ใช้จริงมากนัก
- พรุ่งนี้เริ่ม UAT ใหม่: สร้างและแก้แบบร่างทั้งสองประเภท, ตรวจไฟล์แนบแบบออกเงินไปก่อน, ทดสอบยอดไม่เกิน/เกิน 5,000 และผู้ขอระดับ Manager, ตรวจลำดับอนุมัติบนเว็บ/Telegram จนปิดรายการ

## อัปเดต 6 ตุลาคม 2026 — Flow หลังเดโม (ให้ยึดหัวข้อนี้เมื่อขัดกับบันทึกเก่า)

- แยก `เบิกเงินสดย่อย` (ออกเงินไปก่อน; ต้องแนบเอกสารอย่างน้อย 1 ไฟล์ตั้งแต่บันทึกคำขอ) และ `เบิกยืมเงิน` (แนบเอกสารตอนขอได้แต่ไม่บังคับ)
- คำขอทุกยอด (รวมเกินเกณฑ์ตั้งค่า เริ่มต้น 5,000 บาท) ส่งให้ผู้อนุมัติที่ผูกไว้กับผู้ขอก่อนเสมอ แล้วจึงถึงผู้จัดการบัญชี; **ไม่สลับไปผู้บริหารตามสายเมื่อยอดเกินเกณฑ์**
- ฟอร์มคำขอและหน้าสร้างผู้ใช้ไม่แสดงช่องผู้บริหารตามสายแล้ว ช่อง `ผู้อนุมัติ` ต้องกรอกทุกคำขอ; ใบพิมพ์ใช้ผู้อนุมัติจริงในขั้นแรก โดยยังอ่านประวัติเคสเก่าที่อนุมัติผ่านผู้บริหารได้
- CFO ใน System Settings รับทราบทุกเคส; ยอดเกินเกณฑ์หรือผู้ขอระดับ Manager/ผู้บริหาร (ไม่ว่ายอดเท่าไร) ต้องให้ผู้จัดการบัญชีอนุมัติก่อน แล้วจึงแจ้งและเปิดสิทธิ์ให้ CFO อนุมัติ ก่อนถึงเจ้าหน้าที่บัญชี; ยอดไม่เกินเกณฑ์ของพนักงาน CFO รับทราบอย่างเดียว
- กรณี CFO แค่รับทราบ มีปุ่ม `รับทราบ` ปุ่มเดียวใน Telegram และหน้าเว็บของ CFO; หน้าเว็บถามยืนยันก่อนกด กดสำเร็จแล้วบันทึกชื่อ/เวลาในประวัติและแจ้ง Telegram group ครั้งเดียว ไม่เปลี่ยนสถานะหรือขวาง flow (ยอดใช้จริงเกินก็มีการรับทราบแยก) ข้อความ Telegram ที่ส่งก่อนเพิ่มปุ่มจะไม่อัปเดตย้อนหลัง แต่รับทราบรายการเดิมผ่านหน้าเว็บได้
- แจ้งเตือนในเว็บ: เปิดกระดิ่งเพื่อดูรายการโดยไม่ mark read; กดข้อความแต่ละรายการจึงอ่านทีละรายการและลด badge; ปุ่ม `อ่านทั้งหมด` เป็นทางเลือกแยกต่างหาก
- แต่ละรายการขอเบิกมี BU, แผนก และ Budget ของตัวเอง กรอกเองใน MVP; หัวคำขอยังคง snapshot รายการแรกเพื่อรองรับข้อมูล/รายงานเก่า
- เบิกเงินสดย่อย: บัญชีจ่ายแล้วปิดทันที; เบิกยืม: ผู้ขอยืนยันรับเงินและลงยอด/รายละเอียดใช้จริงรายรายการ จากนั้นบัญชีตรวจและปิด ถ้าใช้เกินส่งผู้จัดการบัญชีอนุมัติส่วนต่างอีกรอบ CFO รับทราบแต่ไม่บังคับกด แล้วบัญชีจ่ายเพิ่มและปิด
- เพิ่ม migration: `accounts.0012`, `claims.0014`–`0017`, `core.0017`; ลงใน Docker DB วันที่ 6 ตุลาคม 2026 แล้ว ต้องเลือก CFO ใน System Settings และกำหนดระดับตำแหน่งของผู้ใช้จริงก่อนส่งคำขอใหม่ (ผู้ใช้เดิมเริ่มต้นเป็นพนักงาน)
- Django check และเทสต์ทั้งหมด 97 เคสผ่านหลังปรับ flow ล่าสุด; ไม่มีคำขอค้างในสถานะ `PENDING_EXECUTIVE` ตอนตรวจ จึงไม่ย้ายข้อมูลคำขอเดิม; ยังต้อง UAT กับผู้ใช้จริงและทดสอบ Telegram callback บน Bot จริงก่อน production

## อัปเดตล่าสุด — 29 กันยายน 2026

### งานที่เสร็จวันนี้

- เพิ่ม System Settings ที่ผู้ดูแลปรับเองได้: `Prefix เลขที่เอกสาร`, `เวลาแจ้งเตือนงานค้างรายวัน`, และ `ระยะเวลาเก็บ Log` (ค่าเริ่มต้น 30 วัน)
- เพิ่ม Telegram Webhook health check: ส่งปุ่มยืนยันไปยัง Telegram ของ System Admin และตรวจ callback จริง พร้อม Audit Log
- ปรับ notification toast ให้อยู่เหนือ sticky header และจัด UI Settings/Dark Mode
- หน้าสร้างคำขอเบิกรองรับสถานที่ `อื่นๆ` พร้อมชื่อสถานที่เอง; ใช้ชื่อนั้นใน Telegram และ Excel (หน้าสร้างผู้ใช้ยังมีเฉพาะสำนักงานใหญ่/กาญจนบุรี)
- Telegram notification ใช้ไอคอนตามสถานะคำขอ และลิงก์ `📄 เปิดรายละเอียดคำขอ`

### สถานะเทคนิค

- Migrations ที่ลงใน Docker แล้ว: `core.0014` ถึง `core.0016`, `accounts.0011`, `claims.0013`
- Commit ล่าสุดบน `main`: `1c7a347`
- ทดสอบล่าสุดผ่าน: Django checks, accounts tests, reminder/log retention, claim export และ Telegram webhook/approval tests

### เริ่มงานครั้งถัดไป

1. UAT Telegram Webhook ด้วย System Admin ที่มี Telegram User ID
2. ทดสอบสร้างคำขอด้วยสถานที่ `อื่นๆ` ให้ครบ Telegram, Excel, รายละเอียด และเอกสารพิมพ์
3. Phase ถัดไป: Private Vehicle ตาม PRD (แยกโมดูล/workflow จาก Petty Cash)

## อัปเดตล่าสุด — 26 กันยายน 2026

### งานที่เสร็จวันนี้

- เพิ่มการตั้งค่า Light/Dark mode รายผู้ใช้: ค่าเริ่มต้นเป็น Light และบันทึกลงฐานข้อมูล จึงใช้ธีมเดิมได้ข้ามอุปกรณ์/เบราว์เซอร์
- ปรับประสิทธิภาพรายการคำขอและ Dashboard: ใช้ `select_related` / `prefetch_related`, กรองงานในฐานข้อมูล และเพิ่ม index สำหรับข้อมูลที่ค้นหาบ่อย
- เพิ่ม Daily Telegram Reminder เวลา 08:00: ส่งสรุปงานค้างรายบุคคลตามผู้รับผิดชอบ และสรุปรวมเข้ากลุ่ม; ทดสอบการส่งทั้งกลุ่มและ Direct Message แล้ว
- ปรับ Dark mode ของ header, notification, card ผู้ดูแล และตัวกรองหน้าภาพรวมระบบให้มี contrast ชัดเจน
- ปรับหน้า Login บนมือถือให้ส่วนเข้าสู่ระบบเริ่มชิดแบนเนอร์ขึ้น, เพิ่มเครดิตทางการ `© 2026 Window Asia · Developed by IT WA` และเพิ่มความเข้มของขอบช่องกรอก
- คงพื้นหลังหลักของระบบเป็นแบบเรียบตามเดิม หลังทดลองลายพื้นหลังแล้วไม่ใช้

### การตรวจสอบ

- Django system check ผ่านหลังการปรับหน้า Login ล่าสุด
- ชุดทดสอบ accounts/core และ workflow ที่เกี่ยวข้องผ่านก่อนงานปรับ UI ล่าสุด
- โค้ดล่าสุดอยู่บน GitHub branch `main` ที่ commit `b14a56d`

### จุดเริ่มงานครั้งถัดไป

1. ทำ UAT แบบ end-to-end ด้วยบัญชีแต่ละบทบาท โดยเฉพาะ Dark mode และหน้าจอมือถือ
2. ตรวจสอบค่า Production สำหรับ Telegram ได้แก่ token, chat ID, timezone และเวลา Daily Reminder
3. เตรียม Deploy: HTTPS/domain, `CSRF_TRUSTED_ORIGINS`, static files, database backup และ monitoring

## อัปเดตก่อนหน้า — 25 กันยายน 2026

### งานที่เสร็จวันนี้

- ปรับระบบใช้งานและ UX หลัก: แจ้งเตือนบนเว็บแบบอัปเดตอัตโนมัติ, ตัวเลขแจ้งเตือนจะค้างจนผู้ใช้กดเปิดดูรายละเอียด, และ Date picker แสดง/รับค่าวันที่แบบ `DD/MM/YYYY` โดยไม่อิงรูปแบบเครื่องผู้ใช้
- ปรับ Telegram: ข้อความแจ้งเตือนมีสถานะ, Budget และลิงก์เปิดรายละเอียดคำขอ เพื่อให้ผู้อนุมัติเข้าดูข้อมูลก่อนดำเนินการได้
- เพิ่มไฟล์แนบจากเจ้าหน้าที่บัญชีแบบไม่บังคับ; ผู้ใช้เปิดพรีวิว/ดาวน์โหลดได้ และแยกชื่อผู้แนบให้ชัดว่าเป็นผู้ขอหรือบัญชี
- ปรับหน้าหัวเว็บ, Dark mode, Profile และการยืนยันก่อนบันทึกลายเซ็น/ข้อมูลสำคัญ ให้เห็นชัดและทำงานสอดคล้องกัน
- เพิ่มหน้า Budget: ผู้ใช้เพิ่มได้หลาย Budget (ชื่อ + วงเงิน), แก้ไข/ลบได้ และบันทึก Create/Update/Delete ใน Audit Log; ขณะนี้ Budget ยังเป็นข้อมูลตั้งต้นของผู้ใช้ ยังไม่หักหรือผูกวงเงินจริงกับคำขอ
- เพิ่มข้อมูล Budget ลงในข้อความ Telegram ของคำขอ

### เอกสารและคู่มือที่เพิ่ม/ปรับ

- สร้างโปสเตอร์ภาพรวมระบบครบทุกบทบาทและทุกสถานะที่ `docs/assets/petty-cash-system-complete-guide.png`
  - เพิ่ม QR สำหรับ Telegram Bot
  - แก้ Flow ยอดเกินวงเงิน: ผู้บริหารอนุมัติแทนหัวหน้า แล้วจึงไปผู้อนุมัติบัญชี
  - แก้กติกายกเลิก: ผู้ขอยกเลิกเองไม่ได้; หากไม่ใช้งาน เจ้าหน้าที่บัญชีเป็นผู้ยกเลิกคำขอ
- สร้างคู่มือผู้ขอแบบมือถือที่หน้าตาอ้างอิง UI ระบบจริงที่ `docs/assets/petty-cash-mobile-user-manual.png`
  - ครบตั้งแต่ Dashboard, สร้างคำขอ, ทุกสถานะ, ส่งกลับ/ไม่อนุมัติ/ยกเลิก, แจ้งเตือน/Telegram, รับเงิน, เคลียร์ และปิดรายการ

### Git ล่าสุด

- โค้ดและเอกสารอยู่บน `main` และ push แล้วถึง commit `fe25c73` (`Match mobile manual to Petty Cash interface`)
- Commit สำคัญของเอกสารในรอบนี้: `cb6e7db`, `1bc78ee`, `dc5f2e6`, `8549103`, `922f356`, `05dfb62`, `fe25c73`

### งานแนะนำสำหรับทำต่อ

1. ระบบติดตามงานค้าง/แจ้งเตือนซ้ำตาม SLA: รออนุมัติ, จ่ายแล้วแต่ไม่ยืนยันรับเงิน, และรอเคลียร์เกินกำหนด
2. ทำหน้าดำเนินการยกเลิกสำหรับเจ้าหน้าที่บัญชีโดยตรง พร้อมเหตุผล, การแจ้งผู้ขอ และ Audit Log
3. รายงาน/Export Excel หรือ PDF ตามช่วงวันที่, BU, แผนก, Budget, สถานะ, ยอดเบิก และยอดใช้จริง
4. หากพร้อมใช้งานจริง ค่อยต่อ Budget กับคำขอและวงเงินคงเหลือ


## ส่งต่องาน — 24 กันยายน 2026

### สถานะปัจจุบัน

- โค้ดบน GitHub branch `main` มีแบบฟอร์มอ้างอิง `petty_cash_form.html` เวอร์ชันล่าสุดแล้ว และสถานะไฟล์สะอาดหลัง commit
- การตรวจสอบวันนี้ผ่านทั้ง `python manage.py check` และชุดทดสอบ `apps.core` จำนวน 10 รายการ ส่วนชุดทดสอบ workflow แบบกว้างเคยผ่าน 53 รายการ

### งานที่ทำเสร็จวันนี้

- ตั้งระบบล้างข้อมูลอัตโนมัติทุก 30 วัน เฉพาะประวัติผู้ดูแลระบบและการแจ้งเตือนในระบบเท่านั้น ไม่ลบคำขอ เอกสาร หรือไฟล์แนบ
- เพิ่มหน้าภาพรวมระบบสำหรับดูอย่างเดียว กรองตามวันที่/BU/สถานะได้ และดูปริมาณคำขอ สถานะ คิวงาน สุขภาพผู้ใช้/การตั้งค่า กิจกรรม และอันดับ BU/ผู้ขอเบิกได้
- หน้า Monitor แสดงทั้งยอดขอเบิกและยอดใช้จริงอย่างชัดเจน: ยอดขอเบิกเป็นยอดก่อนเคลียร์/คืนเงิน ส่วนยอดใช้จริงนับเฉพาะรายการที่บัญชีบันทึกยอดจริงแล้ว อันดับ BU และผู้ขอเบิกแสดงทั้งสองยอด
- เพิ่มการยกเลิกโดยเจ้าหน้าที่บัญชีเฉพาะขั้นตอนเคลียร์: ต้องยืนยันว่าได้รับเงินคืนครบและระบุเหตุผล แล้วเปลี่ยนเป็น `CANCELLED` พร้อมประวัติอนุมัติ Audit Log การแจ้งเตือน และแสดงบน Dashboard อย่างสอดคล้อง
- ปรับแบบพิมพ์ให้ตาม `petty_cash_form.html` มี favicon บนแท็บเบราว์เซอร์ และพิมพ์หัวสีน้ำเงินได้เมื่อเปิดตัวเลือก “พิมพ์พื้นหลัง” ของเบราว์เซอร์ ช่อง `ฝ่าย / Division` แสดงแผนกก่อน BU
- ปรับประสบการณ์ใช้งาน: กันกดซ้ำระหว่างโหลด, Toast แสดง 3 วินาที, ไฟล์แนบมีพรีวิว/ดาวน์โหลด และรายการล่าสุดบน Dashboard จำกัด 5 รายการ

### งาน Telegram / การ Deploy ที่ต้องตามต่อ

- ห้ามใช้ URL เดิม `https://tsc17api.waapps.net/item-code/public/api/telegram/webhook` เพราะตอบ Cloudflare HTTP 502
- Webhook ของระบบใช้เส้นทาง `/telegram/webhook/` เมื่อเปลี่ยน URL สาธารณะ ต้องแก้ `PUBLIC_BASE_URL` และ `DJANGO_ALLOWED_HOSTS` รัน `set_telegram_webhook` จากนั้นทดสอบกด Action จริง 1 ครั้ง และตรวจให้ log มี `POST /telegram/webhook/` ตอบ 200
- Named Cloudflare Tunnel ใช้ทดสอบต่อได้ตราบใดที่ cloudflared และ Django origin ยังทำงาน สำหรับ VPS ต้องใช้โดเมน HTTPS และ reverse proxy/service แบบถาวร

### Commit สำคัญล่าสุด

- `5da8636` บันทึกแบบฟอร์มอ้างอิง Petty Cash เวอร์ชันล่าสุด
- `2196d02` แสดงยอดใช้จริงในหน้าภาพรวมระบบ
- `99b2501` ปรับข้อความอธิบายยอดเงินในหน้าภาพรวมระบบ
- `0e359e5` คืนชื่อหัวข้อ `ฝ่าย / Division` บนแบบพิมพ์
- `bbe8877` เรียงแผนกก่อน BU บนแบบพิมพ์
- `ea40d9f` คงหัวสีน้ำเงินเมื่อสั่งพิมพ์แบบฟอร์ม

> **Handoff อัปเดต: 21 กันยายน 2026 — MVP ที่ใช้งานได้เสร็จแล้ว แต่ห้าม Deploy
> ก่อนทำ Checklist สำหรับ Production และแก้ AD Gateway ด้านล่างให้เรียบร้อย**
> ส่วนเก่าด้านล่างเก็บไว้เป็นประวัติของ Milestone ก่อนหน้า

## เริ่มงานต่อครั้งหน้า

Source code อยู่ที่ `D:\petty-cash`; Git อยู่ GitHub `Thanaphat14-wa/petty-cash`
branch `main` โดย Commit ล่าสุดที่ Push แล้ว ณ เวลาส่งต่องานคือ `614b44d`

### งานที่ทำเสร็จแล้ว

- แบบฟอร์มเบิก, ร่าง/แก้ไข/ลบ, ไฟล์แนบ, ประวัติ Workflow, เลขเอกสาร, หน้าพิมพ์,
  ลายเซ็น, Dashboard, แจ้งเตือนบนเว็บ, Responsive UI, ค้นหา และกรองตาราง/สถานะ
- Role และ Workflow ครบ: ผู้ขอ, หัวหน้างาน, ผู้บริหาร, ผู้จัดการบัญชี,
  เจ้าหน้าที่บัญชี และ Super Admin โดย Super Admin จัดการผู้ใช้และดำเนินการแทนได้
  พร้อมบันทึกผู้ดำเนินการจริงใน Audit Trail
- เส้นทางปกติ: หัวหน้างาน -> ผู้จัดการบัญชี -> เจ้าหน้าที่บัญชี -> ผู้ขอยืนยันรับเงิน
  -> เจ้าหน้าที่บัญชีเคลียร์เอกสาร
- กรณียอดเกิน 5,000 บาท: หัวหน้างาน -> ผู้บริหารที่ผูกกับผู้ขอ -> ผู้จัดการบัญชี
  -> เจ้าหน้าที่บัญชี แล้วจบตามขั้นตอนปกติ
- กรณียอดใช้จริงมากกว่ายอดเบิก: เจ้าหน้าที่บัญชีระบุเหตุผล -> ผู้จัดการบัญชีอนุมัติ
  ส่วนต่าง -> เจ้าหน้าที่บัญชีจ่ายส่วนต่างและปิดรายการ ไม่มีขั้นตอนผู้ขอยืนยันซ้ำ
- Telegram Direct Message มีปุ่มดำเนินการ, มีเหตุผลไม่อนุมัติ, กันการกดปุ่มเก่า/ซ้ำ
  และ Group แจ้งเตือนโดยไม่มีลิงก์หรือปุ่มดำเนินการตามที่ตกลง
- หน้า AD Login และ AD Gateway Client ทำแล้ว; หน้าสร้าง/แก้ไขผู้ใช้มี BU และสถานที่ทำงาน
  ซึ่งเลือกได้เป็นสำนักงานใหญ่หรือกาญจนบุรี

### การตรวจสอบที่ผ่านแล้ว

- `python manage.py check` ผ่าน
- Automated tests ผ่าน 38 tests หลังปรับ Workflow ปัจจุบัน
- Working tree สะอาดทันทีหลัง Commit ล่าสุดก่อนอัปเดตเอกสาร

## AD Gateway — จุดที่ยังติดอยู่

ตัวแปร Environment สำหรับ AD อยู่ใน Web container ครบ แต่พอร์ต Gateway ปฏิเสธ
การเชื่อมต่อจาก Application container จึงต้องแก้ Service/Network ของ Gateway ก่อน
แล้วค่อยทดสอบ AD Login ใหม่ ไม่ควรสุ่มเปลี่ยนรหัสหรือแก้ Logic Login

ฝั่ง AD/Gateway ต้องยืนยันว่า service ทำงานและเปิดพอร์ต, เพิ่ม IP ของ App Host จริงใน
allowlist หากจำเป็น, ทดสอบเข้าถึงพอร์ตจาก App Host และทดสอบด้วย User ที่ Active,
เปิด AD Login และใช้ Username ที่ไม่มี `@`

ด้านความปลอดภัย: `ADAuthen.md` มี Secret ที่ดูเป็นข้อมูลจริง แม้ Git จะ ignore แล้ว
แต่ต้องหมุน Secret ใหม่และลบออกจากเอกสารก่อนขึ้น Production ห้าม Commit หรือวาง Secret
ใน handoff, memory, source code, `.env.example` หรือแชต

## สิ่งที่ต้องทำก่อนนำขึ้นใช้งานจริง

1. ตั้ง Subdomain จริงภายใต้ `.windowasia.com`, HTTPS certificate, Reverse Proxy,
   Gunicorn สำหรับ Production, Volume ถาวรของ Database/media และระบบ Backup
2. ตั้งค่า Environment จริง: `DJANGO_DEBUG=False`, Allowed Hosts, CSRF Trusted Origins,
   Public Base URL, Database และ Secret ทั้งหมด โดยเก็บ `.env` ไว้นอก Git
3. แก้และทดสอบ AD Gateway ให้ผ่านด้วยผู้ใช้จริงก่อนเปิด AD Login
4. ตั้ง Telegram Webhook ด้วย HTTPS URL ถาวร ห้ามใช้ Cloudflare Quick Tunnel ชั่วคราว
5. สร้างและตรวจผู้ใช้จริง: Role, สถานะบัญชี, ลายเซ็น, BU, สถานที่, หัวหน้างาน,
   ผู้บริหาร, ผู้จัดการบัญชี, เจ้าหน้าที่บัญชี และ Telegram ID
6. รัน Migration, เก็บ Static, Django check, Tests และ UAT ครบ: คำขอปกติ, >5,000,
   ไม่อนุมัติ, เว็บ/Telegram, จ่ายเงิน/รับเงิน, เคลียร์ยอดต่ำ/สูง, อนุมัติ/จ่ายส่วนต่าง,
   ไฟล์แนบ และพิมพ์เอกสาร
7. ทดสอบกู้คืน Backup ของ Database/media และทำ Smoke Test หลัง Deploy

## งานแรกที่แนะนำเมื่อเริ่มครั้งถัดไป

ประสานผู้ดูแล Infrastructure เพื่อแก้และยืนยันการเข้าถึง AD Gateway จากนั้นจึงเตรียม
Docker/HTTPS สำหรับ Production และทำ UAT ตาม Checklist

> สถานะ: Foundation เสร็จแล้ว / พร้อมเริ่มขั้น Identity
> อัปเดตล่าสุด: 19 กันยายน 2026

## สรุปโครงการ

Petty Cash เป็น Responsive Web Application ภายในองค์กร ไม่ใช่ Native App ใช้งานผ่าน PC, Notebook และ Mobile Browser และเพิ่มทางลัดบน Home Screen ได้ ระบบรองรับผู้ใช้ประมาณ 10–100 คน ใช้ PostgreSQL และ Login ผ่าน AD Gateway หรือบัญชีภายใน

Workflow ครอบคลุมขอเบิก อนุมัติ จ่ายเงิน ยืนยันรับเงิน เคลียร์เอกสาร บันทึกยอดใช้จริง และเสร็จสิ้น ผู้อนุมัติทำ Action ได้ทั้ง Web และ Telegram โดยต้องใช้ Backend state และ Permission ชุดเดียวกัน

## เอกสารปัจจุบัน

| ไฟล์ | หน้าที่ |
|---|---|
| `PRD.md` | Requirements ฉบับ Draft 0.4 พร้อมเริ่มพัฒนา, Workflow, Status, Role, Telegram, Signature และ Stack |
| `memory.md` | ข้อเท็จจริง Decision Log สมมติฐานและคำถามค้าง |
| `handoff.md` | สถานะและลำดับงานถัดไป |
| `ADAuthen.md` | วิธีเชื่อม AD Gateway ที่ผู้ใช้ให้มา |
| `petty_cash_form.html` | ต้นแบบฟอร์มและหน้าพิมพ์ |

## สิ่งที่อัปเดตในรอบล่าสุด

### ระบบพื้นฐานที่พัฒนาแล้ว (19 กันยายน 2026)

- สร้าง Django Project ใน `D:\petty-cash` พร้อม Custom User Model ก่อน Migration แรก
- เพิ่มข้อมูล User สำหรับ AD, แผนก, สำนักงานใหญ่/สาขา, Supervisor, Telegram User ID และลายเซ็น
- วางหน้า Login และ Dashboard แบบ Responsive ด้วยโทนสีน้ำเงิน ขาว เขียว
- เพิ่ม Docker Compose สำหรับ Django, PostgreSQL และ Redis พร้อม `.env.example`
- เพิ่ม `.gitignore` เพื่อกัน `.env`, media และ `ADAuthen.md` ไม่ให้ถูก Commit
- สร้างและ Apply Migration แรกสำเร็จบน SQLite สำหรับ Development
- รัน `manage.py check` และ automated tests 4 รายการผ่านทั้งหมด
- Development Server กำลังเปิดที่ `http://127.0.0.1:8000/login/`
- ทดสอบ Docker Compose สำเร็จ: Django, PostgreSQL และ Redis ทำงานครบ; Migration, Django checks และ automated tests ผ่านใน container

### ข้อกำหนดและการออกแบบที่ยืนยันแล้ว

- ยืนยันว่าเป็น Web App เท่านั้น รองรับ Mobile Browser และปักหมุดหน้าจอได้
- อ่านและสรุป `ADAuthen.md`
- อ่านและนำข้อมูลจาก `petty_cash_form.html` เข้า PRD
- กำหนด 5 Role หลักและ Executive Role สำรอง
- กำหนด Workflow และชื่อสถานะตามคำอธิบายล่าสุด
- เพิ่ม Approval ผ่าน Web และ Telegram Inline Button
- กำหนดให้ Web/Telegram ใช้ State และ Business Logic ชุดเดียวกัน
- เพิ่ม Telegram notification แบบ User และ Group
- เพิ่ม Web Badge/Notification Center
- เพิ่มการวาด/อัปโหลดลายเซ็นและ Signature Snapshot
- เพิ่มการพิมพ์ Completed Request พร้อมลายเซ็นและวันที่
- เพิ่มจำนวนที่เบิกกับจำนวนที่ใช้จริง และ Audit การแก้ไข
- เพิ่มกฎยกเลิกพร้อมเหตุผล
- กำหนดเลขเอกสาร `BR-YYMMDDNN` ให้ออกเมื่อบัญชีกดจ่าย และให้พิมพ์ได้เฉพาะ `COMPLETED`
- ให้เอกสารแนบตอนขอเป็นทางเลือก สูงสุด 5 ไฟล์ เฉพาะ PNG/JPG/JPEG/PDF และตอนเคลียร์ใช้เอกสารตัวจริง
- หัวหน้าจาก Profile เป็นค่าเริ่มต้นแต่ผู้ขอเปลี่ยนได้ก่อนส่ง; เมื่อถูกปฏิเสธให้สร้างคำขอใหม่
- แยกผู้รับงานบัญชีสำนักงานใหญ่กับสาขา รวม 2 คน
- เพิ่มอนุมัติและจ่ายส่วนต่างเมื่อยอดใช้จริงเกินยอดเบิก
- กำหนด Telegram Group ให้แจ้งทุก Action แต่ปุ่มอนุมัติ/ปฏิเสธอยู่เฉพาะ Direct Message และซิงก์ Web Badge
- กำหนด Budget เป็นข้อความใน MVP และสี UI เป็นน้ำเงิน ขาว เขียว
- ยืนยันว่า Production ใช้ Hostinger Cloud VPS ที่มีอยู่แล้ว
- ปิดคำถาม Workflow รอบล่าสุด: วงเงินผู้บริหารตั้งค่าได้และใช้ `>`, ไม่ตรวจวงเงินซ้ำจากส่วนต่าง, ผู้ขอยืนยันรับเงินส่วนต่างอีกครั้ง และไฟล์จำกัด 10 MB
- กำหนดว่าไม่มีผู้ทำแทนอัตโนมัติเมื่อผู้รับผิดชอบบัญชีลา และ Domain อยู่ภายใต้ `.windowasia.com`
- ยืนยัน `petty_cash_form.html` เป็น Reference, บันทึกยอดจริงรายรายการ และให้เลือก Supervisor ที่มีสิทธิ์ได้ทุกคนยกเว้นตนเอง
- กำหนด Executive เริ่มต้น CEO/CFO/COO/CPO แบบคนใดคนหนึ่งดำเนินการก่อน และเพิ่มได้ภายหลัง
- บังคับตั้งค่าลายเซ็นตอน Login ครั้งแรก; หากส่วนต่างไม่อนุมัติให้ปิดพร้อมเหตุผล; เงินคืนให้บัญชีตรวจโดยไม่ต้องยืนยันซ้ำ
- ยืนยัน Stack แบบ Django Monolith ที่เหมาะกับงานและไม่เพิ่มความซับซ้อนให้ผู้ใช้
- ลดหัวข้อที่ยังไม่จำเป็นใน MVP และย้ายคำถามสำคัญไว้ท้าย PRD

## บทบาทผู้ใช้ปัจจุบัน

1. Requester/Receiver
2. Supervisor Approver
3. Accounting Approver — ระบบเลือกตามสำนักงานใหญ่/สาขา
4. Accountant
5. Super Admin
6. Executive Approver — อยู่หลัง Accounting Approver เมื่อยอดขอเบิกมากกว่าวงเงินที่ตั้งค่าไว้

## ลำดับสถานะปัจจุบัน

```text
DRAFT
  -> PENDING_SUPERVISOR
  -> PENDING_ACCOUNTING_MANAGER
  -> PENDING_EXECUTIVE (เฉพาะเมื่อเข้าเงื่อนไข)
  -> PENDING_PAYMENT
  -> PAID
  -> PENDING_CLEARANCE
       -> COMPLETED (ยอดใช้จริงไม่เกินยอดเบิก)
       -> PENDING_EXTRA_APPROVAL (ยอดใช้จริงเกินยอดเบิก)
          -> PENDING_EXTRA_PAYMENT
          -> PENDING_EXTRA_RECEIPT
          -> COMPLETED
```

เส้นทางทางเลือก: `REJECTED`, `CANCELLED` หากถูกปฏิเสธต้องสร้างคำขอใหม่ ไม่มี `RETURNED`

หลังหัวหน้าอนุมัติ ระบบ Route ผู้อนุมัติบัญชีตามสถานที่: สำนักงานใหญ่ 1 คน และสาขา 1 คน ก่อนเดิน Flow เดิมต่อ

## เทคโนโลยีที่ยืนยันใช้

- Django + Python
- Django Templates + HTMX
- Tailwind CSS
- Vanilla JS/Alpine.js สำหรับ Signature Pad และ Interaction เล็ก ๆ
- PostgreSQL
- Celery + Redis
- Telegram Bot API + Webhook
- Gunicorn + Nginx
- Docker Compose
- Hostinger Cloud VPS สำหรับ Production
- GitHub Private Repository

Workflow หลักและ Stack ได้รับคำตอบเพียงพอสำหรับเริ่มสร้าง Source Code แล้ว โดยคงหลักการทำระบบให้ง่ายและลดขั้นตอนที่เพิ่มภาระผู้ใช้

## ประเด็นความปลอดภัยที่ต้องแก้ก่อนนำขึ้น Git

`ADAuthen.md` มี AD Secret ที่ดูเหมือนค่าจริง ต้องดำเนินการดังนี้ก่อนสร้าง/Push Repository:

1. เปลี่ยน Secret ฝั่ง AD Gateway
2. แทนค่าจริงในเอกสารด้วย Placeholder
3. เก็บ Secret ใหม่ใน Environment/Secret Store เท่านั้น
4. ตรวจว่า Secret ไม่อยู่ใน Git history

ห้ามคัดลอก Secret เดิมไปยัง PRD, Memory, Source Code หรือ `.env.example`

## งานถัดไป

### 1. สรุปคำถามขั้นตอนทำงานรอบล่าสุด

- ปิดคำถามทั้ง 6 ข้อแล้ว ไม่มี Open Question ที่บล็อกการออกแบบ Workflow รอบนี้
- ค่าตัวเลขวงเงินและชื่อ User บัญชีเป็นข้อมูลตั้งค่าก่อน UAT/Production
- รายละเอียด Hostinger VPS และ Subdomain ภายใต้ `.windowasia.com` ตรวจตอน Deploy

### 2. หลังยืนยันคำตอบเรื่องขั้นตอนทำงาน

- Finalize Permission Matrix
- Finalize State Transition Table และ Guard ของแต่ละ Action
- กำหนด Notification Matrix: Event × Recipient × Channel
- กำหนด Field/Validation จากฟอร์ม
- กำหนด Print layout และ Signature mapping

### 3. ตรวจโครงสร้างพื้นฐาน

- Hostinger Cloud VPS มีอยู่แล้ว และ Domain อยู่ภายใต้ `.windowasia.com`; ตรวจ OS/สเปกและทรัพยากรคงเหลือตอน Deploy
- App Server ติดต่อ AD Gateway ได้หรือไม่
- Telegram ส่ง Webhook เข้า Server ได้หรือไม่ หรือจำเป็นต้องใช้ Long Polling
- Domain, HTTPS certificate และ Reverse Proxy
- Private Media storage และ Backup

### 4. ขั้นถัดไป: ตัวตนผู้ใช้และการตั้งค่าลายเซ็น

- ทำหน้า Signature Onboarding ที่บังคับหลัง Login ครั้งแรก
- เพิ่มการวาดและอัปโหลดลายเซ็น พร้อม Private Media access
- เพิ่ม User/Role/Group setup สำหรับ Requester, Supervisor, Accounting Approver, Accountant, Executive และ Super Admin
- ทำ Local Login ให้สมบูรณ์ แล้วเพิ่ม AD Authentication Backend ในขั้นถัดไป

## หมุดหมายงานที่เสนอ

1. Foundation — Git, Docker, Django, PostgreSQL และ UI shell — **เสร็จแล้ว และ Docker Compose ผ่านการทดสอบ**
2. Identity — Custom User, Role, Department, Local Login และ AD Login — **กำลังทำต่อเป็นขั้นถัดไป**
3. Request — Form, Draft, Submit, Items และ Amounts
4. Workflow — Status machine, Permission, Approval และ Audit Trail
5. Telegram — Mapping, Notification, Button Action และ Retry
6. Payment — Pay, Receive และ Clearance
7. Documents — Evidence, Signature และ Print/PDF
8. Admin/Reporting — Dashboard, Search, Badge และ Export พื้นฐาน
9. Hardening — Security, Backup/Restore, UAT และ Deployment

## เกณฑ์ความพร้อมก่อนเริ่มเขียนโค้ด

- Role และ Approval Matrix ผ่านการยืนยัน
- Workflow, Cancel, Reject และ Amount Difference มีกฎชัดเจน
- Telegram Group/Direct และ Web Badge มีกฎชัดเจน
- Form fields และ Print layout ได้รับการยืนยัน
- AD Secret ถูกเปลี่ยนและนำออกจากเอกสารที่จะ Commit
- Production network รองรับ AD และ Telegram ตามวิธีที่เลือก
- Stack ได้รับการยืนยัน และ Implementation รักษาแนวทาง Django Monolith ที่เรียบง่าย

## บันทึกส่งต่องานล่าสุด — 19 กันยายน 2026

### ระบบที่ใช้งานได้แล้ว

- Docker Compose ขึ้นแล้ว; Django/PostgreSQL/Redis ทำงาน และ automated tests ผ่าน 18 tests
- Local login, User/Role management, Profile/Signature, AD setting UI, Dashboard, web notification bell และ UI confirmation/toast
- คำขอเบิก: draft/create/edit/delete, line items, Supervisor override, HQ/กาญจนบุรี, BU/Department/Budget/Purpose และ optional attachments
- Approval/Payment/Clearance ครบ: Supervisor → Accounting Manager → Accountant payment → Requester receipt → Accountant completes with actual total
- รายการ completed มี document number `BR-YYMMDDNN`, print page, signatures, BU และ requested/actual/difference summary
- Attachment download ใช้ permission ตามรายการ; requesters, ผู้เกี่ยวข้อง และ Super Admin เปิดได้
- Super Admin/Django superuser ได้สิทธิ์ดูรายการทั้งหมดและ override Action ได้ทุกขั้นตอน โดยบันทึก actor จริงลง Approval Record

### จุดเริ่มงานครั้งถัดไป

เริ่มที่ Telegram integration: เพิ่มส่วนผูก Telegram User ID ในหน้า Admin มีอยู่แล้ว; ต้องทำ Bot configuration, outbound notification, webhook และ callback action โดย reuse view/business rules ปัจจุบัน ไม่สร้าง state machine แยก.

### ข้อควรระวัง

- `ADAuthen.md` ยังต้องตรวจและลบ/แทน secret ที่อาจเป็นของจริงก่อน commit หรือ push ไป remote
- เครื่องปัจจุบันเรียกคำสั่ง `git` ไม่ได้จาก PATH และไม่พบ Git ในตำแหน่งมาตรฐานที่ตรวจสอบ จึงต้องติดตั้ง Git หรือระบุที่อยู่ `git.exe` ก่อนดำเนินการ push

## ข้อความเริ่มงานสำหรับครั้งถัดไป

> อ่าน `memory.md`, `PRD.md`, `handoff.md`, `ADAuthen.md` และ `petty_cash_form.html` แล้วยืนยันตารางผู้อนุมัติ ตารางสิทธิ์ เงื่อนไขเปลี่ยนสถานะ ตารางแจ้งเตือน และการตรวจข้อมูลแต่ละช่องตามข้อกำหนดล่าสุด โดยเก็บรายละเอียด Hostinger VPS และโดเมนย่อยไว้ตรวจตอนนำระบบขึ้นใช้งาน
## ส่งต่องานล่าสุด — 22 กันยายน 2026

### สถานะปัจจุบัน

- โค้ดล่าสุดอยู่บน GitHub branch `main` ที่ commit `b4aab47`
- Django check ผ่าน และ automated tests ผ่าน 43 รายการ
- ระบบพร้อมสำหรับการทดสอบ UAT เต็มระบบในวันถัดไป

### สิ่งที่ทำเสร็จในรอบนี้

- ปรับ Dashboard, หน้าผู้ใช้, ตาราง Audit Log, การค้นหา/กรอง/แบ่งหน้า และเก็บ Last login
- เพิ่มการยืนยันก่อนเปลี่ยนแปลงสำคัญ และบันทึก Audit Log สำหรับ Login, ตั้งค่าระบบ, ทดสอบระบบ และ Action ใน Workflow
- ปรับ AD Login: ปิด AD แล้วยังใช้ Local Login ได้ และรหัสผ่านผิดไม่แสดงเป็น Gateway error
- เพิ่มปุ่มทดสอบ Database, AD Gateway และ Telegram Bot ในศูนย์ควบคุมผู้ดูแล
- เพิ่มโหมดปรับปรุงระบบในหน้าตั้งค่า พร้อมทางเข้าของผู้ดูแลเพื่อเปิดระบบกลับได้
- กรณียอดใช้จริงเกินยอดขอเบิก บังคับอัปโหลดเอกสาร PDF/JPG/PNG และรองรับเพิ่ม/ลบหลายไฟล์ก่อนยืนยัน
- เพิ่ม Light/Dark mode ที่จำค่าใน Browser และปรับดีไซน์ส่วนหัว

### เริ่มงานพรุ่งนี้

1. เปิด `UAT_CHECKLIST.md` และทดสอบตามรายการด้วยบัญชีแยกตามสิทธิ์
2. เก็บเลขคำขอ เวลา ผู้ทดสอบ และข้อความผิดพลาดของทุกกรณีที่พบ
3. ให้ความสำคัญกับ AD จริง, Telegram จริง, การกำหนดสิทธิ์ข้ามบทบาท, ไฟล์แนบ และ Maintenance mode
4. หลัง UAT ยืนยันค่า Production: AD Gateway, Telegram, Domain/HTTPS, Backup และ Firewall

## ส่งต่องานล่าสุด — 23 กันยายน 2026

### สรุป UAT วันนี้

- Workflow หลัก, ยอดเกิน, ไฟล์แนบ/พรีวิว/ดาวน์โหลด, เอกสารพิมพ์, Dashboard และสิทธิ์ทดสอบผ่านในภาพรวม
- ปรับการเชื่อมโยงวงเงินผู้บริหารให้ใช้ System Settings ค่าเดียวทุกหน้าและทุก validation แล้ว
- เพิ่ม Loading Overlay กันกดซ้ำ, Toast 3 วินาที และจัดการกรณี Web ค้างหลัง Telegram ทำ Action เพื่อไม่ให้เห็น 404
- โค้ดล่าสุดบน `main`: `9417404`; tests ล่าสุดผ่าน 49 รายการ และ Django check ผ่าน

### Telegram: เริ่มจากตรงนี้พรุ่งนี้

1. Quick Tunnel ปัจจุบันรับ Webhook ได้ HTTP 200 แต่ไม่ถาวร; ถ้า URL เปลี่ยนต้องแก้ `PUBLIC_BASE_URL` และ `DJANGO_ALLOWED_HOSTS` แล้วรัน `set_telegram_webhook`
2. URL เก่า `tsc17api.waapps.net/item-code/public/api/telegram/webhook` ใช้ไม่ได้ในตอนตรวจวันนี้ (HTTP 502) ห้ามสลับไปใช้
3. ทดสอบ callback จริงกับคำขอใหม่ทุกขั้น และดู `docker compose logs --tail 100 web` ว่ามี `POST /telegram/webhook/ ... 200`
4. ก่อน Production ให้ใช้ Named Cloudflare Tunnel/โดเมนถาวร และกำหนด Telegram User ID ไม่ซ้ำสำหรับผู้ใช้แต่ละคน

## ส่งต่องานล่าสุด — 28 กันยายน 2026

### งานที่ทำเสร็จ

- เพิ่ม CIAM toggle และหน้า System Overview แสดง CIAM พร้อม Web Health (CPU/Memory ของ web container และ Database health)
- System Overview เปลี่ยนตัวกรองจาก BU เป็นผู้ขอรายคน; dark-mode select ใช้พื้นเข้มและข้อความชัด
- System Settings มี “เพิ่ม Bot” ต่อท้าย Telegram: modal QR, โลโก้ Telegram และ deep link `@WINDOWASIA_PETTYCASH_BOT`
- ปรับปุ่มย้อนกลับให้ข้าม history ซ้ำของ route เดียวกัน รวม filter/search/pagination; ยังต้องทดลองใช้งานจริงต่อเนื่องก่อน UAT
- ปรับ contrast ของชื่อสถานะบน Dashboard ให้เข้มขึ้น

### ผลตรวจล่าสุด

- Django check ผ่าน, migration ไม่มีการเปลี่ยนแปลงค้าง
- Automated tests ผ่าน 68 รายการ: Accounts 24, Core 16, Claims 18, Telegram workflow 10
- Claims tests ที่แนบไฟล์ต้องรันด้วยสิทธิ์เขียน `media` ของเครื่อง; ผ่านแล้ว เป็นข้อจำกัด sandbox ไม่ใช่ปัญหาระบบ

### จุดเริ่มงานครั้งถัดไป

1. ทดสอบ UAT ใน browser โดยเน้น navigation/back หลัง filter และการเปิด Telegram QR/modal
2. หาก partial navigation ยังมีอาการ history ไม่ตรงตามที่ต้องการ ให้พิจารณายกเลิก pilot แล้วกลับสู่ full navigation ที่เสถียร
3. ก่อน deploy ให้ทำ Named Cloudflare Tunnel/โดเมนถาวร, HTTPS, backup/restore และตรวจ AD/Telegram ด้วยบัญชีจริง
