# 03 — Functions & Endpoints Catalog (Petty Cash)

## Notification heading presentation (`apps/core/notification_formatting.py`)

- `heading_parts()` identifies approved field labels while preserving original text, newlines, values and URLs.
- `telegram_body_html()` escapes all message text and wraps only identified headings in `<b>`; shared by direct and group notifications through `build_telegram_text()`.
- `line_body_component()` creates native LINE Flex text spans with bold headings and regular values. `message_chunks()` supports long structured notifications, with actions on the final card only. Compact approval/result contents and workflow remain unchanged.

## 1. Authentication, SSO & Security Endpoints (`apps/accounts`)

| Endpoint / Symbol | Module | Purpose & Business Rule |
| :--- | :--- | :--- |
| `GET/POST /login/` (`login_view`) | `apps/accounts/views.py` | AD / Local login, Bot Defense (3 layers), Break-Glass banner & `idle_timeout` notice, sets `sso_force_reauth_reason` on `?reason=idle_timeout`, renders `#sso-login-button` (below form on mobile `<= 720px`), `Cache-Control: no-store`, logs `BG-02` on Break-Glass AD login |
| `POST/GET /logout/` (`logout_view`) | `apps/accounts/views.py` | Entry-Origin-Aware Manual logout (Local -> `/login/`, Direct SSO -> CIAM `full_logout=1` back to `/login/`, Portal SSO -> CIAM `return_to_portal=1`); on `reason=idle_timeout`, logs `TO-01`, sets re-auth flag, and routes SSO through CIAM Coordinated Logout (JSON `logout_redirect_url` for AJAX) |
| `GET /api/v1/auth/login-challenge` (`login_challenge_view`) | `apps/accounts/views.py` | Issues HMAC-SHA256 server-signed challenge (`Cache-Control: no-store`) |
| `POST /api/auth/session/keepalive/` (`session_keepalive_view`) | `apps/accounts/views.py` | Extends `last_activity_at` from warning modal; returns `401` + `X-Session-Expired` if expired |
| `GET /auth/start/`, `/auth/sso/login/` | `apps/accounts/views.py` | RFC 9700 Seamless SSO Initiation Bounce & PKCE S256 redirect; forwards `prompt=login&reason=idle_timeout` when flagged |
| `GET/POST /auth/sso/callback/`, `/auth/callback/` | `apps/accounts/views.py`, `ciam_sso.py` | Validates state, PKCE verifier, RS256 JWKS, binds `ciam_sub`, checks `is_active`, preserves return target, clears `sso_force_reauth_reason` |
| `GET /api/auth/sso/config/` (`sso_config_view`) | `apps/accounts/views.py` | Public SSO config & `framework_version` handshake (`2.20.0`) |
| `POST /api/auth/sso/authorize-url/` | `apps/accounts/views.py` | Generates PKCE authorize URL (POST-only, validates `redirect_uri` host, scoped rate-limit, `no-store`); returns `503` if SSO disabled or Break-Glass active |
| `build_ciam_idle_logout_url`, `build_ciam_manual_logout_url`, `build_sso_authorize_url` | `apps/accounts/ciam_sso.py` | Builds Coordinated/Entry-Origin-Aware CIAM `/api/v1/oauth/logout` URLs (`full_logout=1` / `return_to_portal=1`) and PKCE `/oauth/authorize` URL with `prompt=login` |
| `POST /api/auth/sso/break-glass-toggle/` | `apps/accounts/views.py` | Admin-only toggle for Break-Glass mode, writes `TransactionLog` & Telegram alert |
| `GET/POST /api/v1/directory/accounts` (+ `/api/directory/accounts`) | `apps/accounts/views.py` | M2M Directory Inventory (optional `limit`/`offset`) & Real DB Provisioning (`X-Management-API-Key`, optional `X-Request-Timestamp` `<= 300s`, Origin IP Whitelist, `no-store`) |
| `PATCH /api/v1/directory/accounts/<username>/status` | `apps/accounts/views.py` | M2M 1-Click Offboarding / Reactivation with protected admin guard, session revocation & `no-store` |
| `rate_limit(...)`, `reset_all_rate_limits()` | `apps/accounts/rate_limit.py` | Scoped sliding-window rate limiter for SSO, outbound test messages, exports, and login challenge |
| `verify_bot_defense`, `create_login_challenge`, `verify_login_challenge` | `apps/accounts/bot_defense.py` | Rate limiter (10 req/60s), Honeypot (`corporate_fax`, `security_honey`), HMAC timing guard (`>= 350ms`, `<= 24h`) |
| `IdleTimeoutMiddleware`, `PasswordRotationMiddleware`, `SignatureOnboardingMiddleware` | `apps/accounts/middleware.py` | Enforces Dual-Timer Idle/TTL limits + Coordinated SSO Idle Logout (`logout_redirect_url`), 90-day local password rotation, first-login signature |
| `can_manage_users`, `can_view_audit_and_blueprint` | `apps/accounts/views.py` | Separates `SUPER_ADMIN` write access from `AUDITOR` (`ผู้ตรวจสอบ`) read-only audit/blueprint access |

