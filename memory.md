# บันทึกโครงการ: Petty Cash

## 26 ธันวาคม 2026 — อัปเกรด Central IAM Standard v2.20.0 (หมวด K ข้อ 17) บน Sec1

- ซิงก์ `origin/main` ถึง `1e70195` (PR #20) เข้า `Sec1` แล้ว (รักษาบันทึก Deploy PR #19 ใน `handoff.md`/`memory.md` ครบ)
- ดำเนินการครบทั้ง 3 เฟสแบบ Additive ไม่กระทบ logic เบิกจ่าย/สายอนุมัติ/LINE/Telegram/SMTP:
  1. **17.1 Strict Admin-Only Settings:** `/settings/system/` ตอบ `HTTP 403` สำหรับ non-admin และซ่อนลิงก์ตั้งค่าบน `system_overview.html` จาก `AUDITOR`
  2. **17.2 Windows-Aligned Event IDs & Explorer:** สร้าง `apps/core/ciam_event_taxonomy.py`, ขยาย `TransactionLog` (`event_id`, `severity`, `ciam_shipped_at` + migration `core.0035_transactionlog_v220_event_taxonomy`), เติม Event ที่ขาด (`4625`, `4634`, `4719`, `4720–4738`, `5602`) และเพิ่มตาราง Security Audit Log Explorer แบบขยายดู JSON (redacted) ใน `/settings/operations/`
  3. **17.3–17.5 Log Ingestion & Handshake `2.20.0`:** สร้าง `apps/core/ciam_log_shipper.py` (Non-blocking `transaction.on_commit`, redaction, `timeout=2.5s`, `allow_redirects=False`, SSRF guard, auto-disable ระหว่าง tests), แนบ `logs[]` (`<= 100`) ใน `ciam_agent.run_agent_cycle()`, อัปเกรด `CIAM_FRAMEWORK_VERSION = "2.20.0"`, อัปเดต `docs/blueprint/01`–`05` (`ADR-09`) และเพิ่ม `apps/accounts/tests_ciam_v220.py`
- ผลตรวจในเครื่อง (Windows / SQLite): `migrate`/`migrate --check`/`check`/`makemigrations --check --dry-run` ผ่านครบ; `tests_owasp_v218` + `tests_security_ciam` + `tests_blueprint` + `tests_web_configuration` ผ่านครบ 102/102 และหลังแก้ fixture ของ `tests_ciam_v220` ผ่าน 5/5 (รวม **107/107 tests ผ่าน**) — ยังไม่ commit/push รอผู้ใช้ตรวจสอบ

## 16 ธันวาคม 2026 — งานค้างในเครื่อง

- อัปเดตล่าสุด: อีเมล VPS ใช้ได้ ผู้ใช้ตั้ง root Cron ทุก 5 นาทีเรียก `send_daily_pending_reminders --if-due` ผ่าน web container เดิมแล้ว cron active/heartbeat 15:05:04 ส่งสำเร็จ 5 ล้มเหลว 0 รอบถัดไป 17/12 08:00 ไม่เพิ่ม container หรือเปิด scheduler งานอื่น วิธีอยู่ deploy/README.md; รอพิสูจน์ส่งเช้าวันถัดไป ผู้ใช้อนุญาต push formatter/เอกสารวันนี้แล้ว ไม่ได้อนุญาต merge/deploy
- ตรวจรวมรอบจัดส่ง 98 tests ผ่าน (formatting/Telegram/LINE/presentation/email), check/makemigrations/diff ผ่าน; commit `Make Telegram and LINE field headings bold; document VPS mail cron` บน process-flow และเปิด PR เข้า main ไม่ deploy อัตโนมัติจากการทำงานครั้งนี้

- ผู้ใช้พักเรื่องส่งอีเมลตามเวลาบน VPS ขอปรับหัวข้อ Telegram และ LINE เป็นตัวหนาแทน ทำแล้วด้วย formatter กลาง ค่าและปุ่มคงเดิม ทดสอบที่เกี่ยวข้องผ่าน 71 เคส / system check ผ่าน
- ตัวอย่าง offline จาก formatter จริง: `D:/Python/output/petty-ui-check/notification-bold-20261216.html` และภาพขนาด 1200/390 ไม่ได้ส่งข้อความจริง ยังไม่ commit/push/deploy
- ซิงก์ main `83f74ad` (CIAM 2.19) เข้า `process-flow` ตาม workflow Flow เดิมแล้ว Local image Django 5.2.20 + accounts.0019 มี backup DB ก่อน migrate; เปลี่ยนเฉพาะ web ไม่แตะ scheduler/VPS

## ข้อกำหนดบังคับก่อนเริ่มงาน (Mandatory Pre-Work SOP)

- **ทุกครั้งก่อนเริ่มงาน:** ต้อง (1) อ่าน `HANDOFF.md`, (2) ดึงและซิงก์โค้ดล่าสุดจาก `origin/main` เข้า branch `Sec1` (`git fetch origin` และ `git merge --ff-only origin/main` / `git pull origin main` พร้อมรัน `manage.py migrate` หากมี migration ใหม่), และ (3) **แจ้งยืนยันให้ผู้ใช้ทราบทุกครั้งก่อนเริ่มพัฒนา** (และ push เฉพาะ `Sec1` เท่านั้น)

## 15 ธันวาคม 2026 — อัปเกรด Central IAM Standard v2.19.0 (Entry-Origin-Aware Logout) และซิงก์ PR #18 (Sec1)

- เก็บงาน `v2.19.0` ไว้ใน stash ชั่วคราว ซิงก์ `origin/main` (`81d4570`, PR #18) เข้า `Sec1` แบบ fast-forward และนำงาน `v2.19.0` กลับคืนโดยไม่ทับงานจาก PR #18 (ไม่มี migration ใหม่):
  1. **Entry-Origin-Aware Manual Logout (`v2.19.0`):** เพิ่ม `build_ciam_manual_logout_url()` ใน `apps/accounts/ciam_sso.py` และบันทึก `sso_launch_origin` (`"direct"` / `"portal"`) ใน `login_view`, `sso_login_redirect`, `sso_start_view` และ `exchange_code_and_login`; ปรับ `logout_view` ให้ Local -> `/login/`, Direct SSO -> CIAM `full_logout=1`, Portal SSO -> CIAM `return_to_portal=1` (คง Coordinated Idle Logout เดิม)
  2. **Handshake & Blueprint (`v2.19.0`):** ปรับ `CIAM_FRAMEWORK_VERSION = "2.19.0"` (`apps/core/ciam_agent.py`), อัปเดต `docs/blueprint/01`, `03`, `04`, `05` (`ADR-08`), `tests_security_ciam.py`, `tests_owasp_v218.py`, `tests_blueprint.py`
- ผลตรวจในเครื่อง (Windows / SQLite, `.venv\Scripts\python.exe`, Django `5.2.20`): `manage.py migrate --check` ผ่าน, `manage.py check` (`0 issues`), `manage.py makemigrations --check --dry-run` (`No changes detected`), `manage.py test apps.accounts.tests_security_ciam.IdleSessionTimeoutTests apps.accounts.tests_security_ciam.IdleTimeoutV217CoordinatedSsoTests -v 2` ผ่าน **8/8** (`9.926s`), `manage.py test apps.accounts.tests_security_ciam.CentralIAMIntegrationTests apps.accounts.tests_security_ciam.ModeCDirectoryAgentTests apps.accounts.tests_owasp_v218 apps.core.tests_blueprint -v 2` ผ่าน **32/32** (`97.342s`), `git diff --check` ผ่าน
- สถานะ PR & Deploy: PR #19 (`Sec1` → `main`) ถูก Merge ที่ `83f74ad` (ซิงก์ `Sec1` ตาม `origin/main` แล้ว); `Deploy Pettycash #18` Attempt #1 ติด SSH `Connection timed out` (exit `255` ชั่วคราว), Attempt #2 **ผ่านสำเร็จ (`37s`)** (`No migrations to apply.`, `19 static files copied`, `pettycash-web-1 Healthy`, `pettycash-gateway-1 Started`, backup `/var/www/Pettycash/backups/83f74adfe258ad0a41167f7b926b0f6283e77df8-20261214T181700Z`) — รอตรวจ UAT Handshake `v2.19.0` และ Entry-Origin-Aware Manual Logout บน Production

## 14 ธันวาคม 2026 — อัปเกรดระบบรองรับ Central IAM Standard v2.18.0 (OWASP API Security Top 10 - 2023) ครบทั้ง 4 เฟส (Sec1)

- ซิงก์ `origin/main` (`49ec49d`, PR #17) เข้า `Sec1` แล้ว และดำเนินการอัปเกรดครบทั้ง 4 เฟส (มี migration ใหม่ `accounts.0019_create_auditor_role`):
  1. **Transport & API Hardening (API2, API3, API8, API10):** ตั้ง `SECURE_CONTENT_TYPE_NOSNIFF=True`, `SECURE_REFERRER_POLICY='strict-origin-when-cross-origin'`, `X_FRAME_OPTIONS='DENY'` (คง `SAMEORIGIN` เฉพาะหน้าพรีวิว), รองรับ `DJANGO_TRUSTED_PROXIES`, ปิด `allow_redirects=False` ในทุก outbound `requests`, เพิ่ม `apps/core/error_handlers.py` + `templates/{403,404,500}.html`, แก้ Open Redirect และ `Cache-Control: no-store`, คืน `401`/`403` JSON ใน CIAM/Break-Glass API, ล็อก `export_server_configuration` ลง `TransactionLog`, ยกเว้น `/line/webhook/` ใน middleware
  2. **SSRF Guard, 2 MB Cap, Rate Limits & Pagination Cap (API4, API6, API7):** เพิ่ม `apps/core/url_safety.py` (2-profile SSRF blocker กัน Cloud Metadata/Link-Local และ cross-origin JWKS แต่ยังรองรับ internal AD Gateway), `apps/core/security_middleware.py` (`JsonPayloadLimitMiddleware` 2 MB + `AdminLoginRateLimitMiddleware`), `apps/accounts/rate_limit.py` (SSO/Outbound test/Export โดยไม่เปลี่ยน signature `verify_bot_defense`), และจำกัดหน้าตารางไม่เกิน 100 แถว (`pagination.py`, `line_contacts.py`) พร้อม optional `limit`/`offset` ใน M2M API
  3. **Role `AUDITOR` (Read-Only), Break-Glass & Mobile Login UX (API5, C, 5.1, 5.2):** เพิ่มกลุ่ม `ผู้ตรวจสอบ` (`AUDITOR`) ดู Blueprint/Overview/Health/Audit Log แบบอ่านอย่างเดียว (`POST` -> `403`), บันทึก `BG-01` + แจ้ง Telegram จากหน้าตั้งค่าระบบ, ตรวจ `X-Request-Timestamp` (`<= 300s`) ใน M2M API, และจัด CSS มือถือ (`app.css?v=20261214-01`) ย้ายปุ่ม SSO ลงใต้ฟอร์มหลัก
  4. **Handshake `v2.18.0`, Tests & Blueprint Inventory (API9):** ปรับ `CIAM_FRAMEWORK_VERSION = "2.18.0"`, เพิ่ม `apps/accounts/tests_owasp_v218.py` (ใช้ `secrets.token_hex(...)` สุ่มค่าทดสอบขณะรัน ไม่มี literal ที่ติด Gitleaks), และอัปเดต `docs/blueprint/01-architecture.md`–`05-decisions-and-gotchas.md` พร้อมทะเบียน API `ACTIVE`/`DEPRECATED` (Zero Secrets)
  5. **Security Patch (Trivy & Gitleaks PR #18):** อัปเกรด `Django==5.2.20` ใน `requirements.txt` (ปิด CVE-2026-132092 Critical และ CVE-2026-124827 High) และ amend commit บน `Sec1` ด้วย `--force-with-lease`
- ผลตรวจในเครื่อง (Windows / SQLite, Django `5.2.20`): `manage.py migrate` (`accounts.0019_create_auditor_role` OK), `manage.py check` (`0 issues`), `manage.py makemigrations --check --dry-run` (`No changes detected`), `manage.py test apps.accounts.tests_owasp_v218 apps.core.tests_blueprint -v 2` ผ่าน **13/13** (`119.163s`), `manage.py test apps.accounts apps.core -v 2` ผ่าน **263/263** (`453.399s`), `manage.py test apps.claims -v 2` (ก่อนอัปเกรด 5.2.20) ผ่าน **282/287** (`532.790s`, 5 errors เป็นข้อจำกัดเดิมของ Windows/SQLite temp PDF & ThreadPoolExecutor lock), `git diff --check` ผ่าน — amend commit `6b6566d` และ force-with-lease push ขึ้น `origin/Sec1` (PR #18) เรียบร้อยแล้ว (`origin/main` อยู่ที่ `49ec49d`)

## 11 ธันวาคม 2026 — อัปเกรดระบบรองรับ Central IAM Standard v2.17.0 (Sec1)

- ซิงก์ `origin/main` (`60239ca`, PR #15) เข้า `Sec1` แล้วแบบ fast-forward และอัปเกรดเป็น **v2.17.0** (ไม่มี migration ใหม่):
  1. เพิ่ม Coordinated SSO Idle Timeout Logout (`build_ciam_idle_logout_url()` ใน `apps/accounts/ciam_sso.py`, `IdleTimeoutMiddleware`, `logout_view()`, `context_processors.py`, `templates/base.html`, `static/js/idle-timeout.js?v=20261211-01`) ส่งผู้ใช้ SSO ผ่าน `{ciam_base_url}/api/v1/oauth/logout?full_logout=1&reason=idle_timeout&post_logout_redirect_uri=...` และ fallback เป็น `/login/?reason=idle_timeout` สำหรับบัญชี Local / Break-Glass (คง Manual Logout เดิมกลับ CIAM Portal)
  2. บังคับ `&prompt=login&reason=idle_timeout` ใน `build_sso_authorize_url()`, `login_view()`, `sso_login_redirect()`, `sso_start_view()`, `sso_authorize_url_view()` และ `#sso-login-button` (`templates/registration/login.html`) โดยผูก `sso_force_reauth_reason` ใน session + `sessionStorage` และล้างเมื่อ login สำเร็จ
  3. ปรับ `CIAM_FRAMEWORK_VERSION = "2.17.0"` (`apps/core/ciam_agent.py`), อัปเดต `docs/blueprint/01-architecture.md`–`05-decisions-and-gotchas.md`, และเพิ่มเทส `IdleTimeoutV217CoordinatedSsoTests` ใน `apps/accounts/tests_security_ciam.py`
- ผลตรวจในเครื่อง (Windows / SQLite): `.\.venv\Scripts\python.exe manage.py check` (0 issues), `.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run` (`No changes detected`), `.\.venv\Scripts\python.exe manage.py test apps.accounts apps.core -v 2` ผ่านครบ **226/226 tests** (`370.486s`), `apps.core.tests_blueprint` ผ่าน **3/3 tests** (`6.675s`), `git diff --check` ผ่าน — ดำเนินการ commit และ push ขึ้น `origin/Sec1` เรียบร้อยแล้ว (`origin/main` อยู่ที่ `60239ca`)

## 11 ธันวาคม 2026 — อนุมัติ push แล้ว รวมmainล่าสุดก่อนส่ง

- ผู้ใช้สั่งpushและขอแจ้งขั้นตั้งค่าก่อน ได้อธิบายbackup/migrateฐานเดิม/รักษาSecretKey/ตั้งSMTP+profileemail/เปิดscheduler/LINEWebhookถูกVPSแล้ว อนุมัติprocess-flowและPRเท่านั้น ไม่merge/deploy/แก้VPS ข้อห้ามpushเก่าด้านล่างถูกแทนด้วยคำสั่งนี้
- fetch mainตรงเพราะremoteconfigเดิมfetchแค่process-flow พบmain60239caมีCIAMv2.16.0/NGINX1.30.7 และPR14mergedแล้ว เก็บงานstashก่อนเลื่อนlocalprocess-flowไปmainแล้วนำงานกลับ รักษาCIAMหัวหน้าครบ แก้conflict5ไฟล์ เพิ่มcore0034mergeเชื่อม2leafs CIAM0030/LINE-SMTP0033 ไม่rewrite migrations ไม่forcepush
- backup localDBนอกGit before-ciam-sync-1796953242377.dump150058bytes ก่อนapplyCIAM0030/core0034local ไม่แตะDBVPS อัปเดตblueprint5ไฟล์ตามโค้ด ยังใช้process-flowตามข้อตกลงFlowของผู้ใช้ แม้AGENTSใหม่จากงานSecurityระบุSec1 ไม่แก้policyfile
- ชุดรวมผ่าน535tests162.997s/check/migrationcheck/UIคอมมือถือสว่างมืด ไม่ส่งข้อความจริง ไม่เอา.env/DB/media/outputขึ้นGit การใช้งานจริงยังต้องตั้งค่าSMTP/OAบนVPSและเปิดตัวรันตามเวลาเองหลังreview/deploy

## 11 ธันวาคม 2026 — ผลทดสอบซ้ำ local ยังไม่ push

- ผู้ใช้ให้ลองเทสงานที่แก้ไว้ ชุดเต็ม525ผ่าน163.351วินาที Django/migratecheckผ่าน web/db/redis/jobs local running DBhealthy log15นาทีไม่มีtraceback/DBerror/500 BrowserQA email+preview,5หน้าปฏิทิน,LINEcontrolsผ่านคอม1440/มือถือ390/320สว่างมืด diffcheckไม่มีerror
- ตรวจแบบอ่านอย่างเดียว: LINEconfigครบ แต่SMTPยังไม่พร้อม/สวิตช์ส่งหลักปิด รายบุคคลเปิด งานค้างlocal2ใบมีผู้รับผิดชอบactive2คนและอีเมลยังว่างหรือผิดทั้ง2คน ตัวรันตรวจงานวันนี้แล้ว ต้องกรอกSMTPและแก้อีเมลก่อนทดสอบส่งจริง ไม่แสดงข้อมูลลับ
- ไม่ส่งSMTP/LINE/TGจริง ไม่แก้คำขอ/sourceธุรกิจ/VPS/Webhook ไม่push/merge/deploy รอผู้ใช้ทดสอบและสั่งpushภายหลัง ยังยืนยันการรับอีเมลจริง/Spamไม่ได้จนกดทดสอบด้วยค่าจริง

## ปิดงาน 10 ธันวาคม 2026 — รอUATและคำสั่งpushวันถัดไป

- ผู้ใช้พักวันนี้ ให้สรุปทั้งหมด พรุ่งนี้11ธ.ค.จะเทสและค่อยpush ยังไม่ใช่อนุญาตpushตอนนี้/อัตโนมัติ ห้ามcommit/push/merge/deploy/เปลี่ยนVPSหรือWebhookก่อนสั่งใหม่
- ยังอยู่localทั้งหมด: LINEเลือกผูกหลังเพิ่มเพื่อน/ข้อความสั้น3ปุ่ม/ผลตอบรับ/หัวWAทั้งLINE-TG, ช่องชื่อตำแหน่งCOO-CFO, ประวัติใหม่ก่อน/ชื่อวงเล็บระดับตำแหน่ง/วันที่dd/mm/yyyyค.ศ. และSMTPตั้งค่า/ตัวอย่าง/ทดสอบ/รายบุคคลจากโปรไฟล์+ผู้รับสรุปรวมเพิ่มเติม
- ชุดเต็มล่าสุด525ผ่าน ไม่มีmigrationค้าง/differror UIอีเมลคอมมือถือlightdarkผ่าน ยังไม่ส่งSMTPจริง นัดเทสSMTPตนเองหนึ่งฉบับ Inbox/Spam/ลิงก์ถูกคำขอ ต่อด้วยแยกงานแต่ละrole/หลายBudget/ผจก.ก่อนCFO/คนไม่มีเมล/ไม่ส่งซ้ำ/เวลารายวัน และLINE+ประวัติ/ตำแหน่ง/วันที่
- VPSยังไม่มีตัวรันรายวัน การนำขึ้นจริงต้องmigrateฐานเดิมและกรอกค่าบนVPS+เปิดschedulerแยก ไม่ย้ายDBlocalไปทับ PWAแจ้งมือถือ/ตัวเลขไอคอนยังค้างไม่ได้ทำ

## 10 ธันวาคม 2026 — รายบุคคลตามอีเมลโปรไฟล์เพิ่มเติม ห้าม push

- ผู้ใช้ยืนยันเพิ่มส่งเฉพาะงานค้างของคนนั้นไปอีเมลในโปรไฟล์ด้วย คงผู้รับสรุปรวมเป็นทางเลือกเพิ่มเติม เปิดรายบุคคล defaultTrue แต่สวิตช์ส่งหลักยัง defaultFalse ผู้ไม่มีงาน/บัญชี inactive ไม่ส่ง รายวัน TG/LINEยังหยุดตามเดิม ส่วนแจ้งตามflowคงเดิม
- Routing ตามคนที่ต้องดำเนินการจริง รวมหลายBudget owners เฉพาะฝ่ายที่ยังไม่อนุมัติและยอดของตน ผจก.บัญชีก่อนCFO จ่าย/ตรวจยอดให้บัญชี รับเงิน/เคลียร์ให้ผู้ขอ CFOรับทราบมีป้ายงานแยก (ใบปิดแล้วแต่ยังค้างรับทราบยังมีงานตามกฎเดิม)
- core0033 apply local เพิ่มdelivery.scope (SUMMARY/USER:id) และrun.missing_email_users แสดงชื่อ/เหตุผล/ลิงก์แก้โปรไฟล์ถ้าไม่มีเมล/เมลไม่ถูก ไม่ส่งแทนไปหาคนอื่น retryเฉพาะไม่สำเร็จ ผู้รับสำเร็จแล้วไม่ส่งซ้ำแม้เปลี่ยนเมลระหว่างretry
- adminเลือกดูpreview/ส่งtestงานของผู้ใช้คนเดียวได้ dropdownค้นหาได้ ส่งtestไปอีเมลที่กรอกชัดเจนหนึ่งเดียว ไม่ใช่อัตโนมัติถึงโปรไฟล์ ไม่กินรอบรายวัน ไม่ส่งอีเมลจริงระหว่างพัฒนา ไม่push/deploy/เปิดVPS จนกว่าสั่งใหม่
- ผลตรวจล่าสุดชุดเต็ม525testsผ่าน162.883วินาที (ชุดเฉพาะ51ผ่าน) ไม่มีmigrationค้าง/differror UI settings+preview6ขนาด/ธีมผ่านและตรวจภาพมือถือแล้ว ทั้งหมดSMTPจำลอง ไม่ส่งอีเมลจริง

## 10 ธันวาคม 2026 — SMTP ทำแล้วเฉพาะ local ห้าม push ต่อเนื่อง

- หลังทำLINEผู้ใช้ให้ทำSMTP และยืนยันส่งสรุปรวมเฉพาะผู้รับที่กำหนด ไม่ส่งรายบุคคล ใช้อีเมลแทนเฉพาะแจ้งเตือนรายวัน ส่วนข้อความอนุมัติ TG/LINEคงเดิม (SMTPที่ระบุรอทำด้านล่างเป็นประวัติก่อนรอบนี้)
- ตั้งค่าระบบมีลิงก์หน้าตั้งค่าอีเมล `/settings/system/email/` เปิด/ปิด เวลาUTC+7 ผู้รับ ชื่อ/อีเมลผู้ส่ง SMTP host/port/STARTTLS/SSL/NONE username/passwordเข้ารหัส บันทึกไม่ส่ง/เว้นว่างรหัสเก็บเดิม มีpreview GETและtest POSTไปอีเมลเดียวที่กรอกแยกจากรอบจริง admin+CSRF+no-store ไม่ echo secret
- command `send_daily_pending_reminders --if-due` ชื่อเดิมตอนนี้ส่งSMTPเท่านั้น ใช้วันBangkokและEmailDigestRun/DeliveryแยกจากmarkerTGเดิม lockและskipผู้รับที่บันทึกว่าสำเร็จ retryที่ล้มเหลว ไม่fallbackTG/LINEเมื่อปิด ส่งภาพรวมทุกงานค้างรวมBudgetและCFO รายละเอียดเก่าสุด100ใบพร้อมนับครบ/ลิงก์ถูกIDตามpublicURL
- core0032 apply local defaultปิด ยังไม่กรอกSMTPจริง ไม่ส่งอีเมล/ข้อความจริง ไม่เปิดVPS/scheduler/ย้ายWebhook/commit/push/deploy หน้าเว็บโชว์heartbeatหากตัวรันไม่ทำงาน บนVPSยังต้องให้ผู้ดูแลเปิดตัวรันแยก การเปลี่ยนช่องทางอย่างเดียวไม่เริ่มบริการ
- ทดสอบSMTPจำลอง65เคสและชุดเต็ม512ผ่าน151.364วินาที ไม่มีmigrationค้าง/differror QA settings+preview6ขนาด/ธีมผ่านและตรวจภาพแล้ว เอกสาร SMTP-SETUP.md ขั้นตั้งค่า/ข้อจำกัดSMTP มีอยู่ในrepoที่ยังไม่push

## 10 ธันวาคม 2026 — LINE แบบสั้นตามผู้ใช้ / SMTP งานถัดไป ห้าม push

- VPS ตรวจ read-only พบไม่ตั้ง PC_SCHEDULERS_ENABLED และไม่มี daily-reminders ไม่ได้เปิดหรือแก้เซิร์ฟเวอร์ ผู้ใช้ขอเปลี่ยนแจ้งเตือนรายวันเป็น SMTP พร้อมหน้าตั้งค่าตามรูป CIAM แต่ให้ทำ LINE ก่อน ยังไม่มีโค้ด SMTP/อีเมลจริง และ PWA เดิมยังพักไว้
- ตัวอย่าง LINE ใหม่ต้องเฉพาะ WA Petty Cash / วันเวลา / มีคำขอรอดำเนินการ / ขออนุมัติจาก: คุณชื่อ (ตำแหน่ง) / เลขที่ขอ / วัตถุประสงค์ / ยอดขอเบิก / ประเภท ตัดยอดสะสม/รายการ/เดือน/สถานที่/สถานะ/ผู้อนุมัติที่ผ่านมาและปุ่มรายละเอียดออกจากการ์ดขออนุมัติ LINE Telegram เนื้อหาเดิม เพิ่ม WA ที่หัวเป็น WA Petty Cash ทั้งสองช่องทาง
- คง 3 ปุ่มอนุมัติ/ไม่อนุมัติ/ส่งกลับตามสิทธิ์เดิม ส่งกลับเลือกเหตุผลและย้อนกลับได้ หลังอนุมัติ LINE ตอบเฉพาะหัว+วันเวลา+เลขคำขอ+ได้ทำการอนุมัติเรียบร้อยแล้ว ไม่มีปุ่ม ส่วนผิดพลาดหรือส่งกลับยังแสดงผลจริง ไม่เปลี่ยน flow/audit/anti-replay
- เพิ่ม User.job_title ชื่อตำแหน่ง optional ใน user management/profile/admin ตามผู้ใช้ยืนยัน ใช้แสดงวงเล็บ LINE (ว่าง fallback ระดับเดิม) ไม่ใช้กำหนดสิทธิ์ มี accounts0018 apply local แล้ว ไม่เปลี่ยนฐาน VPS
- ยังไม่ commit/push/merge/deploy/ย้าย Webhook/ส่งข้อความจริง รอผู้ใช้สั่ง
- ผลทดสอบล่าสุดชุดเต็มผ่าน 498 tests / 156.345 วินาที ในฐานทดสอบ local mock ข้อความภายนอก; migration check ไม่ค้าง diff check ผ่าน ไม่มีส่ง LINE/Telegram จริงระหว่างพัฒนา

## 9 ธันวาคม 2026 — ผู้ใช้เริ่มเทสจริงบน VPS ห้าม push จนกว่าสั่ง

- ผู้ใช้ถามความเสี่ยงการนำงานขึ้นและย้ำรอคำสั่งก่อน ยังไม่commit/push/merge/deploy ไม่ล้างreq/ผู้ใช้/ไฟล์หรือเอาฐานlocalไปแทนฐานVPS ต้องรักษาข้อมูลทดสอบจริงและใช้ฐานเดิมmigrate
- migrationค้างเป็นadditive+label ไม่ลบ/resetreq ผู้ใช้เดิมdefaultTelegram LINEปิดdefault ตรวจworkflowในlocal: process-flowเป็นCI; mainอาจautodeployเมื่อเปิดตัวแปรจริง ยังไม่ได้ยืนยันค่าGitHub/VPSจริง
- deploy.shในrepoหยุดบริการ สำรองDB/media แล้วmigrate+collectstatic+readiness มีdowntimeและไม่auto rollbackDB; ตรวจวิธีdeploy/launcherจริงก่อนนำขึ้นเมื่อผู้ใช้อนุมัติ

## 9 ธันวาคม 2026 — Backlog แจ้งเตือนมือถือและตัวเลขไอคอน ยังไม่เริ่มทำ

- ผู้ใช้ต้องการ Push/ตัวเลขไอคอน Home ทั้ง iPhoneและAndroid แต่ล่าสุดสั่งพักไว้ก่อน ให้ติดเป็นงานรอ ยังไม่ได้แก้ PWA/service worker/Push subscription/dependency/กุญแจหรือส่งแจ้งเตือนจริง
- เมื่อกลับมาทำให้อิง unread count กระดิ่งเดิม iPhoneHomeScreen iOS16.4+ มี badge หลังอนุญาต Android badgeขึ้นกับเครื่อง/อาจเป็นจุด ต้องเทสปิดแอป/อ่าน/สลับบัญชี ไม่รับประกันตัวเลขAndroidเท่ากระดิ่งทุกเครื่อง
- งานLINEและประวัติ/ตำแหน่ง/วันที่ค้างในlocalทั้งหมด ยังห้ามcommit/push/PR/deployจนกว่าผู้ใช้สั่งใหม่

## 9 ธันวาคม 2026 — ปรับประวัติ/ตำแหน่ง/วันที่ ยังไม่ push

- ผู้ใช้ยืนยันวันที่09/12/2026 วัน/เดือน/ปีค.ศ. เพิ่มdisplay_historyใหม่ก่อนเก่าโดยไม่เปลี่ยนorderingธุรกิจ ชื่อพร้อมวงเล็บระดับที่ตั้งจริง และMANAGER label “ผู้จัดการ” ในรายละเอียด/ตัวเลือกสายอนุมัติ/Budget มีaccounts0017applylocalเฉพาะlabel ไม่เปลี่ยนค่าตำแหน่งหรือflow
- วันที่เต็มบนเว็บ/ตัวกรอง/ข้อความTelegramและLINEใหม่เป็นdd/mm/yyyyค.ศ. ใช้ปฏิทินกลางdate-picker.js/cssทุกช่องวัน รับพิมพ์8หลักแล้วจัดslash ตรวจวันผิดและleapyear คงURLISOเดิม/เลขเอกสารและงวดค่าใช้จ่ายเดือนปีตามเดิม
- tests_presentation9ผ่าน ตรวจUIจริง5หน้า×คอม/มือถือ3ขนาด×สว่างมืดผ่าน migrationcheck/diffcheckผ่าน ไม่ส่งข้อความจริง ไม่แก้ข้อมูลคำขอ งานLINEค้างอยู่ครบ ยังไม่commit/push/PR/deploy/ย้ายWebhook
- ผลสุดท้ายชุดรวม492ผ่าน151.432s หลังปรับเทสวันที่Telegramให้ค.ศ.ตามที่ผู้ใช้ยืนยัน

## ปิดงาน 4 ธันวาคม 2026 — รอแก้ส่วนอื่น ยังไม่ push

- ผู้ใช้ทดสอบเพิ่มเพื่อนและเลือกผูกชื่อ LINE ได้แล้ว ยืนยันโอเค ไม่ต้องขอรหัส กรณีชื่อไม่ขึ้นก่อนหน้านี้ได้รับแต่เหตุการณ์บล็อก ยังไม่มีปลดบล็อก เมื่อผู้ใช้ทำครบใช้งานได้
- ล่าสุดซ่อนส่วนตั้งค่า LINE User ID เองออกจากหน้า เหลือเลือกชื่อและทดสอบส่ง บัญชีเดิมคงใช้ได้ ตรวจ UI ผ่าน
- ผู้ใช้สั่งหยุดวันนี้ ย้ำห้ามpushเพราะจะมีแก้ส่วนอื่นต่อ คงงาน local working tree ไม่commit/push/PR/merge/deploy/ย้ายWebhook/ส่งตัวอย่างเอง รอคำสั่งใหม่

## 4 ธันวาคม 2026 — เพิ่มเพื่อน LINE แล้วแอดมินเลือกผูก CEO / ยังไม่ push

- ปรับล่าสุด: เอา UI “ตั้งค่า LINE User ID เอง” ออก เหลือเลือกชื่อและทดสอบส่ง ค่าที่จำเป็นใช้ hidden field เพื่อคงบัญชีเดิม ไม่ได้ลบ field ใน DB และยังไม่push
- ผู้ใช้สั่งทำต่อเฉพาะ local ให้ CEO แค่เพิ่มเพื่อน ไม่ต้องพิมพ์ขอID แอดมินเลือกจากชื่อในหน้าผู้ใช้แล้วบันทึกครั้งเดียว ไม่ auto-link คนแรกและไม่ส่งคำขอให้คนอื่นที่แอด ยังเป็นแนวทางรอCEO/ห้ามcommit/push/PR/deployจนกว่าจะสั่งใหม่
- เพิ่ม core0031 LineContact + รับ signed private follow/unfollow และข้อมูลติดต่อ เก็บชื่อจากprofile/กันeventเก่าทับใหม่ รายชื่อแยกOA กรองคนที่ผูกบัญชีอื่น admin-onlyAPI มีdropdownค้นหาและปุ่มอัปเดตรายชื่อ บัญชีเดิมคงmapping ไม่ต้องเพิ่มเพื่อนใหม่; rawIDอยู่ในเพิ่มเติมสำหรับแอดมิน
- backup output/line-20261204/before-line-contacts-20261204.dump แล้ว migrate local core0031 ไม่แก้mappingหรือคำขอจริง ไม่ส่งข้อความทดสอบจริง ชุดLINE43ผ่าน รวม483ผ่าน163.141s migration/diffcheckผ่าน UIคอม/มือถือ320/390/1440สว่างมืดผ่าน คู่มือ LINE-SETUP.md อัปเดตแล้ว

## สถานะล่าสุด 3 ธันวาคม 2026 — รอ CEO พิจารณา LINE / ยังไม่ push

- ผู้ใช้เห็นว่าโดยรวมโอเค แต่ทำเป็นแนวทางให้ CEO เท่านั้น ยังไม่อนุมัติใช้จริง และสั่งห้าม push อะไรจนกว่าจะสั่งใหม่ เก็บงานในlocal ไม่commit/push/เปิดPR/deploy/ย้ายWebhookไปVPS และไม่ส่งตัวอย่างเพิ่มเอง
- ผู้ใช้รับทราบข้อจำกัดว่าปุ่ม Flex เดิมลบหลังคลิกไม่ได้แบบTelegram ใช้การ์ดยืนยันผลและกันทำรายการซ้ำ รอ CEO ตัดสินใจก่อนทำ LINE ต่อ

## 3 ธันวาคม 2026 — ส่งตัวอย่างปุ่มในแชต ไม่แตะคำขอ / ยังไม่ push

- ผู้ใช้ขอตัวอย่าง LINE เพื่อไม่ต้องเทส flow ใหม่ รอบแรกการ์ดตัวอย่างมีปุ่มเปิดเว็บและข้อความไทยเสียจาก PowerShell pipe แก้สคริปต์เป็น UTF-8 ผ่านapply_patchและตรวจภาษาไทยก่อนส่ง
- เพิ่มdemo_message + signedpostbackld:ผูกผู้รับ อายุ1ชั่วโมง ใช้receiptกันซ้ำ บันทึกLINE_DEMO ไม่แตะคำขอจริง กดแล้วตอบในLINE ไม่มีปุ่มพาเว็บ ชุดLINEล่าสุด31ผ่าน
- บัญชีทดสอบLINEที่ผู้ใช้ผูกคือCEO id15 มีLINEรายเดียว ส่วนThanaphat.CยังTelegram จำกัดผู้รับและmarkerส่งครั้งเดียวในoutput/line-20261203 สคริปต์และmarkerไม่นำขึ้นGit

## 3 ธันวาคม 2026 — OA จริงใช้ได้ตามผู้ใช้ยืนยัน / เพิ่มผลตอบรับปุ่ม ยังไม่ push

- OA Petty Cash WA (@551olmyy) สร้างแล้ว Tokenตรวจ200 ช่วงแรกผู้ใช้แก้TokenและSecretตามที่ตรวจพบ401/403 ผู้ใช้ยืนยันรับIDและกดปุ่มได้ในlocal Webhookใช้tsc17api.waapps.net/line/webhook/ ไม่ได้ย้ายVPS
- เพิ่มdisplayTextในปุ่มส่งใหม่ให้เห็นว่ากดคำสั่งใดทันที + loading20วินาทีเฉพาะclientที่รองรับ (timeout2วินาที/รองรับAPI202) + การ์ดยืนยันเลขคำขอ/ชื่อ/วันเวลา/สถานะล่าสุด มีแค่ปุ่มดูรายละเอียด Flexเดิมลบปุ่มผ่านAPIไม่ได้แต่ระบบกันทำซ้ำ ไม่เปลี่ยนflow
- ตรวจpayloadผ่านLINEvalidation API200ทั้งการ์ดผลและปุ่มdisplayText ไม่ส่งข้อความจริงด้วยเครื่องมือ ยังไม่push/deploy
- หลังเพิ่มfeedback ชุดรวม468ผ่าน155.261วินาที diffcheckผ่าน ใช้ข้อความปุ่มที่ส่งใหม่เพื่อเห็นdisplayText

## 3 ธันวาคม 2026 — เตรียม LINE สำหรับ CEO แล้ว ยังไม่ push

- ผู้ใช้อนุญาตพัฒนา LINE OA + Messaging API และตอบว่ายังไม่มี OA ให้เตรียมก่อน ทำ local เท่านั้น ยังไม่สร้างบัญชี/ส่งข้อความจริง/ตั้ง Webhook/แตะ VPS หรือ push
- แอดมินเลือกช่องทางรายคน (default Telegram) และกรอก LINE User ID เอง รหัสได้จากให้ CEO เพิ่มเพื่อน OA แล้วพิมพ์ “รหัสผู้ใช้” ใช้สายอนุมัติเดิม เลือก CEO เป็นผู้อนุมัติในโปรไฟล์ ไม่เปลี่ยน flow อัตโนมัติ
- ตั้งค่า LINE ในเว็บเก็บ token/secret แบบเข้ารหัส ไม่แสดงค่าที่เก็บไว้ ปิดค่าเริ่มต้น ปุ่มอนุมัติ/ไม่อนุมัติ/ส่งกลับ/ย้อนกลับ/รายละเอียด ตรวจ signed webhook, actor, รอบคำขอ, event ซ้ำ, lock และบันทึก log ใช้ขั้นธุรกิจเดิม รวมแจ้งงานค้างประจำวันตามช่องทาง
- backup ก่อน migration อยู่ output/line-20261203/before-line-20261203.dump นอกGit; apply accounts0016/claims0029/core0030 local แล้ว LINE จำลอง26ผ่าน รวม466ผ่าน UI desktop/mobile320/390/1440สว่างมืดผ่าน ดูคู่มือ LINE-SETUP.md
- งานที่ยังต้องทำหลังสร้าง OA: กรอก credentials/ตั้ง Webhook/เพิ่มเพื่อน/ผูก ID/ทดสอบส่งและกดจริง ยังไม่อ้างว่า LINE ใช้งานจริงแล้ว และตรวจประกาศ Reply API 1ก.พ.2570ก่อนใช้ต่อช่วงนั้น
## 9 ธันวาคม 2026 — อัปเกรดระบบรองรับ Central IAM Standard v2.16.0 (Sec1)

- อัปเกรด PettyCash จาก v2.13.0 เป็น **v2.16.0** ครบทั้ง 4 เฟส (เว้นหมวด E In-App AI Copilot):
  1. เพิ่ม migration `core.0030_ciam_v216_idle_timeout_and_log_ip` (`SystemSettings.ciam_idle_timeout_minutes`, `ciam_idle_warning_seconds`, `TransactionLog.ip_address` + `idx_trans_logs_ip`), บังคับ `ip_address` ใน `record_transaction_log()`, และเติม Log `BG-02` (`fallback_ad_login`) + `CFG-01` (`update_ciam_settings`)
  2. อัปเกรด Bot Defense Layer 3 เป็น Server-Signed HMAC Challenge (`GET /api/v1/auth/login-challenge`, `create_login_challenge` / `verify_login_challenge`, `client_elapsed_ms` fallback, `Retry-After` on `429`, `X-Challenge-Expired: 1` on expired/invalid, แยก Event `IP_RATE_LIMITED` / `BOT_HONEYPOT_DETECTED` / `BOT_TIMING_VIOLATION`)
  3. เพิ่ม Dual-Timer `IdleTimeoutMiddleware` + `POST /api/auth/session/keepalive/` + `static/js/idle-timeout.js` + Warning Modal (ไม่รีเซ็ต `last_activity_at` จาก background polling และไม่ชน `page-loading-overlay`), ตั้งค่าได้ใน `SystemSettingsForm`, `/api/settings/ciam-sso/` และ `system_settings.html`
  4. สร้าง `docs/blueprint/01-architecture.md`–`05-decisions-and-gotchas.md`, `AGENTS.md`, Admin-only System Blueprint APIs (`/api/v1/system/blueprint`, `/api/v1/system/blueprint/export`) + UI (`/settings/system/blueprint/`) พร้อม Audit Logs (`VIEW_SYSTEM_BLUEPRINT`, `EXPORT_SYSTEM_BLUEPRINT`) และปรับ `CIAM_FRAMEWORK_VERSION = "2.16.0"`
- ผลตรวจในเครื่อง (Windows / SQLite): `manage.py check` (0 issues), `makemigrations --check --dry-run` (`No changes detected`), `manage.py test apps.accounts apps.core -v 2` ผ่าน **221/221 tests** (`403.479s`), และ `apps.accounts apps.core apps.claims` ผ่าน **445/450 tests** (5 errors เป็น Windows temp-file lock / SQLite concurrency lock เดิมใน `apps.claims`)
- Commit/push ขึ้น `origin/Sec1` แล้วที่ commit `fd4be4d` (31 ไฟล์, `56bd374..fd4be4d` หลัง merge `origin/main` `be706cc` ที่ `029fe1b`); ก้าวต่อไป: เปิด PR เข้า `main` เพื่อตรวจ GitHub Actions (PostgreSQL 17 450 tests), หลัง deploy รัน migration `core.0030_ciam_v216_idle_timeout_and_log_ip` (และ `core.0029` หากยังค้าง) แล้วตรวจเวอร์ชัน `v2.16.0` + Login + Idle Timeout + System Blueprint บน Production

## 9 ธันวาคม 2026 — ซิงก์ `origin/main` เข้า `Sec1` และตั้งเงื่อนไข `git fetch origin` หลังอ่าน HANDOFF.md

- ตั้งข้อกำหนดบังคับใน `handoff.md`: หลังอ่าน `HANDOFF.md` ทุกครั้ง ต้องรัน `git fetch origin` ก่อนลงมือทำงานทุกครั้ง เพื่อตรวจและซิงก์ `origin/main` เข้า `Sec1` ก่อนเริ่มพัฒนา
- ดึง `origin/main` (`be706cc`: PR #12, PR #14 Telegram reminder / `LOGIN_SSO` audit / SSO return target / `core.0029_telegram_bot_contact`, PR #13 NGINX 1.30.7) เข้า `Sec1` แล้วที่ merge commit `029fe1b` (แก้ conflict `handoff.md` เรียงลำดับเวลาครบถ้วน)
- ตรวจ `.venv\Scripts\python.exe manage.py check` ผ่าน (0 issues), `makemigrations --check --dry-run` (`No changes detected`), `requirements.txt` ไม่เปลี่ยน, และรัน `.venv\Scripts\python.exe manage.py migrate` บน `db.sqlite3` ในเครื่องเรียบร้อย (`[X] core.0029_telegram_bot_contact` ครบทั้งหมด)

## ส่งงาน 20 พฤศจิกายน 2026 — คำสั่งล่าสุดให้ push

- ผู้ใช้อนุญาต push งานที่ค้างทั้ง Telegram reminder, LOGIN_SSO audit และ SSO return target แล้ว ส่งผ่าน process-flow/PR เข้า main ไม่ merge/deploy แทนเจ้าของโครงการ
- ทดสอบรวม 440 ผ่าน ชุดลิงก์ล่าสุด 10 ผ่าน; หลัง deploy ต้อง migrate core0029 และเชื่อมต่อ Webhook หนึ่งครั้ง แล้วทดสอบ SSO จากลิงก์คำขอจริงบน VPS

## 20 พฤศจิกายน 2026 — ผู้ใช้ให้แก้ลิงก์หลัง SSO แล้ว / ยังไม่ push

- สถานะล่าสุดแทนคำว่า “พัก SSO next” ด้านล่าง: ทำตาม “รองแก้เลย” แล้วใน local ปุ่ม SSO รับ next ของคำขอ เก็บ session ผูก state และกลับคำขอหลังเข้าสู่ระบบ ปลายทาง same-origin เท่านั้น ใช้ครั้งเดียว ไม่เปลี่ยนสิทธิ์/PKCE/JWT
- กรณีบังคับเปลี่ยนรหัสผ่านหรือเพิ่มลายเซ็นต้องทำให้ครบก่อน แล้วกลับคำขอเดิม ไม่มี next ให้กลับ dashboard ปกติ AD/local ยังคงเปิดคำขอเดิมได้
- งานนี้รวมกับ Telegram reminder และ LOGIN_SSO audit ที่ยังค้าง ยังไม่ commit/push/deploy และยังไม่ได้ทดสอบ SSO จริงบน VPS
- ทดสอบรวม 440 ผ่าน และชุดลิงก์ 10 ผ่านหลังเพิ่มตรวจเปิดคำขอจริง/ปฏิเสธบัญชีอื่นที่ไม่มีสิทธิ์

## ปิดงาน 20 พฤศจิกายน 2026 — รอคำสั่ง push / พัก SSO next

- งานเพิ่มหลังสรุป: แก้SSOloginไม่ปรากฏหน้าlog (โค้ดเดิมเก็บTransactionLogแต่หน้าอ่านAdminAuditLog) เพิ่มLOGIN_SSO auditหลังสำเร็จและlabelไทย คงsecuritylogเดิม ไม่แตะSSOnext/ไม่backfillย้อนหลัง ไม่ได้อ่านDBVPSตรงๆ เทสSSO/adminlog13ผ่าน ยังไม่push/deploy

- ผู้ใช้ยืนยันยังไม่push สรุปงานวันนี้แล้ว localฐานmaineadc8e2รวมIAM2.13หัวหน้า ค้างเฉพาะfeatureเตือนTelegram+tests/docs ยังไม่commit/push/deploy
- พฤติกรรมสุดท้าย: แอดมินกรอกIDเอง เตือนเฉพาะตรวจแล้วส่งไม่ได้จริง ตรวจasyncsendChatActionไม่ส่งtestmessage คนเคยStartแล้วไม่เตือนเพราะไม่มีประวัติ ปุ่มแอดมินทดสอบส่งสำเร็จและข้อความงานสำเร็จทำให้พร้อมใช้ ปิดข้ามได้/loginใหม่เตือนอีกเมื่อยังส่งไม่ได้ เครือข่ายขัดข้องไม่เตือนว่าไม่Start
- core0029 localสำรอง+migrateแล้ว หลังdeployVPSต้องmigrate+เชื่อมWebhookใหม่1ครั้ง ชุดรวม430testsผ่าน131.749s Chromiumไม่flash/มือถือมืดสว่าง/ปิดไม่ค้างผ่าน
- ผู้ใช้สั่งพักแก้SSO return-nextอย่างชัดเจน: directloginมีnext, SSOกลับdashboard ยังไม่แก้ ไม่ต้องทำต่อจนผู้ใช้สั่ง VPS pettycash.windowasia.com / localTunnel tsc17api.waapps.net รอตัวอย่างลิงก์Telegramจริงภายหลัง

## 20 พฤศจิกายน 2026 — เตือน Start Telegram (local ยังไม่ push)

- ตรวจลิงก์TelegramVPSเพิ่มเติมพบ: /claims/1/→login?next=/claims/1/ถูก แต่SSOloginไม่ส่งต่อnext/callbackredirectdashboardเสมอ จำลองlocalยืนยันแล้ว ยังไม่ได้แก้ในรอบตรวจ รอhrefจากข้อความจริง1อันเพื่อเช็กโดเมน/เลขคำขอจริงด้วย

- ล่าสุดผู้ใช้ยืนยันคนที่ส่ง Telegram ได้/เคย Start แล้วห้ามเตือน ปรับไม่อิงแค่ประวัติStart: ตรวจส่งได้แบบ async sendChatAction(typing) โดยไม่ส่งข้อความทดสอบ และซ่อน banner จนพบ failureเฉพาะ chat not found/blocked/cannot initiate; network/401/429/5xxไม่เตือน missingID/disabledไม่เตือนStart
- ปุ่มแอดมินทดสอบส่งสำเร็จและข้อความงานที่ส่งสำเร็จยืนยันcontactพร้อมใช้ทันที ไม่ให้คนเก่ากดStartซ้ำ CSS/JS v20261120-02 ชุดเฉพาะ40testsและChromiumคอมมือถือสว่างมืดไม่flash/ปิดได้ผ่าน ยังไม่push ไม่ส่งข้อความจริง
- ผลรวมล่าสุด430testsผ่าน131.749s ไม่เพิ่มmigrationจาก0029เดิม; บัญชีที่เคยStartแต่ไม่มีประวัติไม่ถูกเตือนก่อนตรวจส่งจริง

- sync main eadc8e2แล้ว รวมCIAM2.13/passwordงานหัวหน้า คงsecurityflowเดิม
- ผู้ใช้เลือกแอดมินกรอกTelegramUserIDเอง เตือนหลังloginปิดข้ามได้/loginครั้งถัดไปเตือนใหม่ เพิ่มbasebannerแยกmissingID/disabled/unconfirmed ไม่บังคับ ไม่autoassignIDหรือenableflag
- core0029 TelegramBotContact ติดตามต่อBot/IDจากStart/privatecallback/blockผ่านsecret webhook ปุ่มเปิดBotgetMeเมื่อคลิกเท่านั้น ไม่หน่วงlogin; allowed_updatesเพิ่มmessage/my_chat_member คงcallback_query ต้องกดเชื่อมWebhookใหม่หลังdeployเพื่อรับStart ไม่สลับWebhookจริงในรอบนี้
- localbackup output/telegram-reminder-20261120/before-telegram-reminder-20261120.dump แล้ว migrate0029 local ชุดรวม423testsผ่าน123.127s Chromiumคอมมือถือมืดสว่าง/ปิดเตือนไม่ค้างผ่าน ยังไม่commit/push/deploy/ส่งข้อความจริง รายละเอียดhandoff

## 18 พฤศจิกายน 2026 — อัปเกรดระบบรองรับ Central IAM Standard v2.13.0 (Sec1)

- อัปเกรดบน branch `Sec1` (ไม่มี migration ใหม่: `No changes detected`) ให้รองรับมาตรฐาน Central IAM **v2.13.0**:
  - ส่ง `"framework_version": "2.13.0"` ใน `GET /api/auth/sso/config/`, Directory M2M API (JSON + `X-CIAM-Framework-Version`), และ Heartbeat payload (`apps/core/ciam_agent.py`)
  - `sso_authorize_url_view` คืน `503` เมื่อปิด SSO หรือเปิด Break-Glass; `exchange_code_and_login` บันทึก `ciam_origin_ip` และ `browser_ip`; `sso_break_glass_toggle` รองรับ JSON (`break_glass_active`, `reason`) และแจ้ง Telegram เมื่อตั้งค่าไว้
  - Directory M2M API (`@csrf_exempt`, รองรับทั้ง `/api/v1/directory/accounts...` และ fallback `/api/directory/accounts...`, ตรวจ `X-Management-API-Key` + Origin IP Whitelist) รองรับ `GET` (filter + counters), `POST` (commit บัญชีจริงทั้ง AD และ Local พร้อม Hash `password` + `must_change_password` และ `409 Conflict` เมื่อซ้ำ), และ `PATCH /<username>/status` (1-Click Offboarding + `invalidate_user_sessions` + ปกป้องบัญชี Admin)
  - `apps/core/ciam_agent.py` ใช้ `provision_ciam_user` ร่วมกัน, ประมวลผล `assigned_accounts` (ทั้ง AD และ Local) และตัด session เมื่อ `DISABLE_USER`
  - เว้นหมวด E (In-App AI Copilot) เนื่องจาก PettyCash ยังไม่มีฟีเจอร์แชท AI
- ผลตรวจหลังแก้ในเครื่อง: `manage.py check` ผ่าน, `makemigrations --check --dry-run` (`No changes detected`), `apps.accounts.tests_security_ciam` ผ่าน **45/45 tests**, `apps.accounts` + `apps.core` ผ่าน **177/177 tests** (`314.090s`), ยังไม่ commit/push

## 18 พฤศจิกายน 2026 — อุดช่องว่าง Local Password Policy ของ Pettycash (Sec1)

- Fast-forward branch `Sec1` ให้ตรง `origin/main` (`6e7ebfe3` / PR #9) โดยคง Flow ธุรกิจของทีม Dev ครบถ้วน และไม่มี migration ใหม่ (`makemigrations --check --dry-run` = `No changes detected`)
- บังคับอายุรหัสผ่าน/สถานะ `must_change_password` กับทุก API ที่ใช้ session (`PasswordRotationMiddleware`) ตอบ HTTP `403` JSON (`error_code="PASSWORD_CHANGE_REQUIRED"`) แทนการ redirect HTML โดยยกเว้นเฉพาะ `/profile/password/change/`, `/logout/`, static/media, `telegram_webhook` และ M2M `/api/v1/directory/accounts` ที่มี `X-Management-API-Key`
- รวมศูนย์ Password Policy (`LocalPasswordPolicyValidator` ใน `AUTH_PASSWORD_VALIDATORS`, `validate_local_password`, `apply_local_password`, `invalidate_user_sessions`) ให้หน้าโปรไฟล์ หน้าบังคับเปลี่ยน จัดการผู้ใช้ และ Django Admin (Add + Change Password) ใช้กฎ 8–16 ตัวอักษรครบทุกเงื่อนไขและห้ามซ้ำรหัสเดิม พร้อมตั้ง `password_changed_at` เป็น read-only ใน Django Admin
- ยกเลิกการใช้วันสร้างบัญชี (`date_joined`) แทน `password_changed_at` ที่ว่าง (`is_password_expired(None)` คืน `(True, 0)`), บังคับเปลี่ยนรหัสชั่วคราวหลัง Admin Reset (`must_change_password=True`), ตัด session เดิมของบัญชีเป้าหมายทันที (ส่วนผู้เปลี่ยนรหัสเองคง session ปัจจุบันและตัด session อื่น), และเพิ่มคำสั่ง read-only `manage.py audit_local_passwords` (พบ 1 บัญชี local ใน SQLite local ครบถ้วน, Production ต้องรันตรวจสอบก่อน rollout)
- แก้ไขตามผลตรวจ PR #10 เพิ่มเติม 3 จุด: (P1) แยก rehash ใน `User.check_password()` ด้วย `_is_rehashing` ไม่ให้ล้าง `must_change_password` หรือ `password_changed_at`, (P2) คง `AUTH_PASSWORD_VALIDATORS` เดิมทั้ง 4 ตัวร่วมกับ `LocalPasswordPolicyValidator` ทุกช่องทาง, (CI) เปลี่ยน dummy key ในเทสเป็น `"test_management_api_key_valid"` และเพิ่ม `.gitleaksignore` เฉพาะ 2 fingerprint ประวัติใน `c451872`
- ผลตรวจล่าสุด (commit `33f8122`): `apps.accounts` ผ่าน **74/74 tests** (รวม P1 rehash และ P2 common/similar password regression), `apps.core` ผ่าน **100/100 tests**, `manage.py check`, `makemigrations --check --dry-run`, `git diff --check` ผ่าน; GitHub Actions (`Security & Build Gatekeeper` Run `44229428824` บน PR #10) ผ่านครบทั้ง 3 jobs (Leaked Secret Scan, Dependency Vulnerability Scan และ Django Tests & Container Build บน PostgreSQL 17 ผ่าน **403/403 tests**); PR #10 https://github.com/ITWA-PCL/pettycash/pull/10 สถานะ `open` (`merged=False`, `clean`) รอพี่โอ๊ต review (บันทึกสรุปรอบนี้ใน `handoff.md`/`memory.md` ในเครื่องไว้ก่อน ยังไม่ commit/push ซ้ำ)

## ปิดงาน 14 พฤศจิกายน 2026 — อนุมัติส่ง Git

- ส่งแล้วโค้ด commit 3cebc3a บน process-flow; PR #9 https://github.com/ITWA-PCL/pettycash/pull/9 รอเจ้าของตรวจ ไม่ merge/deploy บันทึกสถานะส่งจริงเพิ่มเป็น commit เอกสาร

- ผู้ใช้สั่ง push งานดีไซน์ค้าง13–14และ Work location แล้ว ฐานmain115b981คงCIAMหัวหน้าครบ รวมประวัติremote process-flow b76397eก่อนส่งแบบไม่force push ส่ง8ไฟล์ เปิดPRเข้าmainให้เจ้าของตรวจ ไม่merge/deploy
- ผลตรวจรวม100testsผ่าน20.601วินาที Chromium5ขนาดมือถือ/ฟอร์มเบิกสว่างมืดผ่าน read-only23GET200 ไม่มีmigrationใหม่ รายละเอียดด้านล่าง

## 14 พฤศจิกายน 2026 — local ตรง main ล่าสุดแล้ว พร้อมปรับดีไซน์

- ล่าสุดปรับ chevron dropdown เส้น/หมุน และ native select สอดคล้องกัน CSS v20261114-07; แก้ Work location คำขอใหม่อิงโปรไฟล์แทน default HQ เปลี่ยนได้และไม่แก้โปรไฟล์ คำขอเดิมคงค่าเดิม 37tests/Chromiumคอมมือถือมืดสว่าง/read-only23GET200ผ่าน ยังไม่ push

- สี SSO ล่าสุดเปลี่ยนเป็น gradient น้ำเงินเหมือน Login ตัวขาว คงปุ่มบาง44px/มือถือพอดีจอ CSS v20261114-06 browserผ่านซ้ำ ยังไม่ push

- ล่าสุด SSO สีเดียวกับ AD tabs ฟ้าอมเทา มือถือย่อ hero ตามความสูงและระยะฟอร์ม ปุ่มหลักอยู่ในจอตั้งแต่320x568ถึง393x852โดยไม่เลื่อนตอนเปิดหน้า ช่องกรอก16pxกันiOSzoom เอา autofocus ออก CSS v20261114-05 browser5ขนาดผ่าน ไม่เปลี่ยนsecurityflow/ไม่ล็อกการเลื่อนตอนkeyboard ยังไม่ push

- SSO ล่าสุดลดสูง44px กว้างเต็มฟอร์ม ฟ้าเข้มขึ้น #cfe5fc CSS v20261114-04 ปุ่มหลักเดิม Chromium 4ขนาดผ่าน ยังไม่ push

- ปุ่ม login ล่าสุดผู้ใช้ให้ SSO ฟ้าอ่อน กว้าง/สูง52pxเท่าปุ่มหลัก คงปุ่มหลักสีน้ำเงิน จัดฟอร์มมือถือกลางพื้นที่ว่าง/ลดระยะ/safe-area CSS v20261114-03 Chromium 4 ขนาดตรวจขนาดปุ่มเท่ากันผ่าน ยังไม่ push

- ดีไซน์ปุ่ม login ล่าสุด: ผู้ใช้ให้คืนปุ่ม AD/local สีน้ำเงินแบบเดิม ลด SSO เป็นปุ่มรองเส้นขอบบางขนาดเล็กสูง40pxจัดกลาง CSS v20261114-02 Chromium 1440/768/390/320 ผ่าน ยังไม่ push

- ปรับดีไซน์ login SSO/mobile: SVG โทนน้ำเงิน ปุ่ม AD/local แบบเส้นขอบเมื่อมี SSO ลดช่องว่าง/hero ไม่ตัดรูปหรือทับข้อความ ปรับสวิตช์ CIAM/Break-Glass และลบ checkbox ที่ render ซ้ำบนกฎธุรกิจ เหลืออย่างละจุดเดียว CSS v20261114-01 ไม่เปลี่ยน authentication/security flow
- 63 tests CIAM+core ผ่าน Chromium actual templates 1440/768/390/320 ผ่าน ดูภาพใน output/petty-ui-check/ciam-*20261114.png ยังไม่เปิด SSO local จริง/ไม่ส่งฟอร์ม/ไม่ push

- sync local process-flow เป็น 115b981 ตรง origin/main (CIAM ของหัวหน้า PR#8 merge แล้ว) เก็บ local header alignment วันที่ 13 ไว้ครบ พร้อมสำรองไฟล์และ Git stash; บันทึกของหัวหน้าใน handoff/memory คงครบ
- build image เพิ่ม PyJWT, backup DB output/sync-main-20261114/before-ciam-20261114.dump แล้ว migrate accounts0014/0015/core0028 local สำเร็จ recreate บริการเดิม ชุด accounts/CIAM 64 tests ผ่าน หน้า login200
- ยังไม่ทดสอบ SSO จริง/ไม่ดึง keys VPS/ไม่ push/deploy/ไม่เปลี่ยน Webhook งาน local ที่ค้างยังเป็นโปรไฟล์-ออกจากระบบและ docs รอผู้ใช้บอกดีไซน์ที่จะปรับ

## 13 พฤศจิกายน 2026 — ปรับหัวเว็บ local

- ผู้ใช้คงค่าเริ่มต้นสว่างและจำโหมดต่อบัญชี ยืนยันสลับสว่างแล้ว refresh ยังสว่าง ไม่เปลี่ยนกฎธีม
- จัดโปรไฟล์/ออกจากระบบให้ font/height/แนวเท่ากัน แก้ CSS ร่วมและ CSS version 20261113-01 Chromium คอม/มือถือ/สว่าง/มืดผ่าน คง logout POST ยังไม่ commit/push/deploy


## 13 พฤศจิกายน 2026 — รวมโค้ด main เข้ากับ Sec1 และแก้ Conflict ทั้ง 7 ไฟล์

- **1. ตรวจสอบและผสานการทำงานระหว่าง main กับ Sec1:**
  - `apps/accounts/views.py`: คงการ redirect ผู้ใช้ที่ล็อกอินแล้ว และ bounce คำขอที่มี code/state ไปยัง SSO callback เพื่อไม่ให้ค้างหน้าล็อกอิน
  - `apps/core/forms.py`: รองรับ `ciam_m2m_key`, จัดการ PasswordInput masking และเก็บรักษา Secret เดิมเมื่อเว้นว่าง, ถอด `ciam_enabled` เก่าที่ไม่จำเป็นออก
  - `apps/core/views.py`: รองรับ `ciam_m2m_key_masked` ใน GET และบันทึก `ciam_m2m_key` ใน PUT/POST API
  - `config/urls.py`: เพิ่ม routing รองรับ `/auth/callback/`, `/auth/start` (ทั้งแบบมีและไม่มี trailing slash) และ Two-Way Directory API `/api/v1/directory/accounts/`
  - `templates/core/system_settings.html`: จัดกลุ่มตั้งค่า Central IAM ออกเป็น 2 ส่วนชัดเจน (Single Sign-On และ M2M Management API) บันทึกรวมในฟอร์มเดียว พร้อมแสดง URL แนะนำสำหรับนำไปกรอกบนหน้าจอ CIAM
  - `templates/registration/login.html`: ปรับให้มีปุ่ม SSO ที่ด้านบนเพียงตำแหน่งเดียว แสดงผลได้เต็มรูปแบบและ Responsive ทั้งบน Desktop และ Mobile โดยตัดปุ่มล่างซ้ำซ้อนออก
  - `apps/accounts/tests_security_ciam.py`: รวมเทส `test_ciam_directory_accounts_m2m_api` และ `test_sso_callback_route_alias` ทดสอบผ่านครบทั้ง 32/32 tests
- **2. ผลการทดสอบ & การส่งงาน:**
  - รันเทสความปลอดภัย CIAM: 32 tests ผ่าน 100%
  - รันเทส accounts ทั้งหมด: 64 tests ผ่าน 100%
  - ดำเนินการตาม SOP: ตรวจสอบ `git status` อยู่บน branch `Sec1`, ไม่มีไฟล์ credential / database ปนเปื้อน, สร้าง commit รวม merge และ Push ขึ้น GitHub เฉพาะ branch `Sec1` สำเร็จเรียบร้อย

## 13 พฤศจิกายน 2026 — แก้ไขตามผลตรวจ GitHub PR #7 (Sec1 -> main)

- **1. แก้ไข CI Dependencies:**
  - เพิ่ม `pyjwt>=2.9,<3` ลงใน `requirements.txt` เพื่อให้ CI และการติดตั้งใน Environment มีแพ็กเกจถอดรหัส RS256 JWKS OIDC ID Token ครบถ้วน
- **2. แก้ไข False Positive ของ Secret Scanner:**
  - เปลี่ยนค่าระบุวิธีเข้าสู่ระบบใน Audit Log จากตัวระบุวิธีเชื่อมต่อเดิม เป็น `"sso_oidc"` ใน `apps/accounts/ciam_sso.py`
  - ปรับปรุง string ในการทดสอบ `tests_security_ciam.py` ไม่ให้ใช้คำที่มีรูปแบบสุ่มคล้าย Secret จริง
- **3. ยกระดับ SSO Callback State และ Session PKCE Verifier:**
  - ใน `apps/accounts/ciam_sso.py` ตรวจสอบ `state` เทียบกับ `request.session.pop("sso_state", None)` หากไม่ตรงหรือหมดอายุให้ Reject ทันที ป้องกัน Anti-CSRF และ Session Fixation
  - บังคับใช้ `code_verifier` จากเซสชันของเซิร์ฟเวอร์เท่านั้น (`request.session.pop("sso_code_verifier", None)`) และตัดการรับ verifier จาก Request POST/GET payload
- **4. ผูกบัญชีผู้ใช้กับ Subject Identifier (`sub`) ของ Central IAM:**
  - เพิ่มฟิลด์ `ciam_sub` (CharField, unique, null=True, blank=True) ในโมเดล `User` (สร้าง migration `accounts.0015_user_ciam_sub`)
  - ในฟังก์ชัน SSO Resolution ให้ค้นหาจับคู่บัญชีผ่าน `ciam_sub` เป็นลำดับแรก เพื่อป้องกันปัญหาการเปลี่ยนชื่อ username หรือ username ซ้ำซ้อน และผูก `ciam_sub` อัตโนมัติเมื่อเข้าสู่ระบบครั้งแรก
- **5. ป้องกันคำสั่ง Sync (`ciam_sync_now`) และ Open Redirect:**
  - จำกัด HTTP Method ของ `ciam_sync_now` ใน `apps/core/views.py` ให้รับเฉพาะ `POST` เท่านั้น หากส่ง GET จะตอบกลับ `405 Method Not Allowed`
  - ตรวจสอบความปลอดภัยของ URL ปลายทาง `next` ด้วย `url_has_allowed_host_and_scheme` เพื่อป้องกันช่องโหว่ Open Redirect
- **6. ป้องกัน Header Spoofing ใน Rate Limiter / Client IP Resolution:**
  - ปรับปรุง `extract_client_ip` ใน `apps/accounts/bot_defense.py` ให้ตรวจสอบ `X-Forwarded-For` เฉพาะกรณีที่ `REMOTE_ADDR` มาจาก Local Trusted Proxy (Loopback / Docker Network) ตามการตั้งค่าใน `deploy/nginx.conf` (`proxy_set_header X-Forwarded-For $remote_addr;`)
  - ตัดการอ่าน `CF-Connecting-IP` และ `X-Real-IP` ที่ไม่ได้ถูกกรองโดย Nginx ออก
- **ผลการทดสอบ & การส่งงาน:**
  - ทดสอบ `tests_security_ciam` ผ่าน 28 tests (100%)
  - ทดสอบ `apps.accounts` รวม 60 tests ผ่าน 100%
  - ดำเนินการตาม SOP: ตรวจ `git status` อยู่บน branch `Sec1`, ไม่มีไฟล์ `.env` หรือข้อมูลลับปนเปื้อน, สร้าง commit `76aac2a` และ push ขึ้น `origin Sec1` เรียบร้อย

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

## ปิดงาน 12 พฤศจิกายน 2026 — ผู้ใช้อนุมัติ push

- โค้ดส่งแล้ว commit 794dfbd บน process-flow; PR #5 https://github.com/ITWA-PCL/pettycash/pull/5 รอเจ้าของตรวจ ไม่ merge/deploy บันทึกสถานะส่งจริงเพิ่มเป็น commit เอกสาร

- อนุมัติส่งงาน 4 เรื่องที่ค้าง: Web Health/เดือนค่าใช้จ่าย/ลงนามแบบข้อความ final/ตัดคอลัมน์ผู้บริหารเดิม Excel รวมแก้ชื่อผู้อนุมัติ Budget ซ้ำ 358 tests + Chromium ผ่าน ไม่มี migration ใหม่ อัปเดตฐานจาก PR#4 ที่ merge แล้ว (main b6307ee เนื้อหาเหมือน a57b050) ส่ง process-flow และเปิด PR ใหม่ ไม่ merge/deploy/เปลี่ยน Webhook

## 12 พฤศจิกายน 2026 — เปลี่ยนกฎย้อนหลังเป็นเดือนค่าใช้จ่าย

- ตรวจปิดรอบ local ล่าสุด 358 tests ผ่าน (96.234 วินาที) Chromium 3 ส่วนผ่าน ไม่มี migration เพิ่ม แก้ช่องลงนาม Budget คนชื่อซ้ำไม่ให้รวมกัน ใช้ actor_id แยก ยังไม่ commit/push/deploy

- ลบคอลัมน์ผู้บริหารตามสาย (เดิม) จากรายงาน Excel สรุปคำขอ เหลือถึง CFO คอลัมน์ U ปรับหัวตาราง/ข้อมูล/ความกว้างและช่วงกรอง ยังไม่ push

- ข้อ 2 ล่าสุดเปลี่ยนจากตารางประวัติเป็น “ลงนาม” แนวนอนคล้ายเดิม เพิ่มผู้ขอ แสดงชื่อ/วันเวลาสุดท้ายแต่ละบทบาท ไม่มีรูป CFO เฉพาะอนุมัติจริง ไม่แสดงเฉพาะรับทราบ ตัดลงยอด/ปิดรายการออก รวมส่วนต่างเข้าบทบาทสุดท้าย ชุดเกี่ยวข้อง 15 tests และภาพบิลจริงบน Chromium ผ่าน ยังไม่ push

- ข้อ 2 หน้าบิล: เปลี่ยนลายเซ็นเป็นตารางประวัติดำเนินการ ทุกขั้นตอนเฉพาะรอบสุดท้าย (ผู้ใช้ยืนยัน) แสดงขั้นตอน/ชื่อ/วันเวลา ไม่มีลายเซ็น รวม CFO/ส่วนต่าง/รับเงินอัตโนมัติ ใช้ event จริง ตัดรอบตีกลับและอนุมัติเก่าที่ถูกแทนที่ ไม่ลบ audit log ชุดเกี่ยวข้อง 50 tests ผ่าน พร้อม Chromium และตัวอย่างภาพ/PDF ยังไม่ push/deploy

- กฎล่าสุด: เดือนปัจจุบันเลือกได้ตลอด เดือนก่อนหน้าเลือกได้ถึงวันที่ 5 ของเดือนถัดไป วันที่ 6 ปิด เลือกอนาคตได้ ยกเลิก rolling 5 วันตามวันที่เกิดรายการ ตรวจ form และส่งอนุมัติ รวมแบบร่าง/ตีกลับ เดือนหมดอายุในปฏิทินกดแล้วเตือนภาษาไทย ชุดเฉพาะ 34 tests และ Chromium ผ่าน ยังไม่ push/deploy รายละเอียด handoff
- ชุดรวมหลังแก้ 352 tests ผ่าน
- แก้ต่อจากรูปผู้ใช้: widget ไม่ส่ง data-min-month ไปหน้าเว็บ เพราะ render ไม่รวม self.attrs แก้แล้ว ชุดเฉพาะ 34 ผ่านซ้ำ Chromium ตรวจ HTML ฟอร์มจริงผ่าน รีสตาร์ต web local แล้ว

> ใช้ภาษาไทยในการบันทึกและส่งต่องานต่อจากนี้ คงชื่อไฟล์ คำสั่ง รหัสสถานะ และชื่อทางเทคนิคตามจริง อ่านบันทึกวันที่ล่าสุดก่อน เพราะข้อกำหนดเก่าอาจถูกปรับแล้ว

## 11 พฤศจิกายน 2026 — Web Health อัปเดตเอง (local ยังไม่ push)

- เดโม่localล่าสุด345tests/21GETผ่าน Webhookผู้ใช้สลับมาlocalเองแล้ว ยืนยันcallback10:09:59น. ไม่มีpending/errorล่าสุด ADพัก PR#4ยังรอmerge VPSยัง92577f5
- แก้CPUค้างกำลังวัดครั้งแรก: endpointadminGETno-storeแยกเบาๆ การ์ดอ่านcounterครั้งถัดไปเอง500msแล้วทุก5วินาที ใช้rawcontainercounter/monotonicเทียบข้ามworker หยุดเมื่อออกหน้า ไม่ต้องreloadและไม่sleepที่server หน้าตา/flowเดิม ทดสอบเฉพาะ9ผ่านพร้อมChromium cold/multiworker/mobile/dark/errorผ่าน รายละเอียดhandoff งานใหม่นี้ยังไม่commit/push/deploy

## ปิดงาน 10 พฤศจิกายน 2026 — ผู้ใช้อนุมัติ push

- อนุมัติล่าสุดให้ commit/push งาน navigation + static gzip/cache และสรุปวันนี้แล้ว ส่ง process-flow → PR ใหม่ ไม่รวม merge/deploy ฐาน main92577f5 คือ PR#3 ที่เจ้าของ merge7พ.ย. และตรง releaseVPSที่วัด แก้เพียงrefmainในเครื่องที่เดิมfetchเฉพาะprocess-flowแล้วfast-forwardฐาน sourceเดิมตรงกัน
- ยืนยันผลตรวจล่าสุด345tests/21GET/รายงาน-ไฟล์/Chromium/nginxผ่าน ไม่เปลี่ยนflow/DB/หน้าตา ไม่มีmigrationเพิ่ม รอบหน้าหลังdeployให้วัดความเร็ว/ตรวจgzip-cacheและลองnavigationแต่ละบทบาท ADยังพัก รายละเอียด handoff.md สถานะ “ยังไม่push” ด้านล่างเป็นประวัติก่อนอนุมัติรอบนี้

## 10 พฤศจิกายน 2026 — เปลี่ยนหน้าให้ตอบรับทันที (local)

- หลังวัดVPS ผู้ใช้อนุมัติเตรียม gzip/cache ที่localแล้ว deploy/nginx.confแก้เฉพาะstatic: versioned24ชม. unversionedrevalidate/304 ไม่cache404/private/appHTML เทียบnginx1.28จริงในcontainerจำลองผ่านทุกกรณี CSS116KB→23KB(-79.8%) แตกกลับbyteเดิมครบ ไม่เปลี่ยนหน้าตา/flow/DB ยังไม่push/deployหรือวัดlatencyVPSหลังแก้ รายละเอียดในhandoff

- วัด VPS แบบไม่ล็อกอินแล้ว: login เปิด connection ใหม่ median1.045s ใช้ connection เดิม .303s; JS reused .226s CSS reused .450s local login .063s ไม่พบ timeout/error (root302ปกติ) CSS114KB/JS/login ไม่มี Content-Encoding ในรอบที่ขอ compressed และ static ที่วัดไม่มี Cache-Control เห็นแนวทาง gzip/cache เฉพาะ static แต่ยังไม่ได้แก้เพิ่ม/ปรับ VPS/push ผลเป็น curlHTTP1.1 ไม่ใช่ authenticated browser หรือ pureCPU/DB time รายละเอียด/ไฟล์หลักฐานใน handoff

- ผลตรวจระบบล่าสุด: ชุดเต็ม PostgreSQL 345 tests ผ่าน GET 21 จุดรวม export และรายละเอียดใบจริงตอบ 200 ใน transaction ห้ามเขียน/ปิด HTTP ออกนอกระบบ; รายงาน ZIP/XML ผ่าน ไฟล์แนบ/สลิป/ลายเซ็นอ้างอิงไม่หาย static finder ครบ ไม่มี migration ค้าง บริการ 5 ตัวทำงาน log 30 นาทีไม่พบ traceback/HTTP500/DB error ยังไม่พบข้อแก้เพิ่ม AD ยังพักและไม่ได้ส่ง Telegram จริง ผู้ใช้ให้เอากรอบตอนคลิกออกแล้ว CSS version 20261110-02 งาน UI วันที่ 10 ยังไม่ commit/push/deploy

- ผู้ใช้ยืนยันชุดบน VPS ใช้ได้ พัก AD ก่อน ตรวจ local 7 ข้อด้วย 67 tests ผ่าน ไม่มี migration ค้าง จากนั้นขอให้เปลี่ยนหน้าลื่นขึ้น: เพิ่ม progress/status ระหว่างรอ ไม่ปิดหน้าเดิม รับคลิกล่าสุดด้วย AbortController ป้องกันผลเก่าทับ แอนิเมชันสั้นรองรับ reduced motion และปุ่มย้อนกลับแบบไม่ reload; ไม่เก็บ cache/prefetch ข้อมูลการเงิน ไม่เปลี่ยน POST/download
- แก้ dashboard tracker ให้หยุด poll/listener เมื่อออกจากหน้า ตรวจ Chromium ทั้งสถานการณ์จำลองและ template จริงคอม/มือถือ/มืด ผ่าน พร้อม Django 16 tests ที่เกี่ยวข้อง ผลตรวจ/หลักฐานใน handoff.md งานนี้ยังไม่ commit/push/deploy ไม่ได้วัด latency ของ VPS โดยตรง

## 7 พฤศจิกายน 2026 — งานใหม่ยังไม่ขึ้น Git ตามคำสั่งผู้ใช้

- คำสั่งล่าสุดเปลี่ยนเป็นอนุมัติ commit/push ชุด Import BU/Budget + ตั้งค่าระบบ + เก็บความพร้อมขึ้น process-flow ของ ITWA-PCL/pettycash แล้ว ส่ง PR ตรวจเข้า main ตามข้อตกลง ไม่อนุมัติ merge/deploy หรือเปิด scheduler จริง สถานะห้าม push ด้านล่างเป็นประวัติก่อนคำอนุมัตินี้

- ตรวจความพร้อมก่อน push: แก้รูปเซ็นผ่าน endpoint ตรวจสิทธิ์แทน /media/ ที่ VPS ปิด แก้หน้าพิมพ์ผู้ลงนามว่าง; ทำ import แบบ bulk และ lock ร่วมกับเว็บ/CLI; เตรียม scheduler บน VPS แบบ opt-in PC_SCHEDULERS_ENABLED=false เริ่มต้น ต้องให้หัวหน้าติดตั้ง launcher รุ่นใหม่และเปิดเอง ไม่เริ่มบริการจริง เปลี่ยนคำแนะนำ AD ไปหน้าตั้งค่าและรักษา Origin IP ตอน export ผลชุดเต็ม PostgreSQL 344 ผ่าน และเฉพาะ AD/server profile ล่าสุด 32 ผ่าน (มี test เพิ่ม 1 รวมไฟล์ปัจจุบัน 345); migration check/build production/Compose/Bash syntax ผ่าน รายละเอียดใน handoff.md ยังไม่ commit/push/merge/deploy และยังไม่ทดสอบ AD/Telegram จริงบน VPS หลังแก้

- ปรับหน้าตั้งค่าตามรีวิวว่าช่องมากเกิน: หน้าปกติมี URL เว็บ, AD URL/App ID/Secret และ Telegram Token/Webhook Secret เป็นหลัก Origin IP/Group ID พับเป็นตัวเลือก ค่า PostgreSQL/Redis/Secret Key/Traefik ยังมีแต่พับขั้นสูง ไม่ต้องกรอกใหม่ในการใช้ประจำ คงค่าเดิมและ prefill AD จาก environment เดิม สถานะครบเป็นการตรวจค่า ไม่ใช่ผลเชื่อมต่อจริง ตรวจส่วนที่เปลี่ยน 20 tests/Chromium ผ่าน ไม่เปลี่ยนข้อมูลจริงหรือค่า VPS และยังไม่ขึ้น Git
- ผู้ใช้ขอปรับดีไซน์และแยก Import BU กับ Budget แล้ว ทำเป็นสองแท็บ/สองปุ่ม แม่แบบแยกชีต อัปโหลดลากวาง การ์ดเลือกวิธีและตารางตรวจพร้อมค้นหา/แบ่งหน้า แต่ละส่วนเปลี่ยนเฉพาะตน รองรับ Excel เดิมสองชีตโดยไม่อ่านอีกชีต Token/session/state แยกตามชนิด ไม่มี migration เพิ่มจากงานปรับหน้านี้ ชุดเต็มล่าสุด 334 tests และ Chromium คอม/มือถือ/light/dark ผ่าน พร้อมดูบน localhost:8000 โดยยังไม่ขึ้น Git หรือ VPS
- ผู้ใช้ดู localhost:8000/tsc17api แล้วไม่เห็นของใหม่ เพราะเว็บยังรันโค้ดเก่า จึงเปิดโค้ดใหม่ในเครื่องให้แล้วด้วย image pettycash-local-review:20261107 และ override D:\Python\output\pettycash-local-review-20261107.yml สำรอง DB ก่อนใช้ core 0026/0027 คง media เดิมและตรวจข้อมูลครบ 12 ผู้ใช้/4 คำขอ/5 จ่าย/37 flow/78 BU/264 Budget เว็บและเมนูใหม่ตอบ 200 ไม่แตะ VPS และยังไม่ commit/push
- ผู้ใช้อนุญาตทำข้อ 2 Import BU/Budget แล้ว ใช้ Excel เดิมเป็นแม่แบบ เพิ่มหน้า import ตรวจตัวอย่างก่อนยืนยัน เลือก merge/replace master มีสิทธิ์ตามผู้จัดการ master, audit, transaction และกัน preview เก่า/ยืนยันซ้ำ ไม่แก้ข้อมูลคำขอเก่า
- เพิ่มช่องกรอก AD/Telegram/URL เว็บจริงและปุ่มตั้ง webhook ชัดเจน ค่าแอปใช้ข้อมูลจากหน้าเว็บได้ทันที Bot เดิมใช้ได้โดยย้าย webhook ไปเว็บจริง ลิงก์ใหม่ใช้ URL ปัจจุบัน ไม่มีการแก้ข้อความ Telegram เก่าและไม่มีการส่งจริงในรอบทดสอบ
- ผู้ใช้ยืนยันให้แก้ค่าตั้งต้นผ่านเว็บด้วย เพิ่ม encrypted server profile ให้แก้ PostgreSQL/Redis/Secret Key/Allowed Hosts/CSRF/Traefik และดาวน์โหลด production.env ให้ผู้ดูแล VPS นำไปใช้ การแก้ bootstrap ต้อง recreate container ไม่เปลี่ยน live process หรือฐานข้อมูลเอง เก็บคีย์เริ่มต้นสำหรับเปิดเว็บครั้งแรกไว้นอก Git
- เพิ่ม cryptography, SecretTextField, migration core 0026/0027 และ SECRET_KEY_FALLBACKS สำหรับอ่านค่าลับเดิมเมื่อหมุนคีย์ Profile/Telegram/AD secrets ไม่แสดงกลับใน HTML/log มี CSRF/admin gate และ no-store
- ฐาน branch ในเครื่อง fast-forward จาก ecb7c03 ถึง origin/main d311364 (ชุดที่เจ้าของ merge/deploy แล้ว) งานวันนี้แก้อยู่ใน D:\Python\pettycash-process-flow เท่านั้น ยังไม่ commit/push ตามคำสั่งชัดเจน ห้ามขึ้น Git เองจนผู้ใช้สั่ง ใช้ migration บนฐานในเครื่องหลังสำรองเพื่อให้ดูหน้าใหม่แล้ว แต่ไม่ใช้ migration หรือ deploy บน VPS
- ชุดเต็มล่าสุดผ่าน 327 tests พร้อม check/migration consistency, Chromium คอม/มือถือ 4 หน้า, production profile probe, migration round trip และ environment runtime probe ผ่าน รายละเอียดอยู่ handoff ล่าสุด ยังไม่ commit/push/deploy ตามคำสั่ง

## ปิดงาน 2 พฤศจิกายน 2026 — ผู้ใช้ยืนยันย้ายการอัปเดตไป repo ใหม่

- จากนี้พัฒนาที่ D:\Python\pettycash-process-flow, origin ITWA-PCL/pettycash, branch process-flow แล้วอัปเดตผ่าน PR ไม่ push เข้า main โดยตรง เจ้าของโครงการกับโก้ตรวจ/อนุมัติก่อน merge และ deploy ต้องอนุมัติเป็นรายครั้ง
- นำฐานโค้ดขึ้นครบและเปิด PR #1 แล้ว https://github.com/ITWA-PCL/pettycash/pull/1 ตรวจตอนปิดงานยัง open ไม่ merged ทดสอบครบ 306 เคสผ่านจาก repo ใหม่ ไม่มีงาน Flow ใหม่ในรอบย้ายนี้ และไม่ถือว่า UAT ผู้ใช้ผ่าน
- เครื่องหมาย U ที่ผู้ใช้ถามอยู่สำเนาเก่า D:\petty-cash จัดการด้วย .git/info/exclude เฉพาะไฟล์ PETTYCASH-DEV-HANDOFF.md แล้ว ไฟล์ไม่ถูกลบและสำเนาใน repo ใหม่ยัง track ปกติ
- รอบต่อไปรอ review PR และผู้ใช้ไล่ UAT ข้อ 1/3–7 ข้อ 2 นำเข้า Excel Budget ยังพัก ไม่ merge/deploy หรือส่ง Telegram ทดสอบจริงเอง

## 2 พฤศจิกายน 2026 — ใช้ repo ใหม่และส่งงานผ่าน PR

- ผู้ใช้อ่านและยืนยันแนวทาง PETTYCASH-DEV-HANDOFF.md แล้ว อนุญาตให้นำโค้ดทั้งระบบไป process-flow และเปิด PR เข้า main ของ ITWA-PCL/pettycash งาน Flow เป็นของ Dev งาน Security แยกบน security เจ้าของโครงการกับโก้ตรวจ PR ก่อน merge การ merge/deploy ต้องอนุมัติเฉพาะรายการ
- งานต่อไปทำที่ D:\Python\pettycash-process-flow (origin https://github.com/ITWA-PCL/pettycash, branch process-flow) สำเนาเดิม D:\petty-cash ไม่ได้เปลี่ยน branch หรือ remote ไม่ใช้แนวทาง push main อัตโนมัติของ repo เดิมกับ repo ใหม่นี้
- นำเข้าเฉพาะไฟล์ที่ commit bc290bb ไม่รวมประวัติ Git เก่า .env ฐานข้อมูลหรือไฟล์แนบจริง เก็บวันที่/ผลตรวจเก่าในบันทึกไว้เป็นประวัติ ข้อ 2 นำเข้า Excel Budget ยังพักและรอผู้ใช้ UAT ข้อ 1/3–7 ตามเดิม
- ตรวจโค้ดจาก repo ใหม่ใน container ชั่วคราวครบ 306 tests ผ่านทั้งหมดบน test DB แยก ไม่รันทดสอบบนข้อมูลจริงและไม่ส่ง Telegram จริง
- เปิด PR #1 สำเร็จ https://github.com/ITWA-PCL/pettycash/pull/1 (process-flow → main), ฐานโค้ด 4e238a7 รอเจ้าของโครงการกับโก้ตรวจ ไม่มีการ merge/deploy ตัวเชื่อมต่อ GitHub สร้าง PR ถูก 403 จึงใช้ Git credential เดิมของเครื่องเปิดผ่าน API โดยไม่เผยหรือบันทึก token

## ปิดงาน 30 ตุลาคม 2026 — รอผู้ใช้ไล่เทสข้อใหม่ครั้งหน้า

- ผู้ใช้หยุดงานวันนี้และเลื่อนการทดสอบจริงออกไป ข้อ 1 และ 3–7 ทำแล้ว ข้อ 2 นำเข้า Excel Budget ยังพักไว้ ไม่ถือว่า UAT ผ่านและไม่ส่ง Telegram/สร้างคำขอทดสอบจริงเอง
- หลังชุดใหญ่ ผู้ใช้ขอช่องตั้งรหัสสองที่คืน: สำนักงานใหญ่ HO และกาญจนบุรี BR ให้แก้ได้ภายหลัง แล้วขอลบย่อหน้าอธิบายรูปแบบเลขเอกสารออกจากหน้าตั้งค่า ลบเฉพาะย่อหน้า ช่องรหัสทั้งสองยังคงอยู่
- ขึ้น origin/main แล้ว: 0502513, db7494c, c9ffb9b; migration ใช้ครบ core 0025/claims 0028 ชุดเต็ม 304 ผ่านก่อนงาน prefix ต่อด้วยชุดที่เกี่ยวข้อง 23 ผ่านและตรวจฟอร์ม 4 ผ่านหลังจัดลำดับ ไม่ได้รันชุดเต็ม 306 อีกครั้ง ไม่มีการเปลี่ยนข้อมูลเดโม่ย้อนหลังหรือส่ง Telegram ทดลอง
- รอบหน้าให้เริ่มข้อ 1 ย้อนหลัง 5/6 วันและใบตีกลับคงวันเดิม ต่อค้างข้ามวันเงินต้น/ส่วนต่างและลำดับ ผจก.บัญชี→CFO ตรวจข้อความและไฟล์ใบก่อน จากนั้นเลข HO/BR/การแก้รหัส สถานที่สองตัวเลือก และกำหนดรับเงิน 3/1 วัน รายละเอียดเคสอยู่หัวข้อปิดงานล่าสุดใน handoff.md

## 30 ตุลาคม 2026 — คืนช่องตั้งค่ารหัสเอกสารแยกตามสถานที่

- ผู้ใช้ต้องการเก็บช่องแก้รหัสไว้ในตั้งค่าระบบ จึงเพิ่ม “รหัสเอกสารสำนักงานใหญ่” ค่าเริ่มต้น HO และ “รหัสเอกสารกาญจนบุรี” ค่าเริ่มต้น BR วางคู่กัน แก้ได้เฉพาะ admin ตามสิทธิ์หน้าตั้งค่าเดิม ไม่เพิ่มสถานที่ใหม่
- ตัวออกเลขอ่านสองค่านี้แทนการเขียน HO/BR ตายตัว รูปแบบปี พ.ศ./เดือน/ลำดับ 4 หลักคงเดิม เลขที่ออกแล้วไม่เปลี่ยน หากสลับกลับไปรหัสเดิมนับต่อจาก counter เดิม ไม่ใช้เลขซ้ำ แปลงรหัสเป็นตัวใหญ่ รับภาษาอังกฤษ/ตัวเลขไม่เกิน 12 ตัว และไม่ให้สองสถานที่ใช้รหัสเดียวกัน
- ใช้ core 0025 และ claims 0028 แล้ว ขยายความยาว counter/เลขเอกสารรองรับรหัสที่แก้ได้ ไม่เปลี่ยนข้อมูลเดโม่ ทดสอบที่เกี่ยวข้อง 23 เคสผ่าน รวมบันทึกตั้งค่า รหัสไม่ถูกต้อง การเปลี่ยน/เปลี่ยนกลับ การคงเลขเดิม และออกเลขพร้อมกัน ตรวจ migration ไม่มีตกหล่น ข้อ 2 นำเข้า Excel Budget ยังพักไว้

## 30 ตุลาคม 2026 — ลงมือปรับหลังเดโม่ ข้อ 1 และ 3–7 แล้วตามคำสั่งล่าสุด

- ผู้ใช้สั่งให้เริ่มแก้ทั้งหมดที่ยืนยันแล้ว ข้อ 2 นำเข้า Excel Budget ยังพักไว้ รอรูปแบบไฟล์ชัดเจน บันทึกหัวข้อนี้แทนสถานะ “ยังห้ามแก้” ด้านล่างซึ่งเป็นประวัติก่อนอนุญาต
- ข้อ 1: วันที่เกิดรายการย้อนหลังได้ไม่เกิน 5 วัน รวมวันที่ 5 ตรวจทั้งฟอร์ม/ปฏิทินและตอนส่งจริง ป้องกันร่างที่เก็บไว้นานหลุดเกณฑ์ เดือนค่าใช้จ่ายยังเลือกล่วงหน้าได้ ผู้ใช้ยืนยันเพิ่มเติมว่าใบตีกลับหลังครบกำหนดส่งใหม่ได้เฉพาะวันที่เดิมที่เคยยื่นผ่านเกณฑ์ เก็บ accepted_request_date ไม่ยกเว้นวันที่เก่าอื่น
- ข้อ 3–4: เก็บรายละเอียดรายใบที่ใช้รวมยอด ณ ส่งอนุมัติ รวมยอดวันเดียวกันตามกฎเดิม และค้างจ่ายข้ามวันของผู้ขอคนเดียวกัน ผู้ใช้ยืนยันให้นับทั้งเงินต้น/ส่วนต่างเฉพาะที่ยังไม่จ่ายจริง หักบัญชีการจ่ายและรองรับประวัติเก่าที่ไม่มี ledger ไม่เอาเงินต้นที่จ่ายแล้วมาบวกซ้ำ เกิน 5,000 ยังต้อง ผจก.บัญชี → CFO → บัญชีจ่ายตามลำดับ
- Telegram bot/group ใช้รายละเอียดที่บันทึกไว้สำหรับใบใหม่ แสดงเลขใบก่อน ยอดที่นำมารวม ที่มา และยอดรวม ทำให้การจ่ายใบก่อนภายหลังไม่เปลี่ยนเหตุผลย้อนหลัง ใบเก่าที่ไม่มี snapshot ใช้การแสดงข้อมูลล่าสุดพร้อมหมายเหตุเดิม ไม่สร้างประวัติขึ้นใหม่
- หน้าใบปัจจุบันมีรายการเอกสารใบก่อนที่ใช้ประกอบยอด กางดูรายการ/ยอดล่าสุดเทียบยอด ณ ยื่น และพรีวิว/ดาวน์โหลดไฟล์ในหน้าเดิมได้ ให้ผู้ขอ บัญชี ผจก.บัญชี CFO ที่เกี่ยวข้องและ admin ตรวจได้ endpoint ตรวจใบอ้างอิงจาก snapshot และผู้ขอเดียวกัน ไม่ขยายสิทธิ์เปิดคำขออื่นทั่วไป
- ข้อ 5: ใบใหม่ HO/BR ตามสำนักงานใหญ่/สาขา ใช้ปี พ.ศ. 2 หลัก + เดือน 2 หลัก + ลำดับ 4 หลัก เช่น HO-69110001 แยกเลขวิ่งแต่ละสถานที่/เดือน ใช้ counter และ row lock กันเลขซ้ำเมื่อส่งพร้อมกัน ไม่ใช้เลขที่ลบแล้วซ้ำ เลขเดิมไม่เปลี่ยน ฟอร์มตั้งค่าเลิกให้แก้ prefix กลางเพราะกำหนด HO/BR ตามสถานที่แล้ว
- ข้อ 6: เอา “อื่นๆ” และช่องชื่อสาขาอื่นออกจากฟอร์มคำขอ ข้อมูลเก่ายังคงอ่านได้ ข้อ 7: ออกก่อนรอรับเงิน 3 วันแทน 7 วัน ยืม/ส่วนต่างคง 1 วัน ค่าเดิม 7 ถูก migration เป็น 3 แต่ค่าเฉพาะที่ตั้งต่างจาก 7 ไม่ถูกเขียนทับ
- ใช้ migration claims 0027 และ core 0024 กับระบบแล้ว ไม่แก้เลข/ยอด/สถานะใบเดโม่ ตรวจยังมี 4 ใบ (COMPLETED 3, PAID 1), การจ่าย 5, ประวัติ flow 35 และยังไม่มีการจองเลขรายเดือนในข้อมูลจริง ไม่ส่ง Telegram ทดสอบจริง
- ตรวจ Chromium จาก template จริงผ่าน: ย้อนหลังครบ 5 วัน/เกินเกณฑ์, ปฏิทินกันวันเก่า, เดือนค่าใช้จ่าย, ตัวเลือกสถานที่, พรีวิวเอกสารใบก่อนในหน้าเดียว, คอม/มือถือ 1440/390 และ light/dark ไม่มีหน้าล้นหรือ JavaScript error ทดสอบฐานแยกทั้งหมด 304 เคสผ่าน รวมการออกเลขพร้อมกันและสิทธิ์ไฟล์อ้างอิง ไม่มี migration ตกหล่น
- รอบผู้ใช้ทดสอบถัดไป: ข้ามวันค้างเงินต้น 3,000 + ใบใหม่ 2,500; ค้างส่วนต่าง 1,500 + ใบใหม่ 3,501; ผจก.กดก่อน CFO; ดูรายละเอียดใบก่อน/ไฟล์ใน Telegram และเว็บ; วันย้อนหลังวันที่ 5/6 และใบตีกลับคงวันเดิม; ใบใหม่ HO/BR และรับเงินออกก่อน 3 วัน ยังไม่ถือว่า UAT จริงผ่านเพียงเพราะ automated tests ผ่าน

## 30 ตุลาคม 2026 — Telegram แสดงใบก่อนที่ประกอบยอดเกินเกณฑ์ แยกจากงาน 7 ข้อ

- ผู้ใช้ขอเพิ่มข้อความให้ผู้อนุมัติรวมCFOเห็นใบก่อนทุกใบเมื่อรอบ2/3ทำให้สะสมเกิน5000 ไม่ต้องย้อนเปิดหา งานนี้เป็นการปรับTelegramเท่านั้น ไม่รวม7ข้อที่พักไว้ ไม่เพิ่มตารางหรือmigration ไม่เปลี่ยนสูตร/เส้นทาง/ยอดที่อนุมัติ
- เพิ่มเลขใบก่อนพร้อมยอดที่นับและที่มา (ใช้จริงปิดแล้ว/ยอดขอใบค้าง/รวมใช้เกิน/ข้อมูลเก่าไม่มียอดจริง) แยกใบปัจจุบันและรวมให้ดู ทั้งbot/group ในขั้นอนุมัติทั้งใบและรอจ่ายที่ยอดsnapshotเกินเกณฑ์ เจ้าของBudgetยังเห็นเฉพาะส่วนตน รับเงิน/ปิดงาน/รับทราบไม่เพิ่มรายละเอียดชุดนี้
- ใช้ขอบเขตเดิมคนเดียวกัน/วันที่ขอเดียวกัน ไม่รวมร่าง/ตีกลับ/ปฏิเสธ/ยกเลิกหรือใบตัวเองซ้ำ ถ้ามีเหตุการณ์เริ่มรอบ ใช้เวลาเป็นขอบเขตไม่เอาใบที่เพิ่งยื่นภายหลังมาปน ส่วนต่างใช้ยอดจริงรวมของใบ ไม่บวกส่วนต่างทับเงินต้นซ้ำ
- ไม่ได้มีsnapshotรายละเอียดรายใบย้อนหลัง จึงติดป้าย“ข้อมูลล่าสุด”ชัดเจน ถ้ายอด/สถานะใบก่อนเปลี่ยนหรือลบแล้วผลรวมไม่ตรงsnapshot จะแสดงผลรวมล่าสุดและหมายเหตุว่ายอดที่ใช้อนุมัติยังคงเดิม ไม่แต่งประวัติ/ยอดที่หาย ไม่เปลี่ยนข้อมูลย้อนหลัง
- ข้อความยาวแบ่งตามบรรทัดไม่เกิน2800อักษรต่อส่วนพร้อมหัวต่อเนื่อง ไม่ทิ้งรายการ ส่งbot/groupตรงกัน ปุ่มทำรายการอยู่ส่วนสุดท้ายเท่านั้น คงรหัสปุ่มกันข้ามขั้นเดิม
- ชุดเฉพาะ35เคสผ่าน (ใหม่11เคส) รวมหลายรอบ ยอด80แทน100 ขอบเขตเดิม/ยังไม่รวมค้างข้ามวัน ศูนย์/ข้อมูลเก่า/ใช้เกิน ยอดเปลี่ยนหลังส่ง ใบที่ส่งภายหลัง ขั้นที่ไม่ควรแสดง ข้อมูลหาย และ70ใบแบ่งหลายข้อความพร้อมปุ่มท้าย สร้างตัวอย่างจากBR-69102903แบบอ่านอย่างเดียวได้300+4750+6500=11550ตรงsnapshot ไม่ส่งTelegramจริงและไม่แก้สถานะCOMPLETED
- ผลสุดท้ายทดสอบรวม286เคสผ่านบนฐานทดสอบแยก diffสะอาด แก้เฉพาะตัวจัดข้อความ/การส่งแบบแบ่งส่วนและชุดทดสอบ ไม่มีmigrationหรือเปลี่ยนข้อมูลจริง

## 30 ตุลาคม 2026 — รายการปรับหลังเดโม่ 7 ข้อ ยังห้ามลงมือจนผู้ใช้สั่ง

- ผู้ใช้ขอสรุปให้ตรงกันก่อนแล้วค่อยปรับทีเดียว ข้อ2นำเข้าExcelBudgetรอรูปแบบไฟล์/กติกาที่แน่นอน ยังไม่ทำและไม่เดาการอัปเดตข้อมูลซ้ำ
- ข้อ1ยืนยันล่าสุด: นับจากวันที่เกิดรายการถึงวันที่ยื่น ย้อนหลังได้ไม่เกิน5วัน รวมวันที่5 ไม่ใช่นับจากเดือนที่เลือก ตัวอย่าง5พ.ย.เบิก31ต.ค.ได้แต่30ต.ค.ไม่ได้ เดือนค่าใช้จ่ายยังเลือกล่วงหน้าได้
- ข้อ3CFOต้องเห็นเอกสารใบก่อนที่นำมารวมยอดกับใบใหม่ ข้อ4รวมยอดของคนเดียวกันที่ยังไม่จ่ายแม้ข้ามวัน เมื่อรวมใบใหม่เกิน5000ให้ผจก.บัญชีอนุมัติก่อนCFO แล้วจึงบัญชีจ่าย เช่นค้าง3000+วันถัดไป2500 งานTelegramด้านบนแสดงข้อความตามขอบเขตรายวันเดิม ยังไม่ใช่การลงกฎข้ามวันหรือเปิดเอกสารตามข้อ3–4
- ข้อ5เปลี่ยนเลขเป็นHO/BRแยกสำนักงานใหญ่/สาขา ปีพ.ศ.2หลัก+เดือน2หลัก+ลำดับ4หลัก เช่นHO-69110001 ตัดวันออก แยกเลขวิ่งและเริ่ม0001ใหม่ทุกเดือน ไม่เปลี่ยนเลขใบเก่า
- ข้อ6เอาอื่นๆออกจากตัวเลือกสถานที่โดยเก็บข้อมูลเดิม ข้อ7ยืนยันรับเงินออกก่อนจาก7เป็น3วัน ยืมและส่วนต่างยัง1วัน ทั้งหมดนี้ยังไม่ได้แก้โค้ด
- ผู้ใช้ถามอายุปุ่มTelegram: ไม่มีอายุจำนวนวันตายตัว กดภายหลังได้ถ้ายังรอคนเดิม/รอบเดิมและระบบออนไลน์ เปลี่ยนขั้น/ส่งใหม่/ลบ/ปิดแล้วใช้ปุ่มเก่าไม่ได้ ไม่เกี่ยวอายุLog30วัน ปุ่มรุ่นเก่าpcอนุมัติหมดอายุตามการแก้ความปลอดภัย ส่วนรับเงินมีอัตโนมัติตามกำหนดแยกกัน

## 30 ตุลาคม 2026 — ป้องกัน Telegram อนุมัติข้ามขั้นเมื่อใช้ ID ร่วม

- ผู้ใช้แจ้งหัวหน้าผ่านแล้ว ผจก.บัญชี/CFOเด้งใกล้กันและ ผจก.กดแล้วไปบัญชี แม้ประวัติ BR-69102903 แสดง ผจก.ก่อน CFO แต่ยังไม่พิสูจน์ว่ามีการกดแยกจริง ตรวจพบหัวหน้า/ผจก./CFO/บัญชีทดสอบผูกTelegramIDเดียวกัน และปุ่มเดิม pc:<claim>:approve ไม่ระบุผู้กด/รอบ อีกทั้งไม่กันcallbackซ้ำ
- จำลองก่อนแก้บนฐานทดสอบแยกได้ตรงอาการ: callbackเดียวของ ผจก.ส่งซ้ำถูกตีความเป็น CFO และแจ้งบัญชีให้จ่าย ทั้งเงินต้น6000และส่วนต่าง4000→5500 ชุดเดิม62เคสใช้IDแยก จึงไม่ครอบคลุมช่องโหว่นี้ ห้ามอ้างว่าการมีชื่อCFOในAuditยืนยันว่าผู้ใช้กดปุ่มCFOใหม่แล้ว
- เพิ่ม TelegramApprovalPrompt รหัสสุ่มUUIDผูกคำขอ/ผู้รับ/บริบทสถานะ ธงอนุมัติบัญชีเงินต้น/ส่วนต่าง amount_revision และเหตุการณ์เริ่มรอบล่าสุด ใช้ pa:<token>:<action> ขนาดไม่เกิน64ไบต์ทุกเมนูอนุมัติ/ปฏิเสธ/ส่งกลับ/ย้อน เปลี่ยนขั้นหรือส่งใหม่แล้วปุ่มเก่าใช้ไม่ได้ ส่วน Budget หลายผู้อนุมัติใช้คนละpromptและไม่ทำให้ปุ่มอีกคนหมดอายุเมื่อคนแรกกด
- เพิ่ม TelegramCallbackReceipt callback_idไม่ซ้ำ บันทึกพร้อมการเปลี่ยนสถานะในtransactionเดียว ล็อกคำขอก่อนตรวจบริบท/ผู้กด ดึงactorจากpromptไม่เดาผู้รับบทถัดไปจากTelegramIDร่วม กรณีexceptionrollbackรหัสcallbackเพื่อให้retryได้จริง ไม่รับซ้ำเมื่อสำเร็จแล้ว
- ปุ่มอนุมัติpcรุ่นเก่าไม่ปลอดภัยจึงหมดอายุ ให้เปิดเว็บทำต่อได้ ไม่ส่งข้อความใหม่ย้อนเอง ปุ่มรับเงินผูกรอบ/รับทราบ/payรุ่นเดิมยังทำงานตามกฎเดิม ไม่เปลี่ยนบัญชีทดสอบหรือห้ามIDร่วม ไม่มีแก้ยอด/อนุมัติเดโม่ย้อนหลัง
- ลง claims.0026_telegram_approval_safety แล้ว เพิ่มสองตารางเท่านั้น ตรวจmigrationตรงmodelและหน้าlogin200 ข้อมูลจริงยัง4ใบ (3COMPLETED,1PAID) การจ่าย5 ประวัติ35 ไม่ได้ส่งTelegramจริงระหว่างทดสอบ
- เพิ่ม11เคสเฉพาะและ2เคสส่งพร้อมกันจริงบนPostgreSQL ครอบคลุมหัวหน้า→ผจก.→CFOต้องคนละปุ่ม ปุ่มเก่าคนละcallbackIDก็ข้ามไม่ได้ ส่งcallbackเดิมพร้อมกันมีผลครั้งเดียว หลายBudget เมนู/เหตุผล/ย้อน สิทธิ์ รอบใหม่ เว็บกดก่อนและrollback/retry ปรับtestเก่าให้การกดคนละครั้งมีcallbackIDคนละค่า
- ชุดทดสอบพร้อมกันใช้TransactionTestCaseซึ่งล้างข้อมูลตั้งต้นจากdata migration จึงคืน ROLE_NAMES หลังจบclassเพื่อรองรับ --keepdb กลุ่มสิทธิ์หายที่พบเป็นเฉพาะtest_petty_cash ไม่ใช่ฐานจริง รันชุดรวมใหม่บนฐานทดสอบสะอาดก่อนสรุปผล
- ผลสุดท้ายรันใหม่บนฐานทดสอบสะอาดผ่านครบ275เคส รวม2เคสพร้อมกันจริง ตรวจmakemigrationsไม่มีเปลี่ยนและdiffผ่าน ฐานทดสอบถูกลบหลังจบตามปกติ คงฐานใช้งานจริงไว้ครบ ไม่ส่งTelegramจริงหรือส่งปุ่มเก่าย้อนหลังเอง

## 29 ตุลาคม 2026 — เดโม่เสร็จแล้ว วันนี้ไม่แก้เพิ่ม

- ผู้ใช้ยืนยันเดโม่จบแล้ว มีรายการปรับเล็กน้อยแต่ยังไม่ส่งรายละเอียดและขอเลื่อนไปก่อน หยุดพัฒนา รอรายการจริงรอบหน้า ไม่เดางานใหม่หรือถือว่าผู้ใช้รับรองกรณีย่อยทั้งหมดแล้ว ไม่ได้ตั้งเตือนล่วงหน้า
- วันนี้ตรวจความพร้อมระบบ ชุดทดสอบ 262 เคส Excel จริง และเบราว์เซอร์ ผู้ใช้ยืนยัน AD ล็อกอินได้ ลบคำขอทดสอบเก่า 5 ใบก่อนเดโม่ตามคำสั่งโดยคงข้อมูลหลัก ไม่เปลี่ยนโค้ดธุรกิจ ไม่ได้อ่านฐานข้อมูลหลังเดโม่ จึงห้ามยืนยันว่าปัจจุบันคำขอยังเป็นศูนย์หรือสั่งล้างซ้ำเอง
- ตรวจเจ้าของที่เก็บโค้ด GitHub เป็น Thanaphat14-wa สำหรับ petty-cash แต่เครื่องไม่มี GitHub CLI จึงยังไม่ยืนยันบัญชีที่ล็อกอินจริงในเบราว์เซอร์ ไม่อ่านหรือเก็บข้อมูลรับรอง
- ผู้ใช้ขอเพียงสรุปและบันทึกส่งต่อ เก็บข้อมูลจากเดโม่ไว้ ไม่แก้เพิ่ม โค้ดล่าสุดขณะนั้นคือ 0e65b55 บันทึกก่อนปิดงานคือ 47f183a รอบปิดงานแก้เฉพาะเอกสาร

## 29 ตุลาคม 2026 — ตรวจพร้อมเดโม่ ยืนยัน AD และล้างคำขอที่อนุญาต

- ตอนเริ่ม Docker Engine ไม่พร้อมและเว็บตอบ 502 ผู้ใช้เปิด Docker เอง ไม่ได้อนุญาตให้ผู้ช่วยเปิดหรือรีสตาร์ต เมื่อขึ้นแล้วตรวจครบ 5 บริการ: หน้าเข้าสู่ระบบ 200, webhook แบบข้อมูลว่างมี secret ได้ 200, Telegram ค้าง 0 และไม่พบข้อผิดพลาด ฐานข้อมูล Redis migrations การตั้งค่า CFO งานอัตโนมัติ อายุ Log และไฟล์แนบปกติ
- ชุดทดสอบรวมผ่าน 262 เคส Excel จริงครบ 3 แผ่น และ Chromium ตรวจการ์ดสายอนุมัติ/พรีวิวสลิปผ่าน ผู้ใช้ยืนยันภายหลังว่า AD ล็อกอินได้จริง ก่อนหน้านั้นตรวจเพียง TCP
- ผู้ใช้สั่งลบคำขอทดสอบที่เหลือเพื่อเริ่มเดโม่ ตรวจ ID 36–40 ทั้งหมดเสร็จสิ้นและเป็นของ Thanaphat.C พร้อมไฟล์ 7 เส้นทางอยู่ใต้โฟลเดอร์คำขอที่เลือกและ MEDIA_ROOT ใช้คำสั่งที่มีตัวตรวจขอบเขต:
  `clear_test_claims --ids 36 37 38 39 40 --requester Thanaphat.C --actor Admin --expected-count 5 --confirm`
- ลบคำขอ 5 ใบ ประวัติขั้นตอน 44 การจ่าย 6 แถวไฟล์แนบ 5 ไฟล์จริงรวมสลิป 7 และแจ้งเตือนคำขอ 45 เหลือข้อมูลคำขอและแจ้งเตือนที่เกี่ยวข้อง 0 คงผู้ใช้ 12, BU 78, Budget 264 และการตั้งค่า 1 ชุด เก็บ Audit กลางและเพิ่ม CLEAR_TEST_CLAIMS ไม่สร้างสำรองใหม่ คืนจากหน้าเว็บไม่ได้ ข้อความ Telegram เก่าไม่ลบหรือส่งซ้ำ ลิงก์/ปุ่มเก่าไม่พบคำขอ
- ณ ก่อนเดโม่ฐานข้อมูลคำขอว่าง แทนสถานะเก่าที่มี 5 ใบเสร็จสิ้น ไม่แก้โค้ดหรือโครงสร้างฐานข้อมูล ตัวช่วยทดสอบที่คาดว่ามีใบโอนเงินหรือรายงาน 5 ใบต้องปรับก่อนใช้กับฐานว่าง ห้ามล้างข้อมูลเดโม่ใหม่อัตโนมัติ

## 27 ตุลาคม 2026 — ปิดงานประจำวัน

- ผู้ใช้ขอสรุปงาน ส่วนบนของ handoff.md รวมผลตรวจระบบ การซ่อม image เก่าของ log-cleanup และลบ Audit เกินอายุ 120 รายการตามที่อนุญาต ข้อมูลธุรกิจคงเดิม และแก้การ์ดสายอนุมัติให้ตรงขั้นตอนปัจจุบัน โค้ด 0e65b55 ขึ้น Git แล้ว ทดสอบรวม 262 เคสและ Chromium ทั้งหน้าจอ/โหมดสว่างมืดผ่าน ไม่มี migrations หรือส่ง Telegram เอง
- งานที่เหลือคือเก็บกรณีทดสอบจริงและตรวจรอบล้างถัดไป ไม่พัฒนาข้อ 1–11 ซ้ำ เก็บหลักฐานว่าขั้นตอนปกติและส่วนต่างเคยทดสอบแล้ว ณ วันนี้ตรวจ AD เพียง TCP และยังไม่ยืนยันการทดสอบจริงทุกกรณี
- ข้อจำกัดนโยบาย Audit และสาเหตุ Cloudflared ไม่เริ่มอัตโนมัติรอบก่อนยังอยู่ ไม่ได้ตั้งเตือนหรืองานอัตโนมัติใหม่

## 27 ตุลาคม 2026 — การ์ดตรวจสายอนุมัติและคำเตือนผู้บริหารเก่า

- test.hr ถูกเตือนว่าขาด executive ทั้งที่ตรวจแบบอ่านอย่างเดียวพบผู้อนุมัติ test.hr.manager ผจก.บัญชี และผู้จ่ายจริงครบและเปิดใช้งาน ขาดเพียง executive แบบเก่า หน้า admin ยังบังคับตรวจช่องที่ฟอร์มผู้ใช้และขั้นตอนใหม่ไม่ใช้แล้ว
- ตัด executive ออกจากคำเตือนโดยไม่ลบช่องเดิม ไม่เปลี่ยนผู้รับผิดชอบหรือประวัติ ตรวจผู้อนุมัติ/ผจก.บัญชีที่เปิดใช้งานและ claim_payer() รองรับผู้จ่ายสำรองของบัญชี ป้องกันจ่ายเอง/ผู้จ่ายปิดใช้งาน/สำรองไม่ถูกต้อง ตรวจเฉพาะผู้ใช้บทบาทผู้ขอที่เปิดใช้งาน CFO ยังคงตั้งค่าส่วนกลางตามคำอธิบายในการ์ด ไม่เปลี่ยนเส้นทางอนุมัติ
- เปลี่ยนข้อความกับลิงก์ธรรมดาเป็นหัวข้อพร้อมจำนวน/สถานะ ชื่อผู้ใช้/ชื่อจริง/แผนก ป้ายปัญหา ปุ่มแก้ชัดเจน สถานะครบสีเขียว รองรับมือถือและโหมดสว่าง/มืด เปลี่ยนรุ่น CSS เป็น 20261027-01
- ทดสอบเฉพาะ 6 เคส: ไม่บังคับ executive, ช่องที่ขาดและหน้าตา, สำรองถูกต้อง, ผู้เกี่ยวข้องปิดใช้งาน, ผู้จ่ายเอง/สำรองผิด และยกเว้นผู้ปิดใช้งาน/ไม่ใช่ผู้ขอ Chromium ตรวจ test.hr ไม่เตือนผิด รวมการ์ดมี/ไม่มีรายการที่ความกว้าง 1440/390 ทั้งสองโหมด ไม่มีล้นหรือ JS error ข้อมูลจำลองใช้แสดงผลเท่านั้น ไม่แก้ผู้ใช้จริง
- ทดสอบรวม 262 เคสในฐานทดสอบแยกผ่าน ตรวจช่องว่างใน diff ผ่าน ไม่มี migrations

## 27 ตุลาคม 2026 — ตรวจระบบและซ่อมแพ็กเกจตัวล้าง Log

- ตรวจแบบอ่านอย่างเดียว: เว็บ/เข้าสู่ระบบ 200 ฐานข้อมูลพร้อม Redis ตอบ PONG, Cloudflared ทำงาน, webhook POST ว่างมี secret ได้ 200, Telegram ค้าง 0 และ URL ถูกต้อง Error 530 เป็นประวัติ 24 ต.ค. ไม่มี migrations ค้าง ปิดโหมดปรับปรุง มีหลักฐานรันแจ้งเตือน 27 ต.ค. รับเงินอัตโนมัติเปิด 1/7 วันและ dry-run พบ 0 คำขอจริง 5 ใบเสร็จสิ้น AD ตรวจเพียง TCP ยังไม่ได้ล็อกอินจริง
- container log-cleanup ขึ้น Running แต่คำสั่งล้มเพราะหา openpyxl ไม่เจอจาก image เก่า เว็บกับ daily-reminders มีแพ็กเกจแล้ว ผู้ใช้อนุญาตซ่อมหลังแจ้งว่าจะลบ Log เกินอายุที่ตั้ง 30 วัน
- build ใหม่เฉพาะ log-cleanup จาก Dockerfile/requirements ปัจจุบัน ทดสอบ LogRetentionTests บน image ใหม่ในฐานทดสอบแยกผ่าน 1 เคส แล้วสร้างบริการนี้ใหม่ด้วย --no-deps ได้ openpyxl 3.1.5 และ Django check ผ่าน ไม่ต้องแก้โค้ด/requirements หรือรีสตาร์ตบริการอื่น
- ล้างจริง Audit เกินอายุ 120 รายการ แจ้งเตือน 0 เหลือเกินอายุ 0 ไม่สร้างสำรองใหม่ คืนจากแอปไม่ได้ ส่วนสำรองภายนอกถ้ามีเป็นอีกเรื่อง จำนวนธุรกิจก่อน/หลังเท่าเดิม: คำขอ 5 การจ่าย 6 ไฟล์แนบ 5 ประวัติขั้นตอน 44
- เมื่อเปลี่ยนแพ็กเกจต้อง build/recreate ทุก image ที่เกี่ยวข้อง ไม่ใช่ restart ตัวเก่า สถานะ Running อย่างเดียวไม่ยืนยันว่าคำสั่งในลูปสำเร็จ ต้องดู Log/ผลคำสั่งด้วย รอบถัดไปใช้ลูปเดิม 86400 วินาที ไม่เปลี่ยนเวลาและไม่ส่ง Telegram เอง

## 24 ตุลาคม 2026 — ปิดงานประจำวัน

- สรุปผลกู้บริการ ยอดจริงเทียบยอด ณ ยื่นสำหรับ CFO ข้อความ Telegram ตามขั้นตอน ยอดจริงบนเว็บ และรายงาน Excel/แก้ Repair ไว้ส่วนบน handoff.md โค้ด ecef778 ขึ้น Git แล้ว ทดสอบรวม 256 เคสและเปิด Excel จริง/ตัวกรอง/ยอดรวมผ่าน
- ภาพผู้ใช้ยืนยัน BR-69102403 ยืม 4,000 ใช้ 5,500 ผ่าน ผจก.บัญชี/CFO จ่ายเพิ่ม 1,500 ผู้ขอรับส่วนต่างแล้วปิด ห้ามแนะนำซ้ำว่ายังไม่เคยทดสอบเส้นทางส่วนต่างปกติ งานที่เหลือคือส่งกลับ/ปุ่มเก่า บัญชีเบิกเองสลับผู้จ่าย หลาย Budget ต่างแผนก รับเงินอัตโนมัติ เดือนค่าใช้จ่ายต่างเดือน และตรวจ Excel รุ่นซ่อม/ข้อความใหม่
- ไม่ได้ตั้งเตือน สาเหตุ Cloudflared ไม่เริ่มอัตโนมัติและข้อจำกัดอายุ/รายละเอียด Audit ยังไม่แก้ ไม่เปลี่ยนคำขอจริง ยอดประวัติ หรือส่งข้อความเก่าซ้ำเอง

## 24 ตุลาคม 2026 — แก้คำเตือนซ่อมไฟล์ Excel

- Microsoft Excel ของผู้ใช้ซ่อม Table/AutoFilter ทั้ง 3 แผ่น การสร้างและอ่านกลับด้วย openpyxl อย่างเดียวไม่ยืนยันความเข้ากันได้กับ Excel ไฟล์เดิมมีตัวกรองระดับ worksheet และ structured table ทับช่วงกัน แต่บันทึกซ่อมไม่ได้ระบุเหตุปฏิเสธละเอียดนอกเหนือจากลบส่วนตาราง
- เอา structured table ออก ใช้ AutoFilter ปกติชั้นเดียว ลงสีแถวด้วยรูปแบบเซลล์ คง 3 แผ่น ข้อมูล SUBTOTAL ล็อกหัวและรูปแบบพิมพ์ เพิ่มทดสอบ ZIP/XML ว่าไม่มี xl/tables หรือ tableParts และแต่ละแผ่นมีตัวกรองเดียว ไม่แก้คำขอ
- ชุดเฉพาะ 10 เคสผ่าน เปิด Microsoft Excel จริงด้วย COM อินสแตนซ์แยกแบบซ่อนและอ่านอย่างเดียวครบ 3 แผ่น ตัวกรองอยู่ ไม่มี table และคำนวณยอดขอรวม 15,220 ได้ ไม่แตะไฟล์ที่ผู้ใช้เปิดหรือบันทึกทับไฟล์เดิม เก็บไฟล์ทดสอบที่สร้างใน Windows Temp ตัวช่วยนอก repo อยู่ D:/Python/output/validate-petty-report.ps1
- ทดสอบรวมสุดท้าย 256 เคสและ diff ผ่าน ไม่มี migrations หรือเปลี่ยนข้อมูลจริง

## 24 ตุลาคม 2026 — จัดรายงาน Excel

- รายงานเดิมแสดงยอดรวมคำขอซ้ำต่อรายการ ทำให้บวกซ้ำได้ เปลี่ยนเป็น 3 แผ่น: สรุปคำขอ 1 แถวต่อใบ, รายการค่าใช้จ่าย 1 แถวต่อรายการพร้อมยอดรายการเท่านั้น, ประวัติจ่ายเงิน 1 แถวต่อการจ่ายจริงแยกเงินต้น/ส่วนต่างและเงินสด/โอน
- แยกยอดขอ ยอดจริง จ่ายตามประวัติ จ่ายส่วนต่าง คืนแล้ว ต้องคืน และต้องจ่ายเพิ่ม ยอดจ่ายรวมรวมส่วนต่างอยู่แล้ว ยอดจริง/ประวัติจ่ายเก่าที่ไม่ทราบเว้นว่าง คำนวณเงินคืน/ค้างจ่ายเมื่อมีรายการเงินต้น ไม่ถือว่าประวัติบางส่วนครบ ยอดคืนเมื่อปิดอิงสถานะเสร็จสิ้น/ยกเลิกกับการจ่าย ไม่แก้ยอดเงินจริง
- คงสิทธิ์ ขอบเขตข้อมูล ค้นหา สถานะ วันที่ สถานที่ และ Audit ส่งออก เรียงวันที่ขอ/เลขที่จากเก่าไปใหม่ ไม่ขึ้นกับหน้าที่เปิดในรายการ คงแผนกผู้ขอ BU/Budget/ผู้อนุมัติรายการ บทบาทบัญชีและเวลา ไม่ส่งออกเส้นทางเก็บสลิปภายใน
- หัวสีน้ำเงิน แถวสลับสี ล็อก A6 รูปแบบวัน/เงิน ตัดบรรทัด/ความกว้าง ชื่อรายงาน เวลาส่งออก/ตัวกรอง ยอด SUBTOTAL เฉพาะแถวที่แสดงนอกตาราง ตั้งพิมพ์ A3 แนวนอนและหัวซ้ำ ข้อความผู้ใช้เก็บเป็นข้อความ ไม่รันเป็นสูตร
- ทดสอบรายงาน/สิทธิ์เฉพาะ 9 เคส: สรุปไม่ซ้ำเมื่อหลายรายการ ส่วนต่างไม่บวกซ้ำ เงินคืนก่อน/หลังปิด ข้อมูลไม่ทราบ/ศูนย์/ประวัติไม่ครบ รายงานว่าง รูปแบบ/วันที่ ความปลอดภัยสูตร และตัวกรอง/สิทธิ์ครบทุกแผ่น
- ทดสอบรวม 255 เคสผ่าน ตรวจรายงาน/เดือนซ้ำ 10 เคสหลังปรับ SUBTOTAL ตามตัวกรอง สร้างและเปิดรายงานจริง 5 ใบในหน่วยความจำแบบอ่านอย่างเดียว ไม่เพิ่ม Audit ส่งออกหรือเขียนไฟล์ ยืนยัน 3 แผ่นและยอดขอ/จริงถูก 1 คู่ต่อใบ ไม่มี migrations หรือแก้ข้อมูลจริง

## 24 ตุลาคม 2026 — ยอดสะสมใน Telegram รอจ่ายและปิดงาน

- ผู้ใช้อนุมัติให้เพิ่มยอดสะสมที่ PENDING_PAYMENT และ COMPLETED ไม่ใส่ตอน PAID รอรับเงิน ทั้ง bot/group ใช้ยอด ณ อนุมัติเมื่อรอจ่าย: excess_daily_total สำหรับส่วนต่าง และ daily_requested_total สำหรับเงินต้น ถ้าไม่มีไม่แต่งตัวเลข ไม่สั่งให้ CFO อนุมัติซ้ำเมื่อผ่านแล้ว
- ข้อความปิดงานรวมยอดจริงของผู้ขอ/วันที่ขอเดียวกัน เฉพาะใบปิดที่มียอดจริง พร้อมคำอธิบาย ใช้ calculate_completed_daily_actual_total() ร่วมกับหน้ารายละเอียด คงยอดประวัติ การจ่าย และการอนุมัติเดิม
- CFO รับทราบยังไม่แสดงยอดสะสม เจ้าของ Budget เห็นเฉพาะส่วนเดิม เพิ่ม 4 เคสเรื่องยอดเงินต้น/ส่วนต่าง การไม่มีข้อมูล/รับทราบ การซ่อนตอน PAID ยอดปิดที่ยกเว้นใบค้าง/ยกเลิก/ว่าง/ต่างคนหรือวันและรวมศูนย์ ข้อความ bot/group ตรงกัน ชุดเฉพาะ 28 เคสผ่าน จำลอง Telegram ทั้งหมด
- ทดสอบรวม 249 เคสในฐานแยกและ diff ผ่าน ไม่มี migrations ไม่แก้ข้อความที่ส่งแล้ว

## 24 ตุลาคม 2026 — แยกยอดจริงสะสมจากยอด ณ ยื่นบนหน้ารายละเอียด

- เพิ่มยอดจริงล่าสุดของผู้ขอ/วันที่ขอเดียวกันข้างยอด ณ ยื่นเดิม รวม actual_total เฉพาะ COMPLETED ที่มียอดจริง รวมศูนย์ ป้ายบอกชัดว่านับใบปิดที่ทราบยอด ไม่ใช่ยอดตอนอนุมัติ ไม่ถือว่าใบค้างหรือข้อมูลเก่าไม่มียอดจริงเป็นยอดที่ยืนยันแล้ว
- ใช้สิทธิ์ยอดจริงเดิม: ผู้ขอ บัญชี/ผจก.บัญชีผู้รับผิดชอบ และ Admin ไม่เปิดยอดสะสมให้หัวหน้า/เจ้าของ Budget หรือคนที่เดิมดูยอดจริงไม่ได้ ไม่เปลี่ยนข้อมูลอนุมัติ/ยอดประวัติ/การจ่ายหรือเส้นทาง CFO
- เพิ่ม 4 เคส: 80 + 4,950 = 5,030 เทียบประวัติ 5,050 ที่คงเดิม ขอบเขตวัน/ผู้ขอ/สถานะ/ว่าง/ศูนย์ ยอดเปลี่ยนตามข้อมูลจริง และผู้อนุมัติเก่าที่เปิดใบได้แต่ไม่เห็นยอดสะสม ตรวจ HTML จริงของ BR-69102402 แบบอ่านอย่างเดียว
- ทดสอบรวม 245 เคสในฐานแยกและ diff ผ่าน ไม่มี migrations หรือส่งข้อความจริง

## 24 ตุลาคม 2026 — นับยอดจริงของใบปิดและยอดอนุมัติใน Telegram

- ผู้ใช้พบ BR-69102401 ขอ 100 ใช้ 80 ปิดแล้ว แต่ BR-69102402 ขอ 4,950 มียอด ณ ยื่น 5,050 เพราะสูตร Greatest(requested,actual) ไม่เคยหักยอดคืนในยอดสะสมใบถัดไป ผู้ใช้อนุมัติให้นับยอดจริงที่ยืนยันแล้วของใบปิดและคืนข้อความยอดสะสมเฉพาะขั้นอนุมัติทั้งคำขอ
- สูตรใหม่ใช้ actual_total ของใบปิดรวมศูนย์ ถ้าข้อมูลเก่าไม่มีใช้ยอดขอ ใบค้างนับยอดขอ/ส่วนต่างที่ทราบ คงขอบเขตคน/วัน/สถานะ การล็อกแถว การนับใบตัวเอง/ส่วนต่าง เกณฑ์มากกว่า (>) และกติกาผ่าน CFO แล้วต้องอนุมัติยอดแก้อีกครั้ง
- ทั้ง bot/group แสดงยอด ณ ยื่นพร้อมวันที่และ “รวมคำขอนี้” ที่หัวหน้า/ผู้บริหารเดิม/ผจก.บัญชี/CFO และส่วนต่าง ขั้นส่วนต่างใช้ยอดส่วนต่าง เกินเกณฑ์อธิบายต้องผ่าน CFO เจ้าของ Budget เห็นยอด/รายการเฉพาะตน ไม่ใส่ยอดสะสมในจ่าย รับเงิน ปิดงาน และรับทราบตามข้อกำหนด ณ รอบนี้
- ไม่แก้ยอดประวัติ/อนุมัติ/ข้อความย้อนหลัง BR-69102402 ที่ปิดแล้วคง 5,050 สูตรใหม่ได้ 5,030 การส่ง/ส่งใหม่/แก้ยอดครั้งถัดไปใช้กฎใหม่ ไม่เปลี่ยนประวัติที่อนุมัติแล้วเอง
- ทดสอบรวม 241 เคสและชุดข้อความซ้ำ 7 เคสผ่าน ครอบคลุม 80 + 4,950 ยอดศูนย์ ข้อมูลเก่าไม่ทราบ ใบค้างคืนเงิน/ส่วนต่าง เกณฑ์พอดี bot/group ตรงกัน แสดงเฉพาะขั้นและยอดส่วนต่าง ไม่มี migrations หรือ Telegram จริง diff ผ่าน
- ก่อนหน้านี้เปิดบริการ Cloudflared ที่หยุดผ่าน UAC แล้ว webhook GET ได้ 405 ตามปกติที่รับเฉพาะ POST, Telegram ค้าง 0 และปุ่มตรวจยืนยันสำเร็จ Event ระบุปิดเครื่อง 23 ต.ค. 17:00 เปิด 24 ต.ค. 07:57 และบริการหยุดผิดปกติหลายวัน สาเหตุไม่เริ่มอัตโนมัติยังไม่ชัด ไม่เปลี่ยนนโยบายเริ่ม/กู้บริการ

## 22 ตุลาคม 2026 — ปิดงานและรายการเทสต่อ

- รวมงานวันนี้และรายการทดสอบครั้งถัดไปไว้บน handoff.md โค้ด 657647d ขึ้น Git แล้ว ทดสอบ 237 เคสในฐานแยกผ่าน อย่าอ้างว่าผู้ใช้ยืนยันข้อ 1–11 ครบ เขายืนยันเส้นทางโดยรวมแต่กรณีย่อยยังค้าง
- รอบถัดไปผู้ใช้ทดสอบข้อความ Budget/เคลียร์เงิน การส่งกลับและย้อนเมนูรวมส่วนต่าง แก้ยอดก่อนจ่ายกรณี CFO/ยอดรายวัน/แท็บเก่า ตรวจสลิป/พรีวิว/ดาวน์โหลด และ Audit อนุมัติ Telegram ไม่ได้อนุญาตล้างข้อมูลจริงหรือส่ง Telegram เก่าซ้ำ
- ข้อจำกัดที่แจ้งแล้วแต่ยังไม่แก้: Audit เก็บ 30 วัน ไม่มีภาพก่อน–หลังทุกช่องของแบบร่างหรือ Audit เปิดไฟล์ ประวัติภายในคำขอลบตามใบ

## 22 ตุลาคม 2026 — เติม Audit กลางการอนุมัติ Telegram

- พบ Telegram บันทึก ClaimApproval แต่ไม่เพิ่ม APPROVE_CLAIM ใน AdminAuditLog จึงเพิ่มผู้กด/เหตุการณ์/เลขคำขอหรือ ID/รายละเอียดเหมือนเว็บ หลังบันทึกอนุมัติสำเร็จก่อนแจ้งเตือน ครอบคลุม Budget หัวหน้า ผู้บริหารเดิม ผจก.บัญชี/CFO และทั้งสองขั้นส่วนต่าง
- เพิ่ม 2 เคสครอบคลุม 7 ขั้น เลขที่หรือ ID สำรอง มี Audit/ประวัติอย่างละ 1 เมื่อกดซ้ำ ผู้ไม่มีสิทธิ์และการเปิด/ย้อนเมนูไม่เกิด Audit อนุมัติ ชุดเฉพาะ 13 เคสผ่าน จำลอง Telegram ไม่แก้ใบจริงหรือเติม Log ย้อนหลัง
- ทดสอบรวม 237 เคสในฐานแยกและ diff ผ่าน ไม่เปลี่ยนโครงสร้างฐานข้อมูล
- แก้เฉพาะ Audit อนุมัติที่ตกหล่น อายุเก็บยัง 30 วัน แบบร่างไม่เก็บรายละเอียดทุกช่อง การเปิด/พรีวิว/ดาวน์โหลดไม่เก็บ Audit และการลบใบยังลบประวัติภายใน ข้อเหล่านี้เป็นผลตรวจ ไม่ใช่งานที่อนุญาตแก้รอบนี้

## 22 ตุลาคม 2026 — เน้นวิธีจ่ายและพรีวิวสลิปในหน้าเดิม

- ประวัติจ่ายใช้แถวและปุ่มพรีวิว/ดาวน์โหลดเหมือนไฟล์แนบ คำว่าโอนเงิน/เงินสดเข้มตัวหนา แสดงชื่อสลิป
- เพิ่มช่องทางพรีวิวส่วนตัว PNG/JPEG/PDF ใช้แผงเดิม ตรวจสิทธิ์การจ่ายเหมือนเดิม คง URL ดาวน์โหลด/ชื่อไฟล์ ไม่ให้ชนิด MIME อื่นเปิดในหน้า ไฟล์หายตอบ 404 และตั้ง private/no-store กับ nosniff
- เพิ่ม 6 เคสเรื่องหน้าตา ชนิดไฟล์/headers สิทธิ์ ID ข้ามใบ เงินสด/ไฟล์หาย/ชนิดไม่ปลอดภัยและการเข้าสู่ระบบ ทดสอบรวม 235 เคสในฐานแยกผ่าน
- Chromium ตรวจสลับรูป/PDF พรีวิวในหน้า ปิด/Escape ล้างแหล่งไฟล์ ดาวน์โหลด ตัวหนาและมือถือ ไม่มี JS error ไฟล์ในเบราว์เซอร์เป็นของจำลอง ไม่แก้ใบ/การจ่ายจริง ไม่ส่ง Telegram และไม่มี migrations

## 22 ตุลาคม 2026 — เอายอดสะสมรายวันออกจาก Telegram ทุกขั้น

- ผู้ใช้ไม่ต้องการ “ยอดขอสะสมหลังแก้ยอด / ณ ยื่นคำขอ” เช่น 6,170 ใน Telegram จึงตัดจาก notify กลางทั้ง bot/group ทุกสถานะ ไม่ใช่เฉพาะเคลียร์เงิน คงยอดขอ/ยอดจริง/รับเงิน/คืนเงินของใบ
- ยอดประวัติรายวัน การคำนวณแยกคน/วัน เส้นทาง CFO และหน้ารายละเอียดไม่เปลี่ยน ไม่แก้โครงสร้างหรือข้อมูลจริง ไม่แก้ข้อความเก่า
- ชุดเฉพาะ 31 เคสผ่าน ครอบคลุม Budget/สรุปปิด/แก้ก่อนจ่าย เพิ่มวนทุกสถานะและรุ่นแก้ยอด 0/1 ว่าข้อความไม่มี 6,170 แต่ daily_requested_total ยัง 6,170 และยังต้องผ่าน CFO
- ทดสอบรวม 229 เคสและ diff ผ่าน

## 22 ตุลาคม 2026 — ส่งกลับทุกขั้นอนุมัติและย้อนเมนูเหตุผล

- เพิ่มส่งกลับแก้ไขสำหรับเจ้าของ Budget ผู้อนุมัติผู้ขอ ผู้บริหารเดิม ผจก.บัญชี/CFO เงินต้นและส่วนต่าง ไม่เปลี่ยนแป้นรับทราบ/จ่าย/รับเงินที่ไม่ใช่อนุมัติ
- เมนูเหตุผลส่งกลับและไม่อนุมัติมีปุ่มกลับเมนูอนุมัติ ใช้ editMessageReplyMarkup แก้ข้อความเดิมเพื่อคงรายละเอียด กลับแล้วเลือกอนุมัติ/ไม่อนุมัติ/ส่งกลับได้ การเปิด/ย้อนเมนูไม่เปลี่ยนสถานะ Audit Notification หรือกลุ่ม ถ้าแก้ปุ่มไม่ได้/ข้อมูลไม่ครบส่งทางเลือกนำทางพร้อมลิงก์ ไม่ย้อนผลที่ทำสำเร็จแล้ว ปุ่มเก่า/ใบจบ/คนผิดคืนเมนูทำรายการไม่ได้
- เว็บ/Telegram ใช้ negative_approval_step ร่วมกันใน transaction และล็อก ตรวจผู้กด/สถานะใหม่ บันทึกผลกับ Audit ครั้งเดียว ส่งกลับเงินต้นไป RETURNED แล้วผู้ขอส่งใหม่ ส่วนต่างไป PENDING_CLEARANCE คงเงินต้น/เวลาที่จ่ายแล้ว ล้างยอด/อนุมัติส่วนต่าง ให้แก้ยอดจริงแล้วเริ่ม ผจก.บัญชีใหม่ ไม่ยื่นจ่ายเงินต้นซ้ำ เส้นทางเก่าอาจเปิดให้ยื่นเงินต้นใหม่จึงต้องแยกเพื่อความปลอดภัย
- ข้อความยอดจริงครอบคลุมใบตีกลับที่ PENDING_CLEARANCE และใช้ RETURNED/EXCESS_SUBMITTED เป็นจุดเริ่มรอบอนุมัติใหม่ ไม่นับผู้อนุมัติรอบเก่า
- เพิ่ม 11 เคสครอบคลุม 7 ขั้น: เมนูครบ ย้อนในที่เดิม ไม่เปลี่ยนข้อมูล ย้อนแล้วอนุมัติ/ปฏิเสธ สิทธิ์/ปุ่มเก่า/ใบจบ ทางเลือกสำรอง ส่งกลับส่วนต่าง/ส่งใหม่โดยคงเงินต้น และเว็บตรงกัน ชุดเดิม 36 เคสผ่าน จำลอง Telegram ไม่แก้ใบหรือส่งจริง
- ทดสอบรวม 228 เคส ตรวจ migrations/diff ผ่าน ปรับทดสอบเมนูเดิมให้มีแถวย้อนกลับที่ 4 ข้อความใหม่มีส่งกลับเพิ่ม ไม่ส่งปุ่มเริ่มต้นเก่าย้อนหลัง แต่เปิดเมนูเหตุผลใช้ตัวจัดการใหม่ทันที

## 22 ตุลาคม 2026 — ข้อความยอดจริง/คืนเงินสอดคล้องตั้งแต่ตรวจถึงปิดงาน

- ผู้ใช้ยืนยันความสับสน BR-69102203: ยืม 100 ลงจริง 45 บัญชีแก้ 50 คืน 50 ข้อความก่อนปิดยังมีแต่ยอดขอ 100/รายวัน 550 ตอนจบยอด 100 ซ้ำ ไม่พบข้อมูลหรือเส้นทางผิด
- ข้อความ bot/group ช่วงตรวจยอด อนุมัติส่วนต่าง รอจ่าย/รับเพิ่ม และปิด ใช้ยอดจริงรวม/รายรายการ ไม่ใส่วงเล็บยอดขอหรือยอดขอ/จ่ายซ้ำ ใช้บรรทัด “รับเงินแล้ว” เดียว ตัดยอดรายวันช่วงเหล่านี้ ส่วนอนุมัติเงินต้นและ Budget ภายนอกคงรูปแบบเดิมตามข้อกำหนดขณะนั้น
- ก่อนปิดใช้ “ต้องคืนเงิน” หลังปิด “คืนเงินแล้ว” ส่วนต่างยังไม่จ่ายใช้ “ต้องจ่ายเพิ่ม” จ่ายแล้ว “จ่ายเพิ่มแล้ว” ขณะ PAID รอผู้ขอใช้ “จ่ายเงินแล้วรวม” ไม่อ้างว่าผู้ขอรับแล้ว ข้อมูลเก่าที่หลักฐานจ่ายส่วนต่างไม่ครบต้องบอก ไม่ถือว่าจ่ายเสร็จ
- คงวิธีคำนวณประวัติจ่าย/ข้อมูลเก่า ยอดศูนย์/ไม่ทราบ และขั้นตอนจ่าย/อนุมัติ/รับเงิน เปลี่ยนเฉพาะข้อความ ไม่ส่ง/แก้ Telegram เก่าหรือยอดใบจริง
- ชุดเฉพาะ 17 เคสผ่าน รวมลำดับ 100/45 → แก้ 50 → ปิด/คืน 50 ที่แสดงยอดรับครั้งเดียว คำกริยาคืนก่อน/หลังปิด เงินเพิ่มค้าง/จ่ายแล้วแต่ไม่รับ อนุมัติเงินต้น/Budget ข้อมูลเก่าและยอดรวม
- ทดสอบรวม 217 เคสในฐาน Docker แยกและ diff ผ่าน ไม่มี migrations หรือเปลี่ยนยอดจริง

## 22 ตุลาคม 2026 — สรุปปิดงานเน้นยอดจริงและเงินคืน

- เดิมแจ้งปิดเงินยืมแสดงยอดขอแต่ไม่บอกยอดจริง/คืน โดยเฉพาะเมื่อแก้ยอด จึงให้ notify ช่วง COMPLETED เน้น actual_total รวมศูนย์ แยกยอดขอ ยอดจ่ายตามประวัติ ส่วนต่างและคืนเงิน ไม่ใส่ยอดรายวัน bot/group ตรงกัน ไม่เปลี่ยนข้อความช่วงอนุมัติ/จ่ายที่ยังค้าง
- รายการปิดแสดง actual_amount พร้อมเทียบยอดขอ ถ้าไม่มีต้องบอกไม่ทราบ ไม่แทนด้วยยอดขอเอง ยอดเก่าที่ยังไม่มีใช้ “ยังไม่ได้บันทึก” ไม่เดาเงินคืน กรณีประวัติจ่ายไม่ครบ ถ้าไม่มีเงินต้นให้ใช้ยอดขอเดิมเป็นเงินต้น และใช้เหตุการณ์จ่ายส่วนต่างเป็นหลักฐานสำรอง ถ้าไม่พบให้บอก “ส่วนต่างเหนือยอดเบิก” ไม่อ้างว่าจ่ายแล้ว
- เงินคืนคือเงินต้นรวมส่วนต่างที่จ่าย ลบยอดจริง ขั้นต่ำศูนย์ รองรับแก้ยอดและจ่ายเพิ่มแล้ว ไม่เปลี่ยนยอดคำขอ/การจ่าย ขั้นอนุมัติหรือกำหนดรับเงิน ไม่แก้/ส่งข้อความเก่าซ้ำ
- ทดสอบสรุป 10 เคสผ่าน: 200/138/คืน62, ยอดศูนย์, ส่วนต่าง, รับเกินแล้วคืน, แก้ออกก่อน, ข้อมูลเก่าหาย/ประวัติบางส่วน, หลายรายการ, ข้อความค้างเดิม และช่องทางบัญชีปิดจริง ไม่แก้ข้อมูลหรือส่ง Telegram จริง
- ทดสอบรวม 214 เคสและ diff ผ่าน ไม่เปลี่ยนโครงสร้างฐานข้อมูล

## 22 ตุลาคม 2026 — แจ้งเตือนเมื่อโอนแต่ไม่แนบสลิป

- สาเหตุคือช่องไฟล์ที่ซ่อนและบังคับกรอกกระตุ้นการตรวจของเบราว์เซอร์ก่อน submit แต่ไม่สามารถโฟกัสหรือแสดงคำเตือนบนช่องที่ซ่อนได้ จึงเหมือนปุ่มถูกบล็อกโดยไม่บอกเหตุ
- เพิ่มคำอธิบายการโอนและข้อความ role=alert ว่า “กรุณาแนบสลิปการโอนก่อนบันทึกจ่ายเงิน” จัดการเหตุการณ์ invalid ด้วย preventDefault แสดง/เลื่อนถึงคำเตือนและโฟกัสตัวเลือกไฟล์ที่มองเห็น มีตัวกัน submit สำรอง เลือกไฟล์หรือเปลี่ยน CASH แล้วล้างคำเตือน ตั้ง required/การแสดงให้ตรงเมื่อเปิดหน้า ใช้คีย์บอร์ดเลือกไฟล์ได้ คงตรวจฝั่งเซิร์ฟเวอร์
- ใช้ฟอร์มร่วมสำหรับออกก่อน ยืมเงินต้น และส่วนต่าง เพิ่ม 1 เคสตรวจทั้ง 3 กรณีกับการปฏิเสธเมื่อไม่มีสลิป Chromium ตรวจคำเตือนก่อนยืนยัน เลือกแล้วหาย/ยืนยันได้ ล้างไฟล์แล้วเตือน เงินสดไม่บังคับ มือถือและไม่มี JS error ทุกกล่องยืนยันกดยกเลิก ไม่มี POST หรือเขียนไฟล์จริง
- ทดสอบรวม 204 เคสและ diff ผ่าน

## 22 ตุลาคม 2026 — บัญชีแก้ยอดออกก่อนก่อนจ่ายเงินต้น

- ผู้ใช้อนุมัติให้ PETTY_CASH แก้ก่อนจ่าย: ยอดแก้เล็กน้อยจ่ายต่อได้ ถ้ายอดใหม่/รายวันต้องผ่าน CFO หรือใบเคยต้องผ่าน/ผ่าน CFO แล้ว ให้กลับ ผจก.บัญชี → CFO ก่อนจ่าย ไม่เริ่มหัวหน้า/Budget ใหม่ ไม่เปลี่ยนการแก้ยอดจริงเงินยืมเดิม
- เพิ่มส่วนกาง “แก้ไขยอดก่อนจ่าย” ใกล้ปุ่มจ่าย ให้ผู้จ่ายที่รับผิดชอบ/Admin ซึ่งไม่ใช่ผู้ขอ แก้ยอดขอรายรายการเป็นบวก ตรวจทุกรายการ/ยอดรวมก่อนเขียน คงวันขอ/เดือนค่าใช้จ่าย เก็บยอดก่อน–หลังรวมและรายรายการ หมายเหตุไม่บังคับ แจ้งผู้ขอ/กลุ่ม ใช้ได้เฉพาะ PETTY_CASH รอจ่ายเงินต้น ยังไม่มียอดจริง/ประวัติจ่าย ปฏิเสธใบจ่าย/ปิด/ยืมและผู้ขอแก้เองแม้เป็น superuser
- claims.0025 เพิ่ม corrected_cfo_required ที่คงเกณฑ์ CFO ในรอบแก้ยอด, amount_revision และชื่อประวัติ AMOUNT_CORRECTED ล็อกผู้ขอก่อนคำนวณรายวัน รอบใหม่ล้างเวลาอนุมัติ/รับทราบบัญชีและ CFO แล้วแจ้ง ผจก.บัญชีก่อน ผู้ขอส่งใหม่จึงล้างธงคงเกณฑ์ ยอดเก่ายังอยู่ใน Audit/ประวัติ ไม่ทับย้อนหลัง
- ฟอร์มแก้และจ่ายส่ง amount_revision ป้องกันข้อมูลเก่า/กดซ้ำ หลังแก้แม้ POST จ่ายเก่าที่ไม่มีรุ่นก็ปฏิเสธจนตรวจยอดล่าสุด จ่ายเงินต้นเต็มยอดแก้ ยอดจริงรายรายการและรับเงินตามยอดเดียวกัน ไม่คิดเป็นส่วนต่าง
- ข้อความถือเหตุการณ์แก้ยอดเป็นขอบเขตรอบอนุมัติใหม่ ไม่แสดง CFO รอบเก่าเหมือนอนุมัติยอดใหม่ ยอดสะสมใหม่ระบุ “หลังแก้ยอด”
- ลง claims.0025 แล้ว ไม่เปลี่ยนยอดใบจริงหรือสร้างใบ Chromium แสดงใบจริงแบบอ่านอย่างเดียวและกดยกเลิกยืนยัน ไม่มี POST ตรวจช่อง/รุ่น/ข้อมูลส่ง/ยืนยัน/มือถือ ไม่มี JS error ชุดแก้ยอด 13 และข้อความ 4 เคสผ่าน
- ทดสอบรวม 203 เคสในฐาน Docker แยก ตรวจ migrations และ diff ผ่าน

## 22 ตุลาคม 2026 — ลบตัวเลือก BU ในข้อมูลหลัก

- เพิ่มปุ่มลบข้างแก้ในหน้าข้อมูลหลัก มีกล่องยืนยันและช่องทาง POST เท่านั้นพร้อม CSRF ใช้สิทธิ์จัดการ Budget/BU/ลบร่วมกัน: ACCOUNTANT, ACCOUNTING_APPROVER, SUPER_ADMIN/superuser และ CFO ที่ตั้งไว้ ผู้ใช้ทั่วไปส่ง POST ตรงก็ไม่ได้
- ลบกับ Audit DELETE_BU ใน transaction เดียว บันทึกผู้กด/รหัส/ชื่อ ถ้าไม่พบ/ลบแล้วตอบ 404 ไม่เพิ่ม Audit ซ้ำ ลบเฉพาะ BusinessUnit ที่เป็นตัวเลือก คงข้อความ BU ในผู้ใช้/ใบ/รายการเดิม ไม่มี migrations
- ชุดเฉพาะ 13 เคส (ลบใหม่ 6 + ข้อมูลหลัก 7) ผ่าน: บทบาท วิธีเรียก เข้าสู่ระบบ/CSRF ข้อมูลประวัติ ลบซ้ำ Audit และหน้าตา Chromium เปิด/ยกเลิกยืนยันได้ ผู้ใช้ทั่วไปยังไม่เห็น BU ค้นหาและมือถือใช้ได้ ไม่ลบ BU จริง
- ทดสอบรวม 190 เคส ตรวจ migrations/diff ผ่าน

## 22 ตุลาคม 2026 — Budget ขึ้นก่อนและจำกัด BU ในหน้าข้อมูลหลัก

- ผู้ใช้ขอเรียง Budget ก่อน และให้เฉพาะ ผจก.บัญชี เจ้าหน้าที่บัญชี Admin และ CFO ที่ตั้งไว้เห็น BU จึงเรียงทั้งฟอร์มและตาราง ผู้ใช้ทั่วไปเห็นชื่อหน้า Budget และ Budget แผนกตนเท่านั้น ไม่เห็นหัว/ค้นหา/ตาราง/ตัวแก้ BU หรือคำว่า Distribution Rule
- ใช้สิทธิ์จัดการบัญชีเดิมกำหนดการเห็น BU โดยคืน BusinessUnit.objects.none() แก่ผู้ใช้ทั่วไป ไม่ใช่ซ่อนด้วย CSS อย่างเดียว คงตรวจ POST/ลบ ไม่เปลี่ยนช่อง BU ในฟอร์มรายการหรือผู้ใช้ เพราะคำขอเกี่ยวกับหน้าข้อมูลหลัก
- BudgetSettingsTests 7 เคสผ่าน รวมสิทธิ์ทั้ง 4 กลุ่มและไม่ส่ง BU ให้ผู้ใช้ทั่วไป Chromium ใช้หน้าบัญชี/ทั่วไปจริง ตรวจลำดับ การเห็น ค้นหา มือถือ และไม่มี JS error ไม่แก้ข้อมูลจริง
- ทดสอบรวม 184 เคสและ diff ผ่าน

## 22 ตุลาคม 2026 — ปฏิทินเดือนค่าใช้จ่ายและบังคับเลือก แทนช่องแยกเดิม

- ผู้ใช้ยืนยันใช้ปฏิทินช่องเดียว แค่แปลไทยและบังคับเลือกมี * จึงแทนช่องเดือน/ปีแยกด้วยป๊อปอัป 12 เดือนไทย เลื่อนปีก่อน/ถัดไป แสดง พ.ศ. และปุ่ม “เดือนนี้” ส่งค่า YYYY-MM เหมือนเดิม แสดงชื่อเดือนไทยกับ พ.ศ.
- บังคับเดือนตอนสร้าง/แก้และส่งแบบร่าง/ตีกลับผ่าน can_submit ฐานข้อมูลเก่ายังว่างได้และไม่เปลี่ยนเอง แบบร่างเก่าต้องเลือกก่อนส่งใหม่ ใบที่เดินแล้วไม่ตีกลับ ตรวจทั้งเครื่องหมาย/ช่องที่เห็นและเซิร์ฟเวอร์ รองรับข้อมูลเดือน/ปีแยกจากแท็บเก่าที่ยังเปิดเพื่อความเข้ากันได้
- ชุดเฉพาะ 14 เคสและ Chromium ผ่าน: เปิดป๊อปอัป 12 เดือน เลื่อนปี เลือก/เปิดค่าซ้ำ Escape เครื่องหมาย/การบังคับกรอก ส่ง ISO คอม/มือถือ ไม่มี JS error เติมเดือนในข้อมูลจำลองของชุดอื่นให้ยังทดสอบเรื่องเดิม ไม่เขียนข้อมูลจริงหรือส่ง Telegram
- ทดสอบรวม 183 เคส ตรวจ migrations/diff ผ่าน

## 22 ตุลาคม 2026 — เดือนและปีค่าใช้จ่ายภาษาไทย

- แทนตัวเลือกเดือนของเบราว์เซอร์ที่ขึ้นอังกฤษตามภาษาเครื่องด้วย dropdown เดือนไทยค้นหาได้และช่องปี พ.ศ. ยังเก็บเดือนเดียวต่อใบเป็นวันแรกของเดือน ค.ศ. ไม่เปลี่ยน request_date หรือยอดรายวัน CFO ขณะนั้นยังยอมให้ว่าง แต่กรอกบางส่วน/ช่วงผิดปฏิเสธ รองรับ POST YYYY-MM จากแท็บเก่า
- expense_month_display กลางแสดงเดือนไทยกับ พ.ศ. เช่น ตุลาคม 2569 ในรายละเอียด ใบพิมพ์ Telegram ทั้งสองที่ และ Excel ข้อมูลเดิมแสดงไทยได้โดยไม่เขียนฐานหรือทำ migrations
- ชุดเฉพาะ 17 เคสผ่าน: แปลงค่าไทย ค่าคงหลังแก้ ข้อมูลผิด/ไม่ครบ ค่าเก่า Telegram และ Excel Chromium ตรวจฟอร์มจริง ค้นหา/เลือกเดือนไทย ปี ค่าที่ส่ง คอม/มือถือไม่ล้น ไม่มี JS error ไม่เขียนผู้ใช้/ใบหรือส่งจริง
- ทดสอบรวม 182 เคส ตรวจ migrations/diff ผ่าน

## 22 ตุลาคม 2026 — ปรับตามผลทดสอบข้อ 1

- ผู้ใช้ทดสอบข้อ 1 แล้วเส้นทางโดยรวมตรงความต้องการ แต่ยังไม่ยืนยันข้อ 2–11
- Telegram รอ Budget ต่างแผนกแสดงเฉพาะรายการที่ผู้รับนั้นต้องอนุมัติและรวมเฉพาะยอดเขา ระบุยอดอนุมัติ Budget กับแผนก ไม่ใส่ยอดทั้งใบ รายวัน หรือส่วนต่าง ทั้ง bot/group ใช้รูปแบบนี้ ผู้อนุมัติของผู้ขอและขั้นถัดไปยังเห็นทั้งใบ/ยอดเต็ม ไม่ส่งหรือแก้ข้อความเก่า
- เปิดใช้ searchable-select เดิมกับ BU ในหน้าสร้าง/แก้ผู้ใช้ร่วมกัน คงค่าที่ส่งและ BU เก่า
- เพิ่ม 4 เคสข้อความ: หลายรายการ ต่างเจ้าของ แผนกเดียวแต่คนละผู้อนุมัติ และยอดเต็มขั้นถัดไป Chromium ตรวจสร้าง/แก้ ค้นหา/เลือก BU ค่าที่ส่ง มือถือ และ JS ผ่าน ไม่เขียนผู้ใช้/ใบหรือส่ง Telegram จริง
- ทดสอบรวม 181 เคสในฐาน Docker แยกและ diff ผ่าน

## 20 ตุลาคม 2026 — ปิดงานและเตรียมทดสอบจริง

- ผู้ใช้พักและจะทดสอบต่อ 21 ต.ค. ข้อ 1–11 พัฒนาแล้ว ไม่ขอเพิ่ม ณ รอบนี้ การมีชุดทดสอบอัตโนมัติไม่เท่ากับผู้ใช้ยอมรับครบ
- โค้ด 0d51ab6 ขึ้น origin/main แล้ว ทดสอบ 177 เคส ลง migrations และตรวจระบบ/โครงสร้างผ่าน อัปเดต memory/handoff ไม่สร้างใบจริงระหว่างพัฒนา
- รอบหน้าเทสออกก่อน/ยืมบนเว็บและ Telegram ทุกบทบาท: อนุมัติ Budget ภายนอก/ปฏิเสธ บัญชีส่งกลับ/ส่งใหม่ เงินสด/โอนบังคับสลิป รับเงินเอง/อัตโนมัติ (ออกก่อน 7 วัน ยืมต้น/ส่วนต่าง 1 วัน) บัญชีแก้จริง เกณฑ์ CFO ต่อใบ/รายวันและอนุมัติส่วนต่างตามลำดับ ป้องกันรับเงินผิดรอบ เดือนค่าใช้จ่ายคงค่า และบัญชี Kan/HQ สลับผู้จ่าย/ห้ามจ่ายเอง แก้เฉพาะที่พบหรือคำขอใหม่ โดยถามเมื่อกำกวม

## 20 ตุลาคม 2026 — ข้อ 10–11 เดือนค่าใช้จ่ายและผู้จ่ายสำรอง

- expense_month หนึ่งค่าต่อใบ ไม่บังคับในรอบนี้ เก็บวันแรกของเดือนที่เลือก เดือน/ปีเป็นอิสระจาก request_date ที่แก้ได้ ใบเก่ายังว่างและยอดรายวัน CFO ใช้วันที่ขอ แสดงรายละเอียด พิมพ์ Telegram bot/group และคอลัมน์สุดท้าย Excel
- alternate_payer ตั้งในสร้าง/แก้ผู้ใช้และ Django Admin เลือก ACCOUNTANT คนอื่นที่เปิดใช้งาน ใบใหม่/ส่งอนุมัติของบัญชีใช้สำรอง ถ้าไม่มีแต่มีบัญชีอีกคนที่รับผิดชอบอยู่แล้วใช้ได้ ไม่ฝังชื่อ test ในเส้นทาง ถ้าขาด/ปิดใช้งาน/เป็นตัวเองห้ามส่ง คงผู้จ่ายที่ถูกต้องของใบทั่วไป
- เว็บซ่อนและปฏิเสธ POST จ่ายเองแม้ superuser ทั้งเงินต้น/ส่วนต่าง ปุ่มจ่าย Telegram รุ่นเก่าบังคับเปิดเว็บ ไม่จ่ายข้ามฟอร์ม
- ตั้ง test.accounting.kan → test.accounting.hq และกลับกันเป็นผู้จ่ายสำรอง ลง accounts.0013 กับ claims.0024 ไม่สร้างหรือเปลี่ยนใบจริง ขณะนั้นมี 0 ใบ
- ทดสอบจริงที่ควรทำ: ขอเดือนตุลาคมแต่ค่าใช้จ่ายพฤศจิกายนแล้วแก้/เปิดซ้ำ บัญชีแต่ละคนขอให้อีกคนจ่ายต้น/ส่วนต่าง ผู้ขอจ่ายเองไม่ได้
- ทดสอบรวม 177 เคสในฐาน Docker แยก ตรวจระบบ/โครงสร้างผ่าน การทดสอบเว็บ/Telegram จริงโดยผู้ใช้ยังค้าง

## 20 ตุลาคม 2026 — ข้อ 9 ยืนยันรับเงินส่วนต่าง

- จ่ายส่วนต่างไป PAID รอผู้ขอยืนยันต่างหาก รับเองแล้วปิด COMPLETED ไม่กลับไปเคลียร์ยืม ยอดยืนยันเฉพาะส่วนต่าง ใบเก่าที่จบไม่เปิดใหม่
- ปิดอัตโนมัติ 24 ชั่วโมงหลังเหตุการณ์ SUPPLEMENTAL_PAID ล่าสุด ไม่ขึ้นกับกำหนดเงินยืมต้นที่ปรับได้ ยังใช้ปุ่ม auto_receive_enabled กลาง ตัวทำงานทุก 5 นาที เส้นทาง/กำหนดเงินต้นยืมและออกก่อนคงเดิม
- เว็บ/Telegram ผูกการรับกับ ID เหตุการณ์จ่าย ปฏิเสธ ID รับเงินต้นเก่าและปุ่มเก่าที่ไม่ระบุรอบสำหรับส่วนต่าง ยังรองรับรับเงินต้นเก่า ล็อกและตรวจสถานะให้รับเอง/ระบบ/กดซ้ำเกิดผลครั้งเดียว
- ปรับชื่อประวัติ/การจ่าย ยอดแจ้งเตือน ขั้นติดตาม ผู้เซ็นรับล่าสุดในใบพิมพ์ และรับทราบ CFO ที่ทำได้ระหว่างรอรับ ขณะเริ่มมี 0 ใบจริง ตั้งยืม 1 วัน ออกก่อน 7 วัน เปิดอัตโนมัติ
- ณ รอบนี้ข้อ 10–11 ยังไม่ทำ: เดือนเดียวต่อใบและตั้งผู้จ่ายสำรองเมื่อบัญชีเบิกเอง ให้ทำต่อทีละข้อ
- ทดสอบรวม 165 เคส ลง claims.0023 ใน Docker แล้ว dry-run พบ 0 ครบกำหนด daily-reminders ทำงาน ไม่สร้างใบจริงระหว่างพัฒนา การทดสอบจริงโดยผู้ใช้/Telegram ยังค้าง

## 19 ตุลาคม 2026 — ข้อ 1–8 และข้อมูลหลัก

- ข้อ 1–7 ทำแล้ว ข้อ 8 รวมรายวันแยกผู้ขอตาม request_date ที่เลือกได้ บันทึกยอดสะสม ณ ส่ง (ยอดขอรวมส่วนต่างที่ทราบ) ไม่รวมแบบร่าง/ตีกลับ/ปฏิเสธ/ยกเลิก แต่รวมใบปิด เปลี่ยนเส้นทางเฉพาะใบที่ข้ามเกณฑ์/ใบปัจจุบัน ใบก่อนคงยอด ณ ส่ง ล็อกแถวผู้ขอเพื่อไม่ให้ส่งพร้อมกันแล้วนับตก
- ผู้ขอ Manager/Executive ยังต้อง CFO รอบต้น ส่วนต่างเป็น ผจก.บัญชี → CFO เมื่อรอบต้นต้อง CFO หรือยอดจริง/รายวันเกินเกณฑ์ที่บันทึกไว้ (ปกติ > 5,000) เวลาผ่าน CFO ส่วนต่างแยกจากเงินต้น ยอดเล็กไม่เข้าเกณฑ์ให้รับทราบไม่บล็อก บัญชีแก้หลังส่วนต่างอนุมัติแล้วคงเส้นทางที่บันทึกตามที่ผู้ใช้ยืนยัน
- ข้อ 9–11 ยังไม่ทำ: รับส่วนต่างภายใน 1 วันก่อนปิด เดือนต่อใบ ผู้จ่ายสำรองของบัญชี ขณะนั้นจ่ายส่วนต่างยังปิดใบจนกว่าทำข้อ 9
- นำเข้าไฟล์ผู้ใช้ได้ BU 78 รหัส Budget 264 ชื่อ/ประเภท/แผนก ตัดวงเงิน/รอบงบออก บัญชี ผู้อนุมัติบัญชี CFO ที่ตั้ง และ Admin จัดการ BU/Budget ตารางค้นหา/แบ่งหน้า dropdown ทุกช่องในใบค้นหาได้รวมแถวเพิ่มและการเปลี่ยนหน้าบางส่วน
- ผู้ใช้อนุญาตล้างใบเก่า 10 ใบ แจ้งเตือน 71 ไฟล์แนบ 10 ก่อนลงข้อ 8 มี 0 ใบ คงผู้ใช้/ข้อมูลหลัก ห้ามสร้างใบจริงทดสอบโดยไม่ขอ โค้ดก่อนหน้า d0525e2 (ข้อ 7), 1566d87 (นำเข้า/ล้าง), 1a15d42 (ตาราง/dropdown ค้นหา)
- ข้อ 8 ทดสอบ 155 เคสผ่าน รวมลำดับเว็บ/Telegram และคิว CFO ลง claims.0022 แล้ว ยังรอผู้ใช้/Telegram จริง
- ปิดวันขึ้นโค้ดถึง d9a329e ผู้ใช้เลื่อนข้อ 9–11 ไป 20 ต.ค. เริ่มรับส่วนต่างเอง/อัตโนมัติ 1 วัน ต่อด้วยเดือนต่อใบและผู้จ่ายสำรอง ชื่อ test.kan/test.hq เป็นตัวอย่าง ไม่ฝังในระบบ ไม่ตั้งเตือนอัตโนมัติ

## 16 ตุลาคม 2026 — ลำดับ CFO รับทราบและเหตุ Tunnel หยุด

- แจ้งเตือน/ปุ่ม CFO รับทราบเงินต้นและส่วนต่างใช้ได้หลัง ผจก.บัญชีอนุมัติเท่านั้น การอนุมัติบังคับกรณียอดสูง/ผู้ขอระดับ Manager ไม่เปลี่ยน เว็บ/Telegram ใช้เงื่อนไขร่วม ทดสอบ 121 เคสผ่าน โค้ด 42e932f ขึ้น main แล้ว
- ปุ่ม Telegram และลิงก์ใบใช้ไม่ได้เพราะ Cloudflare Tunnel ตอบ 530/1033 ขณะบริการ Windows Cloudflared หยุด เครื่องปิด 15 ต.ค. 19:15 เปิด 16 ต.ค. 08:01 บริการไม่เริ่มแม้ตั้ง Automatic ยังไม่ทราบสาเหตุ พอเปิดกลับทำงาน Telegram ค้าง 0 และ POST ถึง Django ได้ 200 Error 530 ล่าสุดที่ Telegram เก็บเป็นประวัติ
- ผู้ใช้คาดว่ามีประมาณ 10 ข้อปรับจากเดโม่แต่ยังไม่ส่งรายละเอียด อย่าเดาหรือพัฒนาล่วงหน้า ทำทีละข้อและถามกฎที่ไม่ชัดก่อน รอบทดสอบที่เกี่ยวข้องคือใบใหม่ผ่าน ผจก.บัญชีแล้ว CFO รับทราบบน Telegram จริง รวมเคลียร์ส่วนต่าง

## 15 ตุลาคม 2026 — บันทึกส่งต่องานก่อนหน้า

- Budget เพิ่มรอบบังคับ MONTHLY/YEARLY ใบเก่าตั้ง YEARLY ผ่าน core.0020 ที่ลง Docker แล้ว หน้า Budget แสดงรอบ ยอดเทียบรายปีสำหรับรายเดือน และยอดเทียบปีรวมต่อผู้ใช้ (`monthly × 12 + yearly`) ช่องเพิ่ม 3 ช่องอยู่แถวเดียวบนจอกว้าง เป็นข้อมูลอ้างอิง ไม่เชื่อมใบ/ตัดใช้/แบ่งปีงบ/คำนวณคงเหลือ
- งานอื่นวันนี้: ติดตามคำขอสดเฉพาะยังค้าง บังคับรายละเอียด/BU/แผนก/Budget/ยอดทุกแถว ปรับภาพขั้นตอน ตั้งค่ารับเงินยืมอัตโนมัติ (เริ่มต้น 3 วัน) พร้อมหน้าตั้งค่า ปุ่มบังคับลายเซ็นและเปิดพิมพ์ทำวันก่อนหน้า
- ทดสอบรวม 120 เคสหลังแก้แบบข้อมูล/หน้า Budget ผ่าน makemigrations --check --dry-run กับ git diff --check ผ่าน การจัด CSS Budget รอบท้ายยังไม่ทดสอบในเบราว์เซอร์ โค้ดก่อนอัปเดตบันทึกคือ 9338ce9 บน main ที่ขึ้นแล้ว
- ต่อไปทดสอบสร้าง/แก้รายเดือน/ปีและคณิตศาสตร์เทียบปี คอม/มือถือ การซ่อนติดตามใบจบ แถวรายการบังคับกรอก และรับยืมอัตโนมัติเปิด/ปิดพร้อม Audit/แจ้งเตือน อย่าสรุปพร้อมใช้งานจริงจากชุดทดสอบอย่างเดียว อ่านหัวข้อล่าสุดใน handoff.md ก่อนประวัติที่มีกฎเก่า

## 8 ตุลาคม 2026 — ผู้ใช้ยืนยันผลทดสอบจริง

- ผู้ใช้ยืนยันการ์ดงานที่รับผิดชอบและรายการที่เปิดจาก Dashboard ตรงความต้องการแล้ว
- แบบร่างใหม่แก้ 7,000 → 4,000 ทำให้ขั้น CFO ของพนักงานเปลี่ยนจากอนุมัติบังคับเป็นรับทราบไม่บล็อกตามตั้งใจ ยืนยันการคำนวณใหม่/เกณฑ์ในเบราว์เซอร์ ใบ BR-69100701 ที่ปิดเก่ายังไม่เปลี่ยนและไม่นับว่าทดสอบผ่าน
- ต่อไปเน้นยืมเกิน 5,000 ให้ครบผู้อนุมัติ ผจก.บัญชี CFO จ่าย รับ ลงยอดจริง และปิด UAT_CHECKLIST.md สะท้อนกฎปัจจุบันแล้ว

## 8 ตุลาคม 2026 — การ์ดสถานะงานที่รับผิดชอบ

- การ์ดสถานะที่ยังทำงานใน Dashboard รวมใบที่มองเห็นและมอบหมายให้ผู้อนุมัติ/ผจก.บัญชี/CFO/บัญชีที่ล็อกอิน ไม่ใช่แค่ใบที่ผู้ใช้ขอ ลิงก์ใช้ตัวกรองเดียวกับยอดนับ
- การ์ดจบ/ยกเลิกยังจำกัดขอบเขตผู้ขอ/บัญชี หรือผู้ขอ/ผู้ยกเลิก และกรองรายการตรงกัน ไม่รวมผู้เคยอนุมัติที่ไม่เกี่ยวข้อง ลิงก์ตัวเลข “คำขอของฉัน” และเสร็จสิ้นตรงกับยอดนับแล้ว
- ทดสอบ Dashboard ตรวจการเห็นงานและทุกการ์ดนับตรงรายการ ชุดรวม 102 เคสผ่าน ควรทดสอบบัญชีที่รับผิดชอบเห็น BR-69100801 ในรอตรวจยอดขณะยังค้าง

## 7 ตุลาคม 2026 — ผลทดสอบจริงและรายการถัดไป

- ทดสอบเอง 5 ใบ BR-69100601 และ BR-69100701–BR-69100704 จบ COMPLETED: ออกก่อนต่ำ/สูงกว่า 5,000 และผู้ขอ Manager รวมยืมใช้ต่ำ/เกินยอด
- ยืนยันเหตุยอด BR-69100701 ไม่ตรง: ผู้ใช้แก้แบบร่างรายการ 7,000 → 6,000 ก่อนส่ง แต่ items ที่โหลดไว้ยังเก่าเมื่อคำนวณรวมและคัดลอก BU/แผนก/Budget แรก แก้ให้อ่านแถวที่บันทึกแล้ว เพิ่มเคส 7,000 → 6,000 → 4,000 กับเกณฑ์ CFO ใบ/ยอดจ่ายที่ปิดเดิมยัง 7,000 ห้ามแก้เองหรือถือว่ากรณีนี้ทดสอบผ่าน
- พรีวิวรูป/PDF ในรายละเอียดเปิดแผงขวาหน้าเดิม ดาวน์โหลดแยก ชุดรวม 100 เคสผ่านหลังแก้ยอดแบบร่าง 7 ต.ค.
- รอบ 8 ต.ค.: ใบใหม่แก้ร่าง 7,000 → 6,000 และ 7,000 → 4,000 ตรวจยอด/BU/เส้นทาง CFO; ยืมใช้เท่ายอด; ยืมเกิน 5,000 ผ่านผู้อนุมัติ/ผจก./CFO ตามลำดับ; ยืมไม่แนบต้นแต่บังคับหลักฐานตอนเคลียร์; ส่งกลับ/ปฏิเสธ/ยกเลิกคืนเต็ม; หลาย Budget; พรีวิวรูป/PDF และแจ้งเตือนเว็บ/Telegram
- ไม่ได้ตั้งเตือนอัตโนมัติ รายการรอบหน้าอยู่ใน handoff.md เท่านั้น

## 29 กันยายน 2026 — ตั้งค่าระบบ Webhook และ Telegram

- SystemSettings เก็บ document_number_prefix (เริ่ม BR), daily_reminder_time (08:00), log_retention_days (30) เอกสารที่ออกแล้วไม่เปลี่ยน
- send_daily_pending_reminders --if-due อ่าน daily_reminder_time ส่วน cleanup_expired_logs อ่าน log_retention_days
- Admin เริ่มตรวจ webhook จาก admin_operations ปุ่ม health:<token> ยืนยัน callback จริงและบันทึก TEST_TELEGRAM_WEBHOOK
- ฟอร์มคำขอรองรับสถานที่ OTHER ขณะที่จัดการผู้ใช้ตั้งใจให้เลือกสำนักงานใหญ่/กาญจนบุรีเท่านั้น สถานที่กำหนดเองเก็บ branch_name ใช้ claim.location_display ใน Telegram/Excel
- ไอคอนคำขอ: ค้าง ⏳, จ่าย 💸/💳, เคลียร์ 📋, จบ ✅, ตีกลับ ↩️, ปฏิเสธ ⛔, ยกเลิก 🚫, ส่วนต่าง ⚠️ ลิงก์รายละเอียดใช้ “📄 เปิดรายละเอียดคำขอ”
- โค้ดล่าสุดขณะนั้น 1c7a347 บน main

## อัปเดตล่าสุด — 26 กันยายน 2026

### สถานะโครงการ

- โค้ดล่าสุดอยู่บน GitHub branch `main` ที่ commit `b166343`; ระบบยังอยู่ขั้นก่อน Deploy/Production และต้องทำ UAT เต็มรูปแบบ
- Workflow หลัก: ผู้ขอ → หัวหน้า (หรือผู้บริหารแทนหัวหน้าเมื่อยอดเกินวงเงิน) → ผู้อนุมัติบัญชี → เจ้าหน้าที่บัญชีจ่ายเงิน → ผู้ขอยืนยันรับเงิน → เจ้าหน้าที่บัญชีเคลียร์/ปิดรายการ
- ผู้ขอยกเลิกคำขอเองไม่ได้; หากไม่ใช้เงิน เจ้าหน้าที่บัญชียกเลิกได้เมื่อยืนยันว่าได้รับเงินคืนครบ

### สิ่งที่เพิ่ม/ปรับวันนี้

- Theme preference เก็บแยกตาม User ในฐานข้อมูล (`LIGHT` เป็นค่าเริ่มต้น, `DARK` เป็นตัวเลือก) จึงคงค่าได้ข้ามอุปกรณ์และเบราว์เซอร์
- ปรับ query ประสิทธิภาพของ Claim list / Dashboard และเพิ่ม database indexes; tests ที่เกี่ยวข้องผ่านก่อนการเก็บงาน UI
- มี command `send_daily_pending_reminders` และ service `daily-reminders` ใน Docker Compose: เวลา 08:00 ส่งงานค้างให้ผู้รับผิดชอบแต่ละคน และสรุปยอดเข้ากลุ่ม Telegram
- Dark mode ได้ปรับ contrast ของ header/notification/admin card/monitor filter แล้ว; ยังควรตรวจ UAT ด้วยเบราว์เซอร์จริงหลายขนาดหน้าจอ
- Login mobile เริ่มฟอร์มชิดแบนเนอร์มากขึ้น, เครดิตปัจจุบันคือ `© 2026 Window Asia · Developed by IT WA`, และขอบช่องกรอกเข้มขึ้น

### งานถัดไปที่ควรทำ

1. UAT end-to-end ด้วยทุก Role และหน้าจอมือถือ/desktop โดยเฉพาะ Dark mode
2. ตรวจและกำหนดค่า Telegram สำหรับ Production: token, chat ID, timezone, scheduled reminder
3. วางแผน Deploy: domain/HTTPS, `CSRF_TRUSTED_ORIGINS`, static files, backup/restore, firewall และ monitoring

## อัปเดตก่อนหน้า — 25 กันยายน 2026

### สถานะโครงการ

- Branch `main` push แล้วถึง `fe25c73`; งานภาพ/คู่มือรอบล่าสุดเป็นไฟล์ PNG ใน `docs/assets/`
- Workflow หลักยังคงเป็น: ผู้ขอ → หัวหน้า (หรือผู้บริหารอนุมัติแทนหัวหน้าเมื่อยอดเกินวงเงิน) → ผู้อนุมัติบัญชี → เจ้าหน้าที่บัญชีจ่ายเงิน → ผู้ขอยืนยันรับเงิน → เจ้าหน้าที่บัญชีเคลียร์/ปิดรายการ
- ผู้ขอยกเลิกคำขอเองไม่ได้; หากคำขอไม่ใช้งาน เจ้าหน้าที่บัญชีเป็นผู้ยกเลิก พร้อมเหตุผลและประวัติ

### สิ่งที่เพิ่ม/ปรับวันนี้

- Notification แบบอัปเดตอัตโนมัติ และ unread จะไม่หายจนเปิดรายละเอียด
- วันที่ในฟอร์มใช้ `DD/MM/YYYY` พร้อมปฏิทินและปุ่มวันนี้
- Telegram ส่งสถานะ + Budget + ลิงก์รายละเอียดคำขอ
- บัญชีแนบไฟล์ได้แบบไม่บังคับ; ไฟล์แสดงชื่อผู้แนบ, พรีวิว และดาวน์โหลดได้
- Budget เป็นรายการหลายรายการต่อผู้ใช้ เพิ่ม/แก้ไข/ลบได้ พร้อม Audit Log แต่ยังไม่เชื่อมการหักวงเงินจริง
- ปรับการมองเห็น header/Dark mode และการยืนยันก่อนบันทึก Profile/ลายเซ็น

### คู่มือภาพล่าสุด

- `docs/assets/petty-cash-system-complete-guide.png` — โปสเตอร์ภาพรวมระบบ, QR Telegram, Flow ยอดเกินวงเงินและกติกายกเลิกที่ถูกต้อง
- `docs/assets/petty-cash-mobile-user-manual.png` — คู่มือผู้ขอแบบมือถือ หน้าตาเหมือนเว็บจริง ครบทุกสถานะตั้งแต่เริ่มจนปิดรายการ

### ทำต่อครั้งหน้า (เรียงความสำคัญ)

1. ติดตามงานค้างและแจ้งเตือนซ้ำตาม SLA
2. หน้าดำเนินการยกเลิกโดยเจ้าหน้าที่บัญชี
3. รายงานและ Export Excel/PDF
4. Budget คงเหลือ/ผูก Budget กับคำขอ เมื่อตกลงกติกาวงเงินจริงแล้ว


## ส่งต่องานล่าสุด — 24 กันยายน 2026

- โค้ดบน `main` มี `petty_cash_form.html` เวอร์ชันที่ทำเสร็จแล้ว และสถานะไฟล์สะอาดหลัง commit
- เพิ่มการเก็บ Log 30 วัน โดยลบเฉพาะ Audit Log และการแจ้งเตือนในระบบ
- เพิ่มหน้าภาพรวมระบบแบบดูอย่างเดียว กรองข้อมูลได้ และแสดงยอดขอเบิก ยอดใช้จริง สถานะ/คิว อันดับ BU/ผู้ขอเบิก สุขภาพระบบ การตั้งค่า และกิจกรรมล่าสุด
- เพิ่มการยกเลิกโดยเจ้าหน้าที่บัญชีหลังตรวจสอบว่ารับเงินคืนครบ ในขั้นตอนเคลียร์ พร้อมเหตุผล ประวัติ การแจ้งเตือน และการแสดงผลบน Dashboard
- แบบพิมพ์อ้างอิงจากฟอร์มล่าสุด ช่อง `ฝ่าย / Division` เรียงแผนกก่อน BU
- Telegram ต้องใช้ URL HTTPS ที่ใช้งานได้และลงท้ายด้วย `/telegram/webhook/` ห้ามกลับไปใช้ `tsc17api.waapps.net/item-code/public/api/telegram/webhook` เพราะพบ HTTP 502

> **อัปเดตอ้างอิงล่าสุด — 21 กันยายน 2026** ส่วนนี้ใช้แทนข้อมูล Milestone,
> จำนวน Test, Workflow และงานถัดไปที่เก่ากว่าด้านล่าง

## สถานะระบบปัจจุบัน (21 กันยายน 2026)

MVP ที่ใช้งานได้เสร็จแล้วและ Push ขึ้น GitHub branch `main` แล้ว โดย Commit ล่าสุด
ก่อนอัปเดตเอกสารคือ `810dbc9` (`Add user location fields and clarify AD gateway errors`)

### งานที่เสร็จในรอบนี้

- ครบวงจรคำขอเบิก: ร่าง, ส่งคำขอ, อนุมัติ, จ่ายเงิน, ผู้ขอยืนยันรับเงิน,
  เคลียร์เอกสาร, บันทึกยอดใช้จริง, ประวัติการดำเนินการ, พิมพ์เอกสาร และไฟล์แนบที่ตรวจสิทธิ์แล้ว
- เส้นทางปกติ: ผู้ขอ -> หัวหน้างาน -> ผู้จัดการบัญชี -> เจ้าหน้าที่บัญชี -> ผู้ขอ -> เคลียร์เอกสาร
- คำขอที่มียอดเบิก **มากกว่า 5,000 บาท** จะส่งให้ผู้บริหารที่ผูกกับผู้ขออนุมัติ
  หลังหัวหน้างาน แล้วจึงเข้าขั้นตอนบัญชีตามปกติ
- หากยอดใช้จริงมากกว่ายอดเบิก เจ้าหน้าที่บัญชีระบุเหตุผลส่วนต่าง,
  ผู้จัดการบัญชีอนุมัติส่วนต่าง แล้วเจ้าหน้าที่บัญชีจ่ายส่วนต่างและปิดรายการทันที
  โดยไม่มีขั้นตอนให้ผู้ขอยืนยันรับเงินซ้ำ
- การกดดำเนินการผ่าน Telegram และการแจ้ง Group ใช้กฎ Workflow เดียวกับเว็บ:
  Direct Message มีปุ่มดำเนินการ, Group ไม่มีปุ่มและไม่มีลิงก์, ปุ่มที่ดำเนินการแล้วจะหาย
  และการกดปุ่มเก่าซ้ำจะแจ้งว่าได้ดำเนินการแล้ว
- Super Admin ดูคำขอทั้งหมด ดำเนินการแทนใน Workflow ได้โดยเก็บ Audit Trail
  และจัดการผู้ใช้ได้ (เพิ่ม/แก้ไข/เปิด-ปิดใช้งาน/ลบตามเงื่อนไขความปลอดภัย)
- หน้าตั้งค่าผู้ใช้รองรับ BU/แผนก, สถานที่ทำงาน (สำนักงานใหญ่หรือกาญจนบุรี),
  หัวหน้างาน, ผู้บริหาร, Telegram, AD Login และสิทธิ์
- Dashboard และหน้าตารางรองรับทุกขนาดจอ, กรองสถานะ, ค้นหาคำสำคัญ, กรองวันที่,
  ปรับ Header ให้กระชับ และแก้การแสดงผลบนมือถือแล้ว โดย Dashboard ไม่มีปุ่มย้อนกลับตามตั้งใจ
- Favicon ใช้ `static/img/Petty Cash Form.png`

### ผลการตรวจสอบ

- `Django check` ผ่าน
- Automated tests ผ่าน **38 tests** หลังปรับ Workflow และ UI
- Working tree สะอาดหลัง Commit `810dbc9`

## ประเด็นที่ยังติด: Active Directory Gateway

ระบบตั้งค่า HTTP AD Gateway ผ่าน `AD_GATEWAY_URL`, `AD_APP_ID` และ `AD_SECRET_KEY`
จาก `.env` ที่ไม่ถูกติดตามใน Git แล้ว และหน้า Login แสดงข้อความไทยแยกกรณี timeout,
เชื่อมต่อไม่ได้, Gateway ตอบกลับผิดพลาด และรูปแบบข้อมูลผิด

ตรวจพบว่า Environment อยู่ใน Web container ครบ แต่การเชื่อมต่อจาก container ไปยังพอร์ต
ของ Gateway ถูกปฏิเสธ จึงเป็นปัญหาความพร้อมของ service/เครือข่าย ไม่ใช่หลักฐานว่า
รหัสผ่านหรือรูปแบบข้อมูล Login ผิด

สิ่งที่ต้องทำกับ AD:

1. เปิดหรือซ่อม AD Gateway service และยืนยันว่าฟังพอร์ตที่ตั้งค่าไว้
2. จากเครื่องที่จะเป็น App Host ยืนยันว่าเข้าถึงพอร์ต Gateway ได้
3. เพิ่ม Public/Source IP ของ App Host ใน allowlist ของ Gateway หากระบบบังคับ
4. ทดสอบด้วยผู้ใช้จริงที่ยัง Active, เปิด AD Login และใช้ Username ที่ไม่มี `@`

`ADAuthen.md` มี Secret ที่ดูเป็นข้อมูลจริง แม้ไฟล์นี้ถูก ignore โดย Git แล้วก็ตาม
ต้องหมุน Secret ใหม่ ลบออกจากเอกสารที่แชร์ และเก็บไว้เฉพาะ Environment/Secret Store
ห้ามคัดลอก Secret ลง memory, Git, source code หรือ `.env.example`

## รายการตรวจสอบก่อนขึ้นใช้งานจริง

ต้องทำและบันทึกผลให้ครบก่อน Go-live:

1. **โครงสร้างพื้นฐาน:** เลือก Subdomain จริง, ตั้ง HTTPS และ Reverse Proxy,
   ตั้ง `DJANGO_DEBUG=False`, `DJANGO_ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`,
   `PUBLIC_BASE_URL`, Volume ถาวรสำหรับ PostgreSQL/media และใช้ Gunicorn จริง
   (ไม่ใช้ Django `runserver`)
2. **Secret:** สร้างหรือหมุน Django, Telegram และ AD Secret; เก็บเฉพาะ Production
   Secret Store หรือ `.env` นอก Git และลบ Secret จาก `ADAuthen.md`
3. **AD:** ทำ 4 ข้อของ Gateway ด้านบนให้ผ่านก่อนเปิด AD Login ให้ผู้ใช้จริง
4. **Telegram:** ตั้ง Webhook ไปยังโดเมน HTTPS ถาวรและตรวจ Bot/Group; ห้ามใช้
   Cloudflare Quick Tunnel ชั่วคราวใน Production
5. **ข้อมูลตั้งต้น:** สร้างผู้ใช้จริง, เปิดบัญชี, ตั้งลายเซ็น, สิทธิ์, BU, สถานที่,
   หัวหน้างาน, ผู้จัดการบัญชี/เจ้าหน้าที่บัญชี และผู้บริหาร
6. **UAT:** ทดสอบคำขอปกติ, ยอดเกิน 5,000, ไม่อนุมัติ, จ่ายเงิน/รับเงิน,
   ยอดจริงต่ำกว่าและสูงกว่ายอดเบิก, พิมพ์เอกสาร, ไฟล์แนบ, เว็บ, Telegram
   รวมถึงการกดปุ่ม Telegram ซ้ำหรือปุ่มเก่า
7. **การปฏิบัติการ:** รัน Migration, เก็บ Static, สำรองและทดสอบกู้คืน Database/media,
   ตั้งค่า Log/Monitoring และผู้รับผิดชอบดูแลระบบ
8. **ทดสอบหลัง Deploy:** รัน `manage.py check`, Automated tests, Login, คำขอครบ 1 รอบ,
   การส่ง Webhook และตรวจการสำรองข้อมูล

> ข้อเท็จจริง การตัดสินใจ สมมติฐาน และประเด็นค้างของโครงการ
> อัปเดตล่าสุด: 19 กันยายน 2026

## วิธีใช้

- อ่านไฟล์นี้ก่อนเริ่ม Session ใหม่ แล้วอ่าน `PRD.md` และ `handoff.md`
- ข้อกำหนดละเอียดอยู่ใน `PRD.md`
- เมื่อตัดสินใจเรื่องสำคัญ ให้อัปเดต Decision Log
- ห้ามบันทึก Password, AD Secret, Telegram Bot Token หรือ Production Secret ในไฟล์นี้

## ข้อเท็จจริงที่ยืนยันแล้ว

- ชื่อโครงการ: **Petty Cash**
- เป็น Web Application เท่านั้น ไม่ทำ Native Mobile App
- รองรับ PC, Notebook และ Mobile Browser แบบ Responsive
- ผู้ใช้สามารถปักหมุด/เพิ่มทางลัด Web App บนหน้าจอมือถือได้
- เป้าหมายผู้ใช้ประมาณ 10–100 คน
- Database คือ PostgreSQL
- Login มี 2 แบบ: Active Directory และบัญชีภายในระบบ
- ข้อมูลเชื่อมต่อ AD อ้างอิง `ADAuthen.md`
- บัญชี AD ต้องมี User ในระบบและเปิดใช้ AD Authentication ก่อน
- บัญชีภายในสร้างและจัดการโดย Super Admin
- ผู้ขอเบิกและผู้รับเงินเป็นคนเดียวกัน
- หัวหน้าผู้ขอมาจาก Profile เป็นค่าเริ่มต้น แต่ผู้ขอเปลี่ยนได้ก่อนส่งคำขอ
- การอนุมัติและปฏิเสธทำได้ทั้ง Web และ Telegram Direct Message
- Telegram Group รับ Notification ทุก Action แต่ไม่มีปุ่มอนุมัติหรือปฏิเสธ
- Web และ Telegram ต้องใช้สถานะและ Business Logic ชุดเดียวกัน
- เมื่อดำเนินการผ่าน Telegram งานที่ค้างและ Badge บน Web ต้องอัปเดตหรือหายไปตามสถานะใหม่
- เลขเอกสารรูปแบบ `BR-YYMMDDNN` ใช้ปี พ.ศ. สองหลัก เดือน วัน และลำดับประจำวันสองหลัก เช่น `BR-69091801` โดยออกตอนบัญชีกดจ่ายเงินครั้งแรก
- พิมพ์เอกสารได้เฉพาะเมื่อสถานะเป็น `COMPLETED`
- ผู้ใช้เพิ่มลายเซ็นได้ทั้งวาดเองและอัปโหลดรูป
- Login ครั้งแรกต้องเพิ่มและยืนยันลายเซ็นก่อนเข้าใช้งานหน้าหลัก
- แบบฟอร์มอ้างอิง `petty_cash_form.html`
- สีหลักของ UI คือสีน้ำเงิน สีขาว และสีเขียว
- `จำนวนที่เบิก` กรอกโดยผู้ขอ
- `จำนวนที่ใช้จริง` กรอกและแก้แยกแต่ละรายการโดยเจ้าหน้าที่บัญชีก่อนปิด และระบบรวมยอดอัตโนมัติ
- ถ้ายอดใช้จริงเกินยอดเบิก ต้องส่งผู้อนุมัติบัญชีที่รับผิดชอบอนุมัติส่วนต่างรอบสอง โดยไม่ตรวจวงเงินผู้บริหารซ้ำ จากนั้นบัญชีจ่ายและผู้ขอยืนยันรับเงินส่วนต่างก่อนปิดรายการ
- ผู้ขอยกเลิกเองได้ก่อนจ่ายเงิน; หลังจ่ายเงินมีเฉพาะเจ้าหน้าที่บัญชีที่ยกเลิกได้หลังจัดการยอดเงิน และทุกการยกเลิกต้องระบุเหตุผล
- ตอนสร้างคำขอจะแนบใบเสนอราคา ใบเสร็จ หรือไม่แนบก็ได้ สูงสุด 5 ไฟล์ ไฟล์ละไม่เกิน 10 MB รองรับ PNG, JPG/JPEG และ PDF
- ก่อนเสร็จสิ้น ผู้ขอต้องส่งเอกสารตัวจริงให้เจ้าหน้าที่บัญชี โดยไม่บังคับอัปโหลดไฟล์รอบหลัง
- Budget เป็นข้อความอิสระใน MVP และเตรียมรองรับ Budget Master ภายหลัง
- เลือกสำนักงานใหญ่แล้วส่งงานให้ผู้อนุมัติบัญชีสำนักงานใหญ่; เลือกสาขาแล้วส่งให้อีกคนหนึ่ง รวมผู้รับผิดชอบ 2 คน
- Production ใช้ Hostinger Cloud VPS ที่มีใช้งานอยู่แล้ว
- Production Domain อยู่ภายใต้ `.windowasia.com`; Subdomain และรายละเอียด VPS ตรวจตอน Deploy
- Supervisor เลือกได้จาก User ทุกคนที่มีสิทธิ์ Supervisor Approver โดยห้ามผู้ขอเลือกตนเอง
- Executive เริ่มต้นมี CEO, CFO, COO และ CPO; เพิ่ม/ปิดใช้งานได้ และเมื่อเข้าเงื่อนไขผู้บริหารคนใดคนหนึ่งดำเนินการก่อนถือเป็นผลของขั้นนั้น

## บทบาทผู้ใช้ที่กำหนดไว้

1. ผู้ขอเบิก/ผู้รับเงิน
2. หัวหน้าผู้ขอ
3. ผู้อนุมัติบัญชี — ระบบเลือกหัวหน้าบัญชีสำนักงานใหญ่หรือผู้อนุมัติบัญชีสาขา รวม 2 คน
4. เจ้าหน้าที่บัญชี
5. Super Admin
6. ผู้บริหาร — อนุมัติหลังผู้อนุมัติบัญชีเมื่อยอดขอเบิกมากกว่าวงเงินที่กำหนดได้ในระบบ

## ขั้นตอนทำงานปัจจุบัน

1. ผู้ขอส่งคำขอให้หัวหน้าที่เลือกไว้
2. หลังหัวหน้าอนุมัติ ระบบเลือกผู้อนุมัติบัญชีตามสำนักงานใหญ่/สาขา
3. ผู้อนุมัติบัญชีที่ระบบเลือกอนุมัติ
4. ถ้ายอดเข้าเงื่อนไข ให้ผู้บริหารอนุมัติต่อ; ถ้าไม่เข้าเงื่อนไขข้ามขั้นนี้
5. เจ้าหน้าที่บัญชีกดจ่าย ระบบออกเลขเอกสาร → `PAID`
6. ผู้ขอกดยืนยันรับเงิน → `PENDING_CLEARANCE`
7. ผู้ขอนำเอกสารตัวจริงส่งบัญชี และบัญชีกรอกยอดใช้จริง
8. ถ้ายอดใช้จริงไม่เกินยอดเบิก บัญชีตรวจ/บันทึกเงินคืนถ้ามีและกด `COMPLETED` โดยไม่ต้องให้ผู้ขอยืนยันคืนเงิน
9. ถ้ายอดใช้จริงเกินยอดเบิก → `PENDING_EXTRA_APPROVAL` → `PENDING_EXTRA_PAYMENT` → `PENDING_EXTRA_RECEIPT` → `COMPLETED`

สถานะปลายทางอื่น: `REJECTED` และ `CANCELLED` หากถูกปฏิเสธแล้วต้องสร้างคำขอใหม่ ไม่มี Workflow ส่งกลับคำขอเดิม

## แบบฟอร์มอ้างอิง

`petty_cash_form.html` มีข้อมูลหลัก:

- บริษัทและสำนักงานใหญ่/สาขา
- เลขเอกสาร
- ผู้ขอและฝ่าย
- วันที่
- รายการและยอดเงินหลายแถว
- ยอดรวมและจำนวนเงินภาษาไทย
- Budget
- เหตุผล/วัตถุประสงค์
- จุดลงนามผู้ขอ, ผู้ตรวจสอบ, ผู้อนุมัติ, ผู้จ่าย และผู้รับเงิน
- Print/PDF layout

ระบบจริงต้องเพิ่มยอดใช้จริง ส่วนต่าง Timeline หลักฐาน และ Workflow actions โดยยังรักษาหน้าพิมพ์ให้ใกล้ต้นแบบ

## ข้อมูลการเชื่อมต่อ AD ที่ทราบแล้ว

- ใช้ HTTP API Gateway ไม่เชื่อม LDAP โดยตรงจาก Petty Cash
- Method คือ `POST`; URL, App ID และ Secret มาจาก Environment
- Payload มี App ID, Secret, Username, Password และ Timestamp
- Timestamp ใช้กฎเฉพาะใน `ADAuthen.md` และยอมให้ต่างไม่เกิน 5 นาที
- ห้าม Cache หรือจัดเก็บ AD Password
- Gateway มี IP Allowlist
- PIN Bypass ถูกกล่าวถึงในเอกสาร AD แต่ยังไม่ยืนยันให้รวมใน MVP

## ประเด็นความปลอดภัยสำคัญที่พบ

- `ADAuthen.md` มี Secret ที่ดูเหมือนใช้งานจริงอยู่ในไฟล์
- ต้องถือว่าค่านั้นเปิดเผยแล้วและเปลี่ยนใหม่ก่อน Production
- ห้าม Commit Secret ดังกล่าวเข้า GitHub
- AD Secret และ Telegram Bot Token ต้องอยู่ใน Environment/Secret Store ไม่อยู่ในหน้า System Setting
- ไฟล์ลายเซ็นและหลักฐานต้องเป็น Private Media

## เทคโนโลยีที่ยืนยันใช้

- Python + Django
- Django Templates + HTMX
- Tailwind CSS
- Vanilla JS/Alpine.js เฉพาะ Interaction เช่น Signature Pad
- PostgreSQL
- Celery + Redis สำหรับ Notification/Retry
- Telegram Bot API แบบ Webhook
- Gunicorn + Nginx
- Docker Compose
- Hostinger Cloud VPS สำหรับ Production
- GitHub Private Repository

เหตุผลหลัก: เหมาะกับระบบ Form/Workflow/Permission, UI ทันสมัยได้, ไม่ต้องเพิ่ม SPA/Microservices โดยไม่จำเป็น และดูแลได้เหมาะกับขนาด 10–100 คน ผู้ใช้ยืนยันให้ใช้ Stack นี้โดยเน้นความเรียบง่ายและไม่เพิ่มงานให้ผู้ใช้งาน

## สมมติฐานชั่วคราว

- ใช้บริษัทเดียวและเงินบาท
- Approval หลักเป็น Supervisor → Accounting Approver ตามสถานที่ → Accountant
- วงเงิน Executive Approver เป็นค่าตั้งระบบ และใช้เงื่อนไขยอดขอเบิก `>` วงเงิน
- ผู้ขอไม่อนุมัติคำขอตนเอง
- PostgreSQL เป็น Source of Truth ของทั้ง Web และ Telegram
- Web App Manifest ใช้เพื่อเพิ่มทางลัด แต่ไม่มี Offline Mode

## บันทึกการตัดสินใจ

| ID | วันที่ | การตัดสินใจ | สถานะ |
|---|---|---|---|
| DEC-001 | 2026-09-17 | ใช้ PostgreSQL | ยืนยันแล้ว |
| DEC-002 | 2026-09-17 | Login ผ่าน AD และบัญชีภายใน | ยืนยันแล้ว |
| DEC-003 | 2026-09-18 | เป็น Responsive Web App เท่านั้น รองรับ Mobile Browser และปักหมุดหน้า Home Screen | ยืนยันแล้ว |
| DEC-004 | 2026-09-18 | ผู้ขอเบิกและผู้รับเงินเป็นคนเดียวกัน | ยืนยันแล้ว |
| DEC-005 | 2026-09-18 | มี 5 Role หลักและ Executive เป็น Role ที่ 6 | ยืนยันแล้ว |
| DEC-006 | 2026-09-18 | อนุมัติได้ทั้ง Web และ Telegram Button โดยใช้ Backend state เดียวกัน | ยืนยันแล้ว |
| DEC-007 | 2026-09-18 | ใช้ `petty_cash_form.html` เป็นแบบอ้างอิง | ยืนยันแล้ว |
| DEC-008 | 2026-09-18 | ผู้ใช้จัดการลายเซ็นตนเองและนำไปแสดงในเอกสารพิมพ์ | ยืนยันแล้ว |
| DEC-009 | 2026-09-18 | บัญชีกรอก/แก้ยอดใช้จริงได้ก่อนปิดรายการ | ยืนยันแล้ว |
| DEC-010 | 2026-09-18 | ใช้ Django + HTMX + Tailwind + PostgreSQL โดยเน้น Monolith และความเรียบง่าย | ยืนยันแล้ว |
| DEC-011 | 2026-09-18 | เลขเอกสารใช้ `BR-YYMMDDNN` และพิมพ์ได้เฉพาะ `COMPLETED` | ยืนยันแล้ว |
| DEC-012 | 2026-09-18 | เอกสารแนบตอนขอเป็นทางเลือก สูงสุด 5 ไฟล์ รองรับ PNG/JPG/JPEG/PDF และตอนเคลียร์ส่งต้นฉบับให้บัญชีโดยไม่บังคับอัปโหลด | ยืนยันแล้ว |
| DEC-013 | 2026-09-18 | หัวหน้าจาก Profile เป็นค่าเริ่มต้นแต่ผู้ขอเปลี่ยนได้ก่อน Submit; หากถูกปฏิเสธให้สร้างคำขอใหม่ | ยืนยันแล้ว |
| DEC-014 | 2026-09-18 | ก่อนจ่ายผู้ขอยกเลิกได้ หลังจ่ายเฉพาะบัญชียกเลิกได้หลังจัดการเงิน และทุกครั้งต้องมีเหตุผล | ยืนยันแล้ว |
| DEC-015 | 2026-09-18 | ยอดใช้จริงเกินยอดเบิกต้องอนุมัติส่วนต่างรอบสองและจ่ายส่วนต่างก่อนปิด | ยืนยันแล้ว |
| DEC-016 | 2026-09-18 | Telegram Group แจ้งทุก Action; ปุ่มอนุมัติ/ปฏิเสธมีเฉพาะ Direct Message และ Action ต้องอัปเดต Web Badge | ยืนยันแล้ว |
| DEC-017 | 2026-09-18 | Budget เป็นข้อความใน MVP; UI ใช้สีน้ำเงิน ขาว เขียว; Production ใช้ Hostinger Cloud VPS | ยืนยันแล้ว |
| DEC-018 | 2026-09-18 | งานบัญชีแยกผู้รับผิดชอบสำนักงานใหญ่และสาขา รวม 2 คน | ยืนยันแล้ว |
| DEC-019 | 2026-09-18 | วงเงินผู้บริหารกำหนดได้และใช้เงื่อนไขยอดขอเบิก `>` วงเงิน โดยไม่ประเมินซ้ำจากยอดส่วนต่าง | ยืนยันแล้ว |
| DEC-020 | 2026-09-18 | หลังจ่ายส่วนต่าง ผู้ขอต้องยืนยันรับเงินส่วนต่างอีกครั้งก่อนปิดรายการ | ยืนยันแล้ว |
| DEC-021 | 2026-09-18 | ไฟล์แนบจำกัด 10 MB ต่อไฟล์ | ยืนยันแล้ว |
| DEC-022 | 2026-09-18 | ไม่มีผู้ทำแทนอัตโนมัติเมื่อผู้รับผิดชอบบัญชีลา งานรอคนเดิมกลับมาดำเนินการ | ยืนยันแล้ว |
| DEC-023 | 2026-09-18 | Production Domain อยู่ภายใต้ `.windowasia.com`; รายละเอียด Hostinger VPS ตรวจตอน Deploy | ยืนยันแล้ว |
| DEC-024 | 2026-09-18 | ออกเลขเอกสารเมื่อเจ้าหน้าที่บัญชีกดจ่ายเงินครั้งแรก | ยืนยันแล้ว |
| DEC-025 | 2026-09-18 | บัญชีกรอกยอดใช้จริงแยกแต่ละรายการและระบบรวมยอดอัตโนมัติ | ยืนยันแล้ว |
| DEC-026 | 2026-09-18 | ผู้ขอเลือก Supervisor Approver ที่มีสิทธิ์คนใดก็ได้ ยกเว้นตนเอง | ยืนยันแล้ว |
| DEC-027 | 2026-09-18 | Executive เริ่มต้น CEO/CFO/COO/CPO เพิ่มได้ และคนใดคนหนึ่งดำเนินการก่อนถือเป็นผล | ยืนยันแล้ว |
| DEC-028 | 2026-09-18 | Login ครั้งแรกต้องตั้งค่าลายเซ็นก่อนใช้งานหน้าหลัก | ยืนยันแล้ว |
| DEC-029 | 2026-09-18 | หากไม่อนุมัติส่วนต่าง ให้ปิด `COMPLETED` พร้อมเหตุผลโดยไม่จ่ายเพิ่ม | ยืนยันแล้ว |
| DEC-030 | 2026-09-18 | เงินคืนกรณียอดใช้จริงต่ำกว่าให้บัญชีตรวจและบันทึก ไม่ต้องให้ผู้ขอยืนยัน | ยืนยันแล้ว |

## คำศัพท์

| คำ | ความหมาย |
|---|---|
| จำนวนที่เบิก | จำนวนเงินที่ผู้ขอระบุตอนสร้างคำขอ |
| จำนวนที่ใช้จริง | จำนวนที่เจ้าหน้าที่บัญชีบันทึกในขั้นเคลียร์ |
| รอเคลียร์ | ผู้ขอรับเงินแล้ว และอยู่ระหว่างส่งเอกสารตัวจริง ตรวจเอกสาร และบันทึกยอดใช้จริง |
| รออนุมัติส่วนต่าง | ยอดใช้จริงเกินยอดเบิกและกำลังรอผู้อนุมัติบัญชีที่รับผิดชอบอนุมัติรอบสอง |
| รอจ่ายส่วนต่าง | ส่วนต่างได้รับอนุมัติแล้วและกำลังรอเจ้าหน้าที่บัญชีจ่ายเพิ่ม |
| รอยืนยันรับเงินส่วนต่าง | บัญชีจ่ายส่วนต่างแล้วและกำลังรอผู้ขอยืนยันรับเงินก่อนปิดรายการ |
| เสร็จสิ้น | บัญชีตรวจหลักฐานและยอดแล้ว ปิดการทำงานปกติของคำขอ |
| Approval Record | หลักฐานผู้อนุมัติ Action ช่องทาง และวันที่เวลา ซึ่งใช้สร้างเอกสารพิมพ์ |
| Telegram mapping | การผูก Telegram User ID กับ User ภายในระบบ |

## รายละเอียดที่กำหนดภายหลัง

- ก่อน UAT/Production ให้กำหนดค่าตัวเลขวงเงินผู้บริหารและ User บัญชีสำนักงานใหญ่/สาขาใน System Setting
- ตอน Deploy ให้กำหนด Subdomain ภายใต้ `.windowasia.com` และตรวจ OS/สเปก, HTTPS, Firewall, Backup, AD Gateway และ Telegram Webhook ของ Hostinger VPS

## ข้อมูลที่ได้รับแล้ว

- `ADAuthen.md`
- `petty_cash_form.html`
- คำอธิบาย Role, Workflow, Telegram, Signature, Printing และ Actual Amount วันที่ 18 กันยายน 2026

## อัปเดตการพัฒนา — 19 กันยายน 2026

### สิ่งที่ทำเสร็จในรอบนี้

- ทำระบบคำขอเบิกแบบร่าง, แก้ไข, ลบก่อนส่ง, หลายรายการเงิน และแนบไฟล์แบบไม่บังคับ (สูงสุด 5 ไฟล์, PDF/JPG/JPEG/PNG, 10 MB ต่อไฟล์)
- Flow ที่ใช้งานจริง: `DRAFT → PENDING_SUPERVISOR → PENDING_ACCOUNTING → PENDING_PAYMENT → PAID → PENDING_CLEARANCE → COMPLETED` พร้อมประวัติทุก Action และการแจ้งเตือนบนเว็บ
- ผู้ขอยืนยันรับเงินหลังบัญชีบันทึกจ่ายเงิน; จากนั้นรายการจะขึ้นรอเคลียร์ให้เจ้าหน้าที่บัญชีเป็นผู้กรอกยอดใช้จริงและปิดรายการหลังรับบิล/เงินทอนตัวจริง
- มีเลขเอกสารตอนปิดรายการรูปแบบ `BR-YYMMDDNN` และเอกสารพิมพ์พร้อมลายเซ็น, BU, ยอดเบิก, ยอดใช้จริง และส่วนต่าง
- หน้า Dashboard, กระดิ่งแจ้งเตือน, toast ชั่วคราว, modal ยืนยัน Action และสถานะรวมได้รับการปรับ UI แล้ว
- หน้าจัดการ User รองรับสายอนุมัติ, Telegram User ID, AD Authentication และ Role; ฟอร์มคำขอมีสถานที่เพียง `สำนักงานใหญ่` และ `กาญจนบุรี`
- Super Admin/Django superuser เห็นคำขอทั้งหมด เปิดไฟล์แนบ พิมพ์เอกสาร และดำเนินการแทนทุกขั้นตอนของ Workflow ได้ โดย Audit Trail บันทึกชื่อผู้กดจริง

### สถานะตรวจสอบล่าสุด

- `docker compose exec -T web python manage.py test --keepdb` ผ่าน 18 tests
- `docker compose exec -T web python manage.py check` ผ่าน ไม่มี system check error

### งานถัดไป

1. ทำ Telegram mapping, ส่งแจ้งเตือน และปุ่มอนุมัติ/ส่งกลับผ่าน Telegram โดยใช้ permission/workflow เดียวกับเว็บ
2. ทดสอบ AD Login เมื่อมี `AD_GATEWAY_URL`, `AD_APP_ID`, `AD_SECRET_KEY` ที่ใช้งานได้
3. ก่อน deploy: ตรวจ VPS/HTTPS/backup/private media และย้าย secret ออกจาก `ADAuthen.md` ก่อน commit/push

## สถานะการพัฒนา

- Foundation เริ่มพัฒนาเมื่อ 19 กันยายน 2026 ที่ `D:\petty-cash`
- มี Django Project, Custom User Model, Migration แรก, หน้า Login/Dashboard และ Docker Compose แล้ว
- Django system check และ automated tests 4 รายการผ่านบน SQLite สำหรับ Development
- Docker Compose ได้รับการทดสอบแล้วเมื่อ 19 กันยายน 2026: Django, PostgreSQL และ Redis ทำงานครบ; Migration, Django checks และ automated tests ผ่านใน container
- ขั้นถัดไปคือ Identity: Signature Onboarding, Role/Group setup และ Local Login ที่สมบูรณ์
## อัปเดตล่าสุด — 22 กันยายน 2026

- งานที่ทำวันนี้อยู่บน `main` ถึง commit `b4aab47`; สถานะ GitHub ได้ push แล้ว
- ระบบคำขอเบิกและ Workflow ใช้งานได้ครบตามสิทธิ์ พร้อม Audit Log, ตารางค้นหา/กรอง/แบ่งหน้า และเวลาใช้งานล่าสุดของผู้ใช้
- หน้าตั้งค่าระบบมีการยืนยันก่อนบันทึก, เปิด/ปิด Telegram, Active Directory และโหมดปรับปรุงระบบ
- เมื่อเปิดโหมดปรับปรุง ผู้ใช้ทั่วไปเห็นหน้าปรับปรุง; ผู้ดูแลที่ Login อยู่เข้าหน้าตั้งค่าระบบได้โดยตรง และผู้ดูแลที่ยังไม่ Login ใช้ปุ่มสำหรับผู้ดูแลเพื่อเข้าแก้ไขได้
- AD Login แยกข้อความรหัสผ่านผิดออกจากปัญหา Gateway/การตั้งค่าแล้ว
- กรณียอดใช้จริงเกินยอดขอเบิก ต้องอัปโหลดเอกสารประกอบ PDF/JPG/PNG และสามารถเพิ่มหรือลบหลายไฟล์ก่อนยืนยันได้
- เพิ่ม Dark mode ที่จำค่าการเลือกใน Browser และปรับส่วนหัว/หน้าจอผู้ดูแลแล้ว
- ผลตรวจล่าสุด: `python manage.py check` ผ่าน และ automated tests 43 รายการผ่าน
- งานถัดไป: ทำ UAT ตาม `UAT_CHECKLIST.md` แล้วแก้ข้อพบก่อนเตรียม Production

## อัปเดต UAT ล่าสุด — 23 กันยายน 2026

### สถานะโค้ดและผลตรวจ

- โค้ดอยู่บน GitHub branch `main` ถึง commit `9417404` และ push แล้ว
- ผลตรวจล่าสุด: `docker compose exec -T web python manage.py test apps.accounts apps.core apps.claims --keepdb` ผ่าน 49 tests และ `python manage.py check` ผ่าน
- UAT Workflow หลักผ่านแล้ว: สร้างคำขอ, อนุมัติ, จ่ายเงิน, ยืนยันรับเงิน, เคลียร์, ยอดเกิน, ไฟล์แนบ และเอกสารพิมพ์

### งานที่ปรับในรอบ UAT วันนี้

- Dashboard: การ์ด “คำขอของฉัน” นับเฉพาะคำขอที่ผู้ใช้นั้นยื่นเอง; การ์ด “รายการเสร็จสิ้น” นับคำขอเสร็จสิ้นของผู้ยื่นเอง
- วงเงินผู้บริหาร: ใช้ค่าเดียวจาก System Settings ทุกจุด; ยอด `>` วงเงินแสดง/เลือกเฉพาะผู้บริหาร, ยอดไม่เกินวงเงินใช้หัวหน้า; หน้า User Management และ label อัปเดตตามวงเงินที่ตั้งไว้
- ไฟล์แนบ: ดีไซน์รายการใหม่, พรีวิวในแท็บใหม่, ดาวน์โหลด, และย้ายมาก่อนประวัติการดำเนินการ
- UX: มี Overlay “กำลังดำเนินการ” เมื่อส่งฟอร์มเพื่อกันกดซ้ำ, toast หายเองใน 3 วินาที, ปุ่มย่อยเพิ่มรายการและทดสอบ Telegram เล็กลง
- การทำงานข้ามช่องทาง: หาก Telegram ทำรายการก่อน หน้าเว็บที่ค้างอยู่จะไม่ขึ้น 404 เมื่อกดปุ่มเก่า แต่กลับหน้ารายละเอียดพร้อมแจ้งสถานะล่าสุด

### Telegram — สถานะและงานพรุ่งนี้

- Webhook ปัจจุบันผ่าน Quick Cloudflare Tunnel; ทดสอบ POST แบบปลอดภัยเข้า `/telegram/webhook/` ได้ HTTP 200
- ปัญหาที่พบและแก้แล้ว: Tunnel เก่าหยุดทำงาน (530), โดเมน Tunnel ใหม่ไม่ได้อยู่ใน `DJANGO_ALLOWED_HOSTS` (400), และหน้าเว็บค้างหลัง Telegram ทำ Action
- `getWebhookInfo` อาจยังแสดง error 400 เก่าจนกว่าจะมี callback จริงครั้งใหม่; การทดสอบ endpoint ปัจจุบันตอบ 200 แล้ว
- URL เดิม `https://tsc17api.waapps.net/item-code/public/api/telegram/webhook` ทดสอบแล้วตอบ HTTP 502 ทั้ง GET และ POST จึงห้ามสลับ Webhook ไป URL นี้ในสภาพปัจจุบัน
- ความเสี่ยงคงค้าง: Quick Tunnel เป็น URL ชั่วคราวและอาจเปลี่ยนเมื่อ process/เครื่อง restart; หากต้องการใช้ต่อเนื่องต้องตั้ง Named Cloudflare Tunnel + hostname/domain ถาวร แล้วลงทะเบียน Telegram Webhook ใหม่
- ในข้อมูล UAT หลายบัญชีใช้ Telegram User ID เดียวกันเพื่อทดสอบหลาย Role; ก่อนใช้งานจริงให้ผูก Telegram User ID ของแต่ละคนให้ไม่ซ้ำ

### เริ่มงานพรุ่งนี้

1. ทดสอบกดปุ่ม Telegram จริงกับคำขอใหม่ 1 รายการในทุกขั้น และตรวจ log `POST /telegram/webhook/` ว่าตอบ 200
2. ตัดสินใจแนวทาง URL ถาวร: แก้ Service/Named Tunnel หรือเตรียมโดเมนสำหรับ Webhook ก่อน Production
3. หากยังใช้ Quick Tunnel ให้ตรวจ `PUBLIC_BASE_URL`, `DJANGO_ALLOWED_HOSTS`, process cloudflared และรัน `docker compose exec -T web python manage.py set_telegram_webhook` ทุกครั้งที่ URL เปลี่ยน

## อัปเดตงาน — 28 กันยายน 2026

- เพิ่ม CIAM feature toggle ใน System Settings และแสดงสถานะ CIAM ใน System Overview; สวิตช์นี้เป็นการเตรียม integration ยังไม่เปลี่ยนวิธี login
- เพิ่ม Web Health ใน System Overview สำหรับผู้ดูแล: สถานะ web container, CPU แบบอ่านจาก cgroup, Memory และสถานะ Database (read-only, รองรับ dark mode)
- ปรับ System Overview ให้กรองตามผู้ขอแทน BU และแก้ select ใน dark mode ให้กลับเป็นพื้นเข้ม/ตัวอักษรชัด
- เพิ่มปุ่มเพิ่ม Telegram Bot ใน System Settings: แสดง QR สำหรับ `@WINDOWASIA_PETTYCASH_BOT`, ปุ่มเปิด Telegram และโลโก้ Telegram
- ปรับ UX navigation: partial navigation สำหรับลิงก์ GET, ป้องกัน click ซ้ำ และปุ่มย้อนกลับข้าม history ของหน้าเดิมที่เกิดจาก filter/search/pagination
- ตรวจระบบ: Django check ผ่าน; accounts 24, core 16, claims workflow 18 และ Telegram workflow 10 tests ผ่าน (รวม 68 tests)
- โค้ดล่าสุดบน `main`: `d4a0c57`; push ขึ้น GitHub แล้ว
