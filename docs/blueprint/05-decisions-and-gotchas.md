# 05 — Architecture Decisions & Gotchas (Petty Cash)

## 1. Architecture Decision Records (ADRs)

- **ADR-01: Zero `.env` Dependency for Integrations:** CIAM, AD Gateway, and Telegram runtime configurations live in `SystemSettings` (`SecretTextField` encrypted at rest), editable at runtime without container rebuilds.
- **ADR-02: Server-Side PKCE Session + `ciam_sub` Binding:** `code_verifier`, `state`, and return target are stored in Django server-side sessions (not browser `sessionStorage`), and SSO users bind strictly to `User.ciam_sub` to prevent account takeover on username reuse.
- **ADR-03: Clock-Skew-Proof Bot Timing Guard (`v2.16.0`):** `login_challenge` compares `server_now - signed_server_ts` (HMAC-SHA256 with `SECRET_KEY` + `SECRET_KEY_FALLBACKS`) so client clock skew and browser password managers never cause false rejections.
- **ADR-04: Background Polling Isolation from Idle Timeout:** `IdleTimeoutMiddleware` enforces both `ciam_session_ttl_minutes` and `ciam_idle_timeout_minutes`, while excluding `/notifications/feed/`, `/settings/overview/health/`, and `/profile/telegram/check/` from resetting `last_activity_at`.
- **ADR-05: In-App System Blueprint Without Extra Dependencies:** `apps/core/blueprint.py` reads the whitelisted `docs/blueprint/*.md` files and renders HTML + Mermaid blocks in pure Python without adding external Markdown libraries to `requirements.txt`.
- **ADR-06: Zero-Trust Coordinated SSO Idle Logout & `prompt=login` Enforcement (`v2.17.0`):** On idle timeout, active SSO sessions revoke both Spoke and CIAM central sessions via `{ciam_base_url}/api/v1/oauth/logout?full_logout=1&reason=idle_timeout` before returning to `/login/?reason=idle_timeout`, and store `sso_force_reauth_reason=idle_timeout` in Django session (mirrored in `sessionStorage` on `/login/`) so any subsequent SSO click appends `&prompt=login&reason=idle_timeout` until login succeeds. Local or Break-Glass sessions fall back directly to Spoke `/login/?reason=idle_timeout`.
- **ADR-07: OWASP API Security Top 10 (2023) & ThaiCERT Hardening (`v2.18.0`):**
  - *Two-Profile SSRF Guard (`apps/core/url_safety.py`):* Always blocks Cloud Metadata/Link-Local (`169.254.0.0/16`, `fe80::/10`, `fd00:ec2::254`, `metadata.google.internal`) and embedded credentials (`user:pass@`) on all outbound URLs/hosts, while allowing internal corporate/Docker LAN hosts for `ciam_base_url` and `ad_gateway_url` (`allow_private=True`) and enforcing strict public HTTPS (`allow_private=False`) for `public_base_url` plus same-origin `jwks_uri` checks in `ciam_test_connection`. All outbound `requests` calls pass `allow_redirects=False`.
  - *2 MB JSON/Webhook Cap vs. Multipart Uploads:* `JsonPayloadLimitMiddleware` caps `/api/`, `/telegram/webhook/`, and `/line/webhook/` at 2 MB (`HTTP 413`) without blocking claim attachment, slip, or Excel uploads.
  - *`SAMEORIGIN` Preview Exception:* Default `X_FRAME_OPTIONS = "DENY"` is preserved globally while attachment, slip, reference, and email preview views keep `@xframe_options_sameorigin` / `SAMEORIGIN` so in-app modals remain functional.
  - *Read-Only `AUDITOR` (`ผู้ตรวจสอบ`) Separation:* `can_view_audit_and_blueprint(user)` grants read-only GET access to System Blueprint, Overview, Web Health, and Operations/Audit Logs without passing `can_manage_users(user)` or any write/POST endpoint.
  - *Scoped Rate Limits & Pagination Cap:* `apps/accounts/rate_limit.py` protects SSO, outbound test messages, exports, and `/admin/login/` (`AdminLoginRateLimitMiddleware`) without altering `verify_bot_defense`'s 3-tuple return signature. `apps/core/pagination.py` caps web table pages at `100` rows (mapping legacy `page_size=all` to `100`), while M2M directory API preserves full default output for CIAM 04:00 AM reconciliation with optional `?limit=`/`?offset=`.
- **ADR-08: Entry-Origin-Aware Logout (`v2.19.0`):** `login_view` and `sso_login_redirect` record `sso_launch_origin = "direct"`, while `sso_start_view` records `"portal"` only when `?launch=portal` is present. Manual `logout_view` routes Local sessions strictly to `/login/`, Direct SSO sessions to `{ciam_base_url}/api/v1/oauth/logout?full_logout=1&post_logout_redirect_uri=...` (returning to `/login/`), and Portal SSO sessions to `?return_to_portal=1&post_logout_redirect_uri=...`.
- **ADR-09: Admin-Only Settings, Windows-Aligned Event Taxonomy & Non-Blocking Log Ingestion (`v2.20.0`):**
  - *Strict `403` on Settings:* `/settings/system/` returns `HTTP 403 Forbidden` for non-admin roles (including `AUDITOR`), and `system_overview.html` hides the `system_settings` link from non-admins.
  - *Additive `TransactionLog` Columns:* `event_id`, `severity`, and `ciam_shipped_at` extend `core_transactionlog` without altering existing migrations (`0030`–`0034`) or `AdminAuditLog` workflows. Missing events (`4625`, `4634`, `4719`, `4720`–`4738`, `5602`) are logged alongside existing handlers.
  - *Fail-Silent Shipping & Heartbeat Fallback:* `apps/core/ciam_log_shipper.py` redacts sensitive keys, runs via `transaction.on_commit` on a bounded worker (`timeout=2.5s`, `allow_redirects=False`, SSRF guarded), and auto-disables during Django tests unless `CIAM_LOG_SHIPPING_ENABLED=True`. Any unshipped logs (`ciam_shipped_at IS NULL`) are batched into `logs[]` (`<= 100`) on `run_agent_cycle()`.
  - *Expandable Security Audit Explorer:* `/settings/operations/` keeps the existing `AdminAuditLog` table intact and adds a separate `TransactionLog` explorer (`sec_q`, `sec_event_id`, `sec_category`, `sec_severity`, `sec_page`) using native `<details>` drawers with redacted JSON.