## 2. System Settings, Sync, Audit & Blueprint (`apps/core`)

| Endpoint / Symbol | Module | Purpose & Business Rule |
| :--- | :--- | :--- |
| `GET/POST /settings/system/` (`system_settings`) | `apps/core/views.py` | Super Admin-only web settings UI (returns `HTTP 403` for non-admin; logs `UPDATE_SYSTEM_SETTINGS`, `4719`, `CFG-01`, and `BG-01` + Telegram alert on Break-Glass toggle) |
| `GET/PUT /api/settings/ciam-sso/` (`ciam_settings_api`) | `apps/core/views.py` | `401`/`403` JSON, `405` guard, masked secrets GET & dynamic PUT with SSRF validation and `no-store` |
| `POST /api/settings/ciam-sso/test-connection/` | `apps/core/views.py` | Tests `.well-known/openid-configuration` & same-origin JWKS (`allow_redirects=False`, safe generic error, rate-limited) |
| `validate_outbound_url`, `validate_outbound_host` | `apps/core/url_safety.py` | SSRF validator blocking Cloud Metadata (`169.254.0.0/16`, `metadata.google.internal`, `fd00:ec2::254`), embedded credentials, and private public URLs |
| `JsonPayloadLimitMiddleware`, `AdminLoginRateLimitMiddleware` | `apps/core/security_middleware.py` | Enforces 2 MB JSON/webhook payload cap (`413`) and `/admin/login/` IP rate limit (`429`) |
| `handler403`, `handler404`, `handler500` | `apps/core/error_handlers.py` | Safe JSON errors for APIs and static HTML error templates (`403.html`, `404.html`, `500.html`) without stack traces |
| `paginate(...)` | `apps/core/pagination.py` | Paginates tables with `MAX_PAGE_SIZE = 100` (maps legacy `page_size=all` to `100`) |
| `POST /api/settings/ciam-agent/sync-now/` (`ciam_sync_now`) | `apps/core/views.py`, `ciam_agent.py` | Triggers immediate Mode C `FULL_SYNC` against CIAM heartbeat API |
| `GET /settings/system/blueprint/` (`system_blueprint_view`) | `apps/core/blueprint.py` | Admin-only System Blueprint viewer (TOC, search, Mermaid, Export `.md`, Print/PDF) |
| `GET /api/v1/system/blueprint` (`system_blueprint_api`) | `apps/core/blueprint.py` | Admin-only JSON API returning `docs/blueprint/*.md` sections + logs `VIEW_SYSTEM_BLUEPRINT` |
| `GET /api/v1/system/blueprint/export` (`system_blueprint_export_api`) | `apps/core/blueprint.py` | Admin-only `.md` bundle export + logs `EXPORT_SYSTEM_BLUEPRINT` |
| `record_transaction_log(...)` | `apps/core/audit.py` | ISO 27001 audit log writer; enforces non-empty `ip_address`, auto-resolves Windows-aligned `event_id`/`severity`, and schedules non-blocking CIAM log shipping |
| `resolve_event_metadata(...)` | `apps/core/ciam_event_taxonomy.py` | Maps internal `(category, action, status)` events to Windows-aligned Event IDs (`4624`–`5603`) and severity |
| `redact_sensitive_data`, `build_ciam_ingest_event`, `ship_logs_batch`, `schedule_log_shipping` | `apps/core/ciam_log_shipper.py` | Redacts secrets, ships up to 100 events via `POST /api/v1/logs/ingest` (`timeout=2.5s`, `allow_redirects=False`, non-blocking `transaction.on_commit`), marks `ciam_shipped_at` |
| `telegram_connection` (`/profile/telegram/*`) | `apps/core/telegram_connection.py` | Async Telegram Start verification & dismissible login reminder banner |

