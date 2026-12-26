# 04 — Data Models, API Matrix & RBAC (Petty Cash)

## 1. Core Entity Relationship Diagram

```mermaid
erDiagram
    User ||--o{ ClaimRequest : requests
    User ||--o{ ClaimApproval : acts
    User ||--o{ Notification : receives
    User ||--o{ AdminAuditLog : performs
    ClaimRequest ||--|{ ClaimItem : contains
    ClaimRequest ||--o{ ClaimAttachment : has
    ClaimRequest ||--o{ ClaimPayment : paid_by
    ClaimRequest ||--o{ ClaimApproval : audited_by
    ClaimRequest ||--o{ ClaimBudgetApproval : budget_checked
    BusinessUnit ||--o{ ClaimItem : tagged
    Budget ||--o{ ClaimItem : allocated
    SystemSettings ||--o| User : cfo
    TelegramBotContact {
        string bot_key
        string telegram_user_id
        datetime confirmed_at
        datetime blocked_at
    }
    TransactionLog {
        string category
        string action
        string status
        string ip_address
        string triggered_by
        datetime created_at
    }
```

## 2. Key Database Tables

- **`accounts_user` (`User`):** Custom `AbstractUser` with `auth_source` (`LOCAL`/`AD`), `is_ad_auth`, `ciam_sub` (unique), `password_changed_at`, `must_change_password`, `signature`, `telegram_user_id`, `theme_preference`, and approval hierarchy links (`supervisor`, `executive`, `accounting_manager`, `accountant`, `alternate_payer`).
- **`core_systemsettings` (`SystemSettings`):** Singleton (`pk=1`) storing business rules, encrypted secrets (`SecretTextField`), AD/Telegram settings, and Central IAM fields (`ciam_session_ttl_minutes`, `ciam_idle_timeout_minutes`, `ciam_idle_warning_seconds`).
- **`core_transactionlog` (`TransactionLog`):** ISO 27001 audit trail with mandatory `ip_address VARCHAR(50)` (`idx_trans_logs_ip`), `event_id` (Windows-aligned numeric code, `trans_log_event_id_idx`), `severity` (`trans_log_severity_idx`), `ciam_shipped_at` (`trans_log_shipped_idx`), `category`, `action`, `status`, `message`, `details`, `triggered_by`.
- **`core_adminauditlog` (`AdminAuditLog`):** Admin-visible operational log rendered on `/settings/operations/`.

## 3. RBAC Permission Matrix

| Role (`apps/accounts/roles.py`) | Create/Edit Own Claims | Approve Claims | Disburse / Clear | Manage Users & Settings | System Blueprint & APIs |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `ผู้ขอเบิก / ผู้รับเงิน` (`REQUESTER`) | Yes | No | Confirm receipt / submit clearance | No | `403 Forbidden` |
| `หัวหน้าผู้ขอ` (`SUPERVISOR_APPROVER`) | Yes | Department subordinates | No | No | `403 Forbidden` |
| `ผู้บริหาร` (`EXECUTIVE_APPROVER`) | Yes | Over-threshold / legacy | No | No | `403 Forbidden` |
| `ผู้อนุมัติบัญชี` (`ACCOUNTING_APPROVER`) | Yes | Accounting approval queue | No | No | `403 Forbidden` |
| `เจ้าหน้าที่บัญชี` (`ACCOUNTANT`) | Yes | Budget / payment prep | Pay & record clearance | No | `403 Forbidden` |
| `ผู้ตรวจสอบ` (`AUDITOR` Read-Only) | Yes (own) | No | No | Read-only (`system_overview`, `admin_operations` GET, `health`) | Read-Only (`VIEW` / `EXPORT`) |
| `ผู้ดูแลระบบ` (`SUPER_ADMIN` / `is_superuser`) | Yes | Admin oversight | Admin oversight | Full (`system_settings`, `user_list`) | Full (`VIEW` / `EXPORT`) |

## 4. Standard Central IAM API Matrix