## 2. Critical Implementation Gotchas

- **Notification headings (16 December 2026):** Shared presentation helpers in `notification_formatting.py` bold known field labels only. Escape Telegram HTML values; LINE uses native `contents` spans (plain `text` fallback), never HTML/Markdown. Preserve original values, line breaks and approval actions. Long structured LINE messages use Flex chunks with buttons only on the final card. Formatting applies to newly generated messages; existing delivered messages are not edited.

- **`verify_bot_defense(request)` Return Contract:** Existing tests (`apps/accounts/tests_return_target.py`) patch `verify_bot_defense` with `return_value=(True, '', 200)`. Always preserve the 3-tuple `(bool, str, int)` signature and pass extra info via `request._bot_defense_meta`.
- **No `<form>` Submit Inside `#idle-timeout-dialog`:** `templates/base.html` attaches a global `submit` listener that activates `#page-loading-overlay`. All buttons in `#idle-timeout-dialog` must be `type="button"` using `fetch()` or triggering the existing logout form intentionally.
- **System Settings Generic Loop Exclusion:** Any new `ciam_*` field added to `SystemSettingsForm` must also be excluded from the generic loop in `templates/core/system_settings.html` so it does not render twice.
- **Section E (In-App AI Copilot):** Intentionally omitted because PettyCash currently has no in-app AI chat feature.
- **Push & Pre-Work SOP:** Before starting any task, always read `HANDOFF.md`, pull/sync the latest `origin/main` into `Sec1` (`git fetch origin` + merge/pull + `migrate` if needed), and explicitly notify the user of this completion before coding; always work on `Sec1` and never push directly to `main`.

## 3. Pre-Commit Verification Checklist

- [ ] `.venv\Scripts\python.exe manage.py check` passes with 0 issues
- [ ] `.venv\Scripts\python.exe manage.py makemigrations --check --dry-run` reports `No changes detected`
- [ ] `.venv\Scripts\python.exe manage.py test apps.accounts apps.core apps.claims` passes 100%
- [ ] `docs/blueprint/*.md` updated to match any code/API/model changes and contains **zero secrets**
- [ ] `git diff --check` clean and `git status` contains no `.env`, DB dumps, or credential files

## 4. LINE/SMTP และการนำขึ้นจริง (11 ธันวาคม 2026)

- `main` ปัจจุบันมี CIAM v2.16.0; งาน Flow นี้รวมจาก main โดยคง HMAC login challenge, session timeout, IP audit และ Blueprint ไว้ ห้ามแก้เลข migration CIAM0030 ที่ติดตั้งแล้ว ใช้ merge migration0034 เพื่อปิดสองใบของกราฟ
- ค่ารหัสผ่าน/OA mapping/SMTP/profile email ในฐาน local ไม่ตาม Git ไป VPS ต้องตั้งผ่านเว็บ VPS และรักษา Django Secret Key เดิม ไม่ import ฐาน local ทับฐาน UAT/production
- Push process-flow ส่งตรวจ PR ตามข้อตกลงของผู้ใช้ในงาน Flow ไม่ merge/deploy เอง ข้อกำหนด Sec1 ใน SOP เดิมเป็น branch งาน Security ของอีกฝ่าย; การทำงานครั้งนี้ใช้ process-flow ตามคำสั่งผู้ใช้ที่ยืนยันไว้
- สวิตช์รายวันไม่เริ่ม container ให้เอง VPS ต้องมีตัวรันคำสั่งทุก5นาที หรือเปิด schedulers profile ผ่าน launcher ที่ติดตั้งจริง บริการ daily-reminders เดิมยังมี auto-confirm receipts ด้วย ต้องตรวจใบครบกำหนดก่อนเปิดบริการ
- OA หนึ่งใช้ webhook URL เดียว เลือก local หรือ VPS ให้ตรงข้อความและฐานของปุ่มเก่า LINE แก้/ลบปุ่ม Flex เก่าไม่ได้ แต่ตรวจสิทธิ์และ context ป้องกันกดซ้ำได้
- การบันทึก SMTP ไม่ส่งอีเมล ปุ่มทดสอบใช้ค่าที่บันทึกแล้วและส่งไปอีเมลเดียว รายบุคคลไม่มีงานไม่ส่ง; สรุปรวมมีได้เพิ่มตามผู้รับที่กำหนด SMTP SUCCESS หมายถึง server รับ ไม่ใช่ยืนยัน inbox/read และ network/process ล้มหลัง server รับอาจทำให้เกิด retry ตามข้อจำกัด SMTP
- ยังค้าง UAT SMTP จริง (Inbox/Spam/ภาษาไทย/ลิงก์) และเปิดตัวรันบน VPS ทั้งสองอย่างไม่ถือว่าผ่านจาก unit test หรือการ push