## 3. Petty Cash Claims & Scheduled Commands (`apps/claims` & management commands)

| Component | Module | Purpose |
| :--- | :--- | :--- |
| Claim CRUD, Approval, Payment, Clearance, Print, Excel Export | `apps/claims/views.py` | Full petty cash & advance claim lifecycle, PDF/print signoffs, Excel export |
| `telegram_webhook` (`/telegram/webhook/`) | `apps/claims/views.py` | Handles Telegram inline approval callbacks, `/start`, and `my_chat_member` updates |
| `auto_confirm_receipts`, `send_daily_pending_reminders`, `cleanup_expired_logs` | `apps/core/management/commands/` | Scheduled background jobs (`127.0.0.1 (SYSTEM)` audit context) |
| `audit_local_passwords` | `apps/accounts/management/commands/` | Read-only audit of local account `password_changed_at` & session impact |

## 4. ช่องทาง LINE, SMTP และวันที่ (11 ธันวาคม 2026)

| Endpoint / Symbol | Module | หน้าที่และสิทธิ์ |
| :--- | :--- | :--- |
| `POST /line/webhook/` | `apps/claims/line_webhook.py` | ตรวจ HMAC raw body, event dedup, private identity, prompt context, actor/claim lock และสิทธิ์ก่อนใช้คำสั่งอนุมัติเดิม; ไม่ใช้ CSRF เพราะเป็น signed webhook |
| `GET /users/line/contacts/` | `apps/core/line_contacts.py` | Admin-only/no-store แสดงชื่อเพื่อนใน OA ปัจจุบันที่ยังไม่ผูกกับบัญชีอื่น |
| `POST /users/line/test/` | `apps/claims/line_webhook.py` | Admin/CSRF ส่งทดสอบให้บัญชีที่ระบุ ไม่เปลี่ยนคำขอ |
| `GET/POST /settings/system/email/` | `apps/core/email_views.py`, `email_forms.py` | Admin-only/CSRF/no-store บันทึก SMTP ผู้รับและเวลา ไม่ส่งเมื่อลงค่า ไม่แสดงรหัสผ่านเดิม |
| `GET /settings/system/email/preview/?user=<id>` | `apps/core/email_views.py` | Admin-only/no-store ตัวอย่างของคนที่เลือก; ไม่ส่งและไม่กินรอบจริง ไม่ระบุ user เป็นสรุปรวม |
| `POST /settings/system/email/test/` | `apps/core/email_views.py` | Admin/CSRF ส่ง [ทดสอบ] ไปอีเมลเดียวที่กรอก เลือกตัวอย่างรายบุคคลได้ |
| `pending_recipients`, `responsible_user` | `apps/claims/pending_work.py` | อ่านผู้รับผิดชอบปัจจุบัน หลายเจ้าของ Budget และ CFO รับทราบ ไม่เปลี่ยนสถานะคำขอ |
| `run_daily_digest` | `apps/core/email_digest.py` | SMTP รายวัน per-user/optional overview; heartbeat, row lock, retry เฉพาะไม่สำเร็จ ไม่ส่งรายวัน Telegram/LINE |
| `parse_user_date`, `display_date` | `apps/core/dates.py` | dd/mm/yyyy ค.ศ. รองรับ URL เก่า ISO/พิมพ์8หลัก กรองวันที่ผิดโดยไม่ทำ500 |
| `date-picker.js` | `static/js/date-picker.js` | ปฏิทินชื่อเดือนภาษาไทย ปี ค.ศ. ทุกช่องวันที่ รองรับ partial navigation/mobile |