| Channel | Method & Path | Auth | Framework Header |
| :--- | :--- | :--- | :--- |
| **A (Settings)** | `GET/PUT /api/settings/ciam-sso/`, `POST .../test-connection/` | `SUPER_ADMIN` session (`401`/`403` JSON) | `Cache-Control: no-store` |
| **B (SSO)** | `GET /api/auth/sso/config/`, `POST /api/auth/sso/authorize-url/`, `/auth/sso/callback/`, `/auth/start/`, `POST /api/auth/sso/break-glass-toggle/` | Public (except Break-Glass = Admin) | `framework_version: 2.20.0` |
| **C (M2M)** | `GET/POST /api/v1/directory/accounts`, `PATCH /api/v1/directory/accounts/<username>/status` (+ `/api/directory/...`) | `X-Management-API-Key` + `X-Request-Timestamp` + Origin IP | `X-CIAM-Framework-Version: 2.20.0` |
| **D (Agent)** | `POST /api/settings/ciam-agent/sync-now/` -> `${ciam_base_url}/api/v1/agent/heartbeat` (includes pending `logs[]`) | `SUPER_ADMIN` -> `X-Spoke-API-Key` | `framework_version: 2.20.0` |
| **F (Bot)** | `GET /api/v1/auth/login-challenge` | Public (`no-store`, rate-limited) | - |
| **H (Session)** | `POST /api/auth/session/keepalive/`, `POST /logout/?reason=idle_timeout` | Authenticated session | `X-Session-Expired` + `logout_redirect_url` |
| **I (Blueprint)** | `GET /api/v1/system/blueprint`, `GET /api/v1/system/blueprint/export` | `SUPER_ADMIN` / `AUDITOR` (`403` otherwise) | `framework_version: 2.20.0` |
| **K (Log Ingest)** | Outbound `POST ${ciam_base_url}/api/v1/logs/ingest` (non-blocking, redacted, `external_event_id`) | `X-Spoke-App-Code` + `X-Management-API-Key` | `X-CIAM-Framework-Version: 2.20.0` |

## 5. Complete API & Route Inventory (OWASP API9:2023)

| Method(s) | Path | Min Role / Auth | Purpose | Status |
| :--- | :--- | :--- | :--- | :--- |
| `GET`, `POST` | `/login/`, `/admin/` | Public / Staff | Web Login (3-layer Bot Defense) & Django Admin (rate-limited) | `ACTIVE` |
| `POST`, `GET` | `/logout/` | Session | Manual & Coordinated SSO Idle Timeout Logout | `ACTIVE` |
| `GET` | `/api/v1/auth/login-challenge` | Public (`no-store`, rate-limited) | Clock-Skew-Proof HMAC Login Challenge | `ACTIVE` |
| `POST` | `/api/auth/session/keepalive/` | Authenticated | Extend sliding idle timeout window | `ACTIVE` |
| `GET` | `/auth/start/`, `/auth/sso/login/` | Public (rate-limited) | RFC 9700 SSO start & PKCE S256 redirect | `ACTIVE` |
| `GET`, `POST` | `/auth/sso/callback/`, `/auth/callback/`, `/api/auth/sso/callback/` | Public (state + PKCE bound) | OIDC token exchange & RS256 JWKS verification | `ACTIVE` |
| `GET` | `/api/auth/sso/config/` | Public | Public SSO state & `framework_version: 2.20.0` | `ACTIVE` |
| `POST` | `/api/auth/sso/authorize-url/` | Public (rate-limited) | PKCE authorize URL with host-validated `redirect_uri` | `ACTIVE` |
| `POST` | `/api/auth/sso/break-glass-toggle/` | `SUPER_ADMIN` | Toggle Break-Glass mode + `BG-01` + Telegram alert | `ACTIVE` |
| `GET`, `POST` | `/api/v1/directory/accounts`, `/api/directory/accounts` | M2M Key + Origin IP | Directory inventory (optional `limit`/`offset`) & provisioning | `ACTIVE` |
| `PATCH`, `PUT`, `POST` | `/api/v1/directory/accounts/<username>/status`, `/api/directory/accounts/<username>/status` | M2M Key + Origin IP | 1-Click offboarding & reactivation | `ACTIVE` |
| `GET`, `PUT`, `POST` | `/api/settings/ciam-sso/` | `SUPER_ADMIN` | Runtime CIAM & idle settings (SSRF guarded) | `ACTIVE` |
| `POST` | `/api/settings/ciam-sso/test-connection/` | `SUPER_ADMIN` (rate-limited) | OIDC discovery & same-origin JWKS health test | `ACTIVE` |
| `POST` | `/api/settings/ciam-agent/sync-now/` | `SUPER_ADMIN` (rate-limited) | Mode C immediate `FULL_SYNC` heartbeat | `ACTIVE` |
| `GET` | `/settings/system/blueprint/`, `/api/v1/system/blueprint`, `/api/system/blueprint` | `SUPER_ADMIN` / `AUDITOR` | System Blueprint viewer & JSON API | `ACTIVE` |
| `GET` | `/api/v1/system/blueprint/export`, `/api/system/blueprint/export` | `SUPER_ADMIN` / `AUDITOR` (rate-limited) | Export Blueprint `.md` bundle | `ACTIVE` |
| `GET`, `POST` | `/settings/system/`, `/settings/system/email/`, `/settings/system/server/`, `/settings/system/telegram-webhook/` | `SUPER_ADMIN` | System, SMTP, deployment profile & Telegram webhook settings | `ACTIVE` |
| `GET` | `/settings/system/email/preview/` | `SUPER_ADMIN` | Preview SMTP digest (`SAMEORIGIN`, CSP) | `ACTIVE` |
| `POST` | `/settings/system/email/test/` | `SUPER_ADMIN` (rate-limited) | Send single test email via saved SMTP config | `ACTIVE` |
| `GET` | `/settings/overview/`, `/settings/overview/health/` | `SUPER_ADMIN` / `AUDITOR` | Read-only operational monitor & web health | `ACTIVE` |
| `GET`, `POST` | `/settings/operations/` | `SUPER_ADMIN` (GET: `AUDITOR`) | System checks & Admin Audit Log (POST forbidden for `AUDITOR`) | `ACTIVE` |
| `GET`, `POST` | `/settings/users/`, `/settings/users/new/`, `/settings/users/<id>/`, `.../toggle-active/`, `.../delete/` | `SUPER_ADMIN` | User & role lifecycle management | `ACTIVE` |
| `GET`, `POST` | `/users/line/contacts/`, `/users/line/test/`, `/settings/users/telegram/test/` | `SUPER_ADMIN` (tests rate-limited) | LINE OA friend lookup & channel test messages | `ACTIVE` |
| `POST` | `/telegram/webhook/`, `/line/webhook/` | Signed Webhook Secret / HMAC | Telegram & LINE bot callbacks (`<= 2 MB` / `<= 1 MB`) | `ACTIVE` |
| `GET`, `POST` | `/`, `/dashboard/tracking/`, `/notifications/*`, `/profile/*` | Authenticated | Dashboard, notifications, theme, profile, signature & password change | `ACTIVE` |
| `GET`, `POST` | `/budget/`, `/budget/import/`, `/budget/import/template/`, `/budget/<id>/delete/`, `/business-units/<id>/delete/` | Budget Master Roles (`SUPER_ADMIN`, `ACCOUNTANT`, `ACCOUNTING_APPROVER`, CFO) | BU & Budget master data management | `ACTIVE` |
| `GET`, `POST` | `/claims/*` (create, edit, submit, approve, pay, clear, print, attachments, export) | Authenticated + Record Ownership / Workflow Role | Claim lifecycle, attachments, slips & rate-limited Excel export | `ACTIVE` |

