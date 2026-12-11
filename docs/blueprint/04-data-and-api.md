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
- **`core_transactionlog` (`TransactionLog`):** ISO 27001 audit trail with mandatory `ip_address VARCHAR(50)` (`idx_trans_logs_ip`), `category`, `action`, `status`, `message`, `details`, `triggered_by`.
- **`core_adminauditlog` (`AdminAuditLog`):** Admin-visible operational log rendered on `/settings/operations/`.

## 3. RBAC Permission Matrix

| Role (`apps/accounts/roles.py`) | Create/Edit Own Claims | Approve Claims | Disburse / Clear | Manage Users & Settings | System Blueprint & APIs |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `ผู้ขอเบิก / ผู้รับเงิน` (`REQUESTER`) | Yes | No | Confirm receipt / submit clearance | No | `403 Forbidden` |
| `หัวหน้าผู้ขอ` (`SUPERVISOR_APPROVER`) | Yes | Department subordinates | No | No | `403 Forbidden` |
| `ผู้บริหาร` (`EXECUTIVE_APPROVER`) | Yes | Over-threshold / legacy | No | No | `403 Forbidden` |
| `ผู้อนุมัติบัญชี` (`ACCOUNTING_APPROVER`) | Yes | Accounting approval queue | No | No | `403 Forbidden` |
| `เจ้าหน้าที่บัญชี` (`ACCOUNTANT`) | Yes | Budget / payment prep | Pay & record clearance | No | `403 Forbidden` |
| `ผู้ดูแลระบบ` (`SUPER_ADMIN` / `is_superuser`) | Yes | Admin oversight | Admin oversight | Full (`system_settings`, `user_list`) | Full (`VIEW` / `EXPORT`) |

## 4. Standard Central IAM API Matrix

| Channel | Method & Path | Auth | Framework Header |
| :--- | :--- | :--- | :--- |
| **A (Settings)** | `GET/PUT /api/settings/ciam-sso/`, `POST .../test-connection/` | `SUPER_ADMIN` session | - |
| **B (SSO)** | `GET /api/auth/sso/config/`, `POST /api/auth/sso/authorize-url/`, `/auth/sso/callback/`, `/auth/start/`, `POST /api/auth/sso/break-glass-toggle/` | Public (except Break-Glass = Admin) | `framework_version: 2.17.0` |
| **C (M2M)** | `GET/POST /api/v1/directory/accounts`, `PATCH /api/v1/directory/accounts/<username>/status` (+ `/api/directory/...`) | `X-Management-API-Key` + Origin IP | `X-CIAM-Framework-Version: 2.17.0` |
| **D (Agent)** | `POST /api/settings/ciam-agent/sync-now/` -> `${ciam_base_url}/api/v1/agent/heartbeat` | `SUPER_ADMIN` -> `X-Spoke-API-Key` | `framework_version: 2.17.0` |
| **F (Bot)** | `GET /api/v1/auth/login-challenge` | Public (`no-store`) | - |
| **H (Session)** | `POST /api/auth/session/keepalive/`, `POST /logout/?reason=idle_timeout` | Authenticated session | `X-Session-Expired` + `logout_redirect_url` |
| **I (Blueprint)** | `GET /api/v1/system/blueprint`, `GET /api/v1/system/blueprint/export` | `SUPER_ADMIN` (`403` otherwise) | `framework_version: 2.17.0` |
