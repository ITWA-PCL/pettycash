# 01 — System Architecture (Petty Cash)

> **Application:** Window Asia Petty Cash Management (`pettycash`)
> **Central IAM Standard:** v2.20.0 (Admin-Only Settings, Windows-Aligned Event IDs, Centralized Spoke Log Ingestion + Entry-Origin-Aware Logout + OWASP API Security Top 10 - 2023 Compliance & ThaiCERT Baseline — Mode A Cloud Two-Way + Mode C Outbound Sync Ready)
> **Zero-Secrets Rule:** เอกสารนี้ระบุเฉพาะชื่อตัวแปร Environment และคีย์ในตาราง `SystemSettings` เท่านั้น ห้ามใส่รหัสผ่านหรือ Secret จริง

## 1. Technology Stack & Runtime Components

| Component | Technology / Version | Port / Role | Reference |
| :--- | :--- | :--- | :--- |
| **Web Backend** | Python 3.14, Django 5.2.20, Gunicorn (2 workers) | Port `8000` (internal container) | `deploy/Dockerfile`, `config/settings.py` |
| **Reverse Proxy** | NGINX `1.30.7-alpine` behind Traefik TLS | Port `8080` -> HTTPS `443` | `deploy/compose.yml`, `deploy/nginx.conf` |
| **Database** | PostgreSQL 17 Alpine (Prod) / SQLite (Local Dev) | Port `5432` | `config/settings.py`, `deploy/production.py` |
| **Cache / Broker** | Redis 7 Alpine | Port `6379` | `deploy/compose.yml` |
| **Schedulers** | `daily-reminders` (every 300s), `log-cleanup` (daily) | Background containers | `deploy/compose.yml` |
| **Frontend** | Server-rendered Django Templates + Partial Nav (`page-navigation.js`) + Vanilla JS + CSS | Light/Dark Mode, Responsive Mobile | `templates/base.html`, `static/css/app.css` |

## 2. Network & Integration Topology

```mermaid
flowchart TD
    User["Employee / Admin Browser"] -->|"HTTPS 443"| Traefik["Traefik Reverse Proxy"]
    Traefik -->|"HTTP 8080"| Nginx["NGINX Gateway 1.30.7"]
    Nginx -->|"HTTP 8000 + X-Forwarded-For"| Django["Django Web (Gunicorn)"]
    Django -->|"ORM"| DB[("PostgreSQL 17 / SQLite")]
    Django -->|"OIDC PKCE + JWKS + Heartbeat"| CIAM["Central IAM (ciam_base_url)"]
    Django -->|"Break-Glass / Direct AD"| ADGW["AD Gateway (ad_gateway_url)"]
    Django -->|"Send / Webhook"| TG["Telegram Bot API"]
    CIAM -->|"M2M REST API + X-Management-API-Key"| Nginx
    Sched["Scheduler Containers"] -->|"Auto-confirm / Daily Reminders / Log Cleanup"| DB
```

## 3. Security & Middleware Pipeline (`config/settings.py`)

1. `SecurityMiddleware` (`SECURE_CONTENT_TYPE_NOSNIFF=True`, `SECURE_REFERRER_POLICY=strict-origin-when-cross-origin`, `X_FRAME_OPTIONS=DENY`)
2. `JsonPayloadLimitMiddleware` (rejects `> 2 MB` payloads on `/api/`, `/telegram/webhook/`, `/line/webhook/` with `HTTP 413` while leaving `multipart/form-data` attachments unaffected)
3. `SessionMiddleware`, `LocaleMiddleware`, `CommonMiddleware`, `CsrfViewMiddleware`
4. `AdminLoginRateLimitMiddleware` (applies `SpokeRateLimiter` 10 req/60s to `POST /admin/login/`)
5. `AuthenticationMiddleware`
6. `IdleTimeoutMiddleware`: Dual-Timer (Hard Limit `ciam_session_ttl_minutes`, Sliding Idle `ciam_idle_timeout_minutes`), exempts webhooks & background polls from resetting `last_activity_at`
7. `PasswordRotationMiddleware`: 90-day local password rotation + `must_change_password` gate (exempts AD accounts, webhooks, and M2M API)
8. `MaintenanceModeMiddleware`: 503 maintenance screen for non-admin users
9. `SignatureOnboardingMiddleware`: redirects to signature setup if `require_signature_on_first_login` is enabled
10. Custom Safe Error Handlers (`apps/core/error_handlers.py`): returns JSON without stack traces for `/api/` or JSON-Accept requests and standalone HTML templates (`403.html`, `404.html`, `500.html`) for web pages

## 4. Environment Variables vs Dynamic Database Settings

- **Server Infrastructure (`.env` / `production.env`):** `DJANGO_SECRET_KEY`, `DJANGO_SECRET_KEY_FALLBACKS`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `DJANGO_TRUSTED_PROXIES`, `POSTGRES_*`, `REDIS_URL`, `PUBLIC_BASE_URL`, `PC_INTEGRATIONS_ENABLED`, `PC_SCHEDULERS_ENABLED`.
- **Dynamic Runtime Settings (`core_systemsettings` DB table — Zero `.env` Dependency):** `ciam_base_url`, `ciam_client_id`, `ciam_client_secret` (encrypted), `ciam_m2m_key` (encrypted), `ciam_sso_enabled`, `ciam_break_glass_active`, `ciam_auto_provision_group`, `ciam_session_ttl_minutes`, `ciam_idle_timeout_minutes`, `ciam_idle_warning_seconds`, `ad_gateway_url`, `ad_secret_key` (encrypted), `telegram_bot_token` (encrypted), `telegram_webhook_secret` (encrypted).

## 5. LINE และ SMTP (11 ธันวาคม 2026)

- `apps/core/line.py` ส่ง LINE Messaging API ตามช่องทางที่แอดมินเลือกในผู้ใช้ `apps/claims/line_webhook.py` รับ signed webhook แบบ private chat ผ่าน gateway เดิม คง CIAM/AD และสิทธิ์คำขอเดิม
- OA contact เก็บเฉพาะ event ที่ตรวจลายเซ็นแล้ว แอดมินเลือกผูกกับผู้ใช้ ไม่ผูกผู้เพิ่มเพื่อนคนแรกอัตโนมัติ LINE token/secret เก็บใน `SystemSettings` แบบเข้ารหัสและปิดค่าเริ่มต้น
- SMTP ใช้ `apps/core/email_digest.py` และ Django SMTP backend กรอก Host/Port/STARTTLS หรือ SSL/Username/Password/From ผ่านหน้าเว็บ `smtp_password` เก็บเข้ารหัส ไม่ต้องเพิ่มค่าการเชื่อมต่ออีเมลใน `.env`
- คำสั่ง `send_daily_pending_reminders --if-due` ในตัวรันเดิมตรวจทุก 300 วินาที ส่งอีเมลรายบุคคลและสรุปรวมเพิ่มเติมแทนรายวัน Telegram/LINE `auto_confirm_receipts` และ `log-cleanup` ยังเป็นงานแยกตามหน้าที่เดิม
- PWA/Web Push/ตัวเลขบนไอคอนยังไม่ติดตั้ง ชุดนี้ไม่เปลี่ยน runtime เป็นแอปมือถือ