## 5. ข้อมูลช่องทางแจ้งเตือนและ migration รวม (11 ธันวาคม 2026)

- `User`: เพิ่ม `notification_channel` (default TELEGRAM), `line_user_id` (nullable unique), `job_title` ไม่บังคับ ใช้แสดงตำแหน่งเท่านั้น ไม่ยกระดับ role หรือเปลี่ยน `position_level` ระดับ MANAGER แสดงภาษาไทยเป็นผู้จัดการ
- `LineContact`: unique(bot_key, line_user_id), display name, follow/unfollow และ event timestamp; bot_key hash จาก secret ปัจจุบัน แอดมินผูกด้วยการเลือก ไม่ให้สิทธิ์ผู้เพิ่มเพื่อนเอง
- `LineApprovalPrompt`: token ผูก claim/actor/LINE identity/context; `LineWebhookReceipt`: event id unique กัน webhook ซ้ำ
- `SystemSettings`: เพิ่ม LINE enable/credentials และ SMTP enable (default false), personal enable (default true ภายใต้สวิตช์หลัก), recipients/host/port/security/username/encrypted password/from/heartbeat ใช้ `daily_reminder_time` เดิมร่วมกัน
- `EmailDigestRun`: run_date unique, status/counts/attempt/finish/missing_email_users; `EmailDigestDelivery`: unique(run,email,scope), sent_at/error_code; scope SUMMARY หรือ USER:id ไม่เปิดข้อมูลข้ามผู้รับ
- Admin เท่านั้นแก้ตั้งค่า/ดูสรุปรวม/preview ของผู้อื่น/ส่งทดสอบ ส่วนการเปิดลิงก์คำขอจากอีเมลยังต้อง login และผ่านสิทธิ์คำขอเดิม ผู้ไม่มีอีเมลไม่ fallback ไปส่งให้บัญชีอื่น
- Migration: accounts0016–0018, claims0029, core0030_LINE–0033 และ `core0034_merge_ciam_line_smtp` เชื่อมใบ CIAM `0030_ciam_v216_idle_timeout_and_log_ip` กับใบงาน LINE/SMTP ไม่ลบข้อมูลหรือเขียนทับ migration ที่ VPS ใช้แล้ว ใช้ฐาน VPS เดิม `migrate --noinput`
