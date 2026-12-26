# 02 — Business & Security Flows (Petty Cash)

## 1. OIDC PKCE S256 SSO & RFC 9700 Seamless Launch

```mermaid
sequenceDiagram
    participant B as Browser
    participant PC as PettyCash (Django)
    participant CIAM as Central IAM

    B->>PC: GET /auth/start/ or /auth/sso/login/?next=/claims/12/[&prompt=login&reason=idle_timeout]
    PC->>PC: Generate PKCE verifier/challenge + state (forward prompt=login & reason=idle_timeout if flagged)
    PC-->>B: 302 Redirect to ciam_base_url/oauth/authorize
    B->>CIAM: Authenticate (AD / Local Portal)
    CIAM-->>B: 302 Redirect /auth/sso/callback/?code=...&state=...
    B->>PC: GET /auth/sso/callback/?code=...&state=...
    PC->>PC: Verify SSO enabled, Break-Glass off, state & session verifier
    PC->>CIAM: POST /api/v1/oauth/token (code + client_secret + code_verifier)
    CIAM-->>PC: id_token (RS256) + X-CIAM-Origin-IP
    PC->>CIAM: GET /.well-known/jwks.json (Verify RS256, iss, aud, exp)
    PC->>PC: Resolve user by ciam_sub/username, check is_active, login + TransactionLog + LOGIN_SSO
    PC-->>B: 302 Redirect to preserved next target or /
```

## 2. Clock-Skew-Proof Bot Defense & Local/AD Login (v2.16.0)

```mermaid
sequenceDiagram
    participant B as Browser
    participant PC as PettyCash (/login/ & /api/v1/auth/login-challenge)

    B->>PC: GET /login/ (or GET /api/v1/auth/login-challenge)
    PC-->>B: Render form with HMAC challenge_token (server_ts_ms.nonce.sig)
    B->>PC: POST /login/ (username, password, honeypot fields, login_challenge, client_elapsed_ms)
    PC->>PC: Layer 1: Rate Limit 10 req/60s (429 + Retry-After)
    PC->>PC: Layer 2: Honeypot check corporate_fax/security_honey (401)
    PC->>PC: Layer 3: Verify HMAC & server_now - signed_ts >= 350ms and <= 24h (400 + X-Challenge-Expired)
    PC->>PC: Authenticate Local or AD Gateway (log BG-02 if Break-Glass active)
    PC-->>B: Set session_started_at, last_activity_at -> 302 Redirect
```

## 3. Dual-Timer Idle Session Timeout & Coordinated SSO Logout (v2.17.0)

```mermaid
sequenceDiagram
    participant JS as Browser (idle-timeout.js)
    participant PC as PettyCash (IdleTimeoutMiddleware / logout_view)
    participant API as POST /api/auth/session/keepalive/
    participant CIAM as Central IAM (/api/v1/oauth/logout & /oauth/authorize)

    Note over JS,PC: Normal clicks/requests reset last_activity_at.<br/>Background polls (/notifications/feed/, /settings/overview/health/, /profile/telegram/check/) do NOT reset it.
    JS->>JS: Detect inactivity >= (idle_minutes * 60 - warning_seconds)
    JS->>JS: Show #idle-timeout-dialog countdown modal
    alt User clicks "ขยายเวลาใช้งาน"
        JS->>API: POST /api/auth/session/keepalive/
        API-->>JS: 200 OK (reset last_activity_at)
    else Inactivity exceeds idle_minutes OR session exceeds ttl_minutes
        PC->>PC: auth_logout + set sso_force_reauth_reason=idle_timeout + TO-01 (TransactionLog)
        alt Active SSO Session (SSO enabled & Break-Glass off)
            PC-->>JS: 302 or 401/JSON logout_redirect_url -> CIAM /api/v1/oauth/logout?full_logout=1&reason=idle_timeout
            JS->>CIAM: Coordinated SSO End-Session Logout
            CIAM-->>JS: 302 /login/?reason=idle_timeout&next=...
            Note over JS,CIAM: SSO button carries ?prompt=login&reason=idle_timeout to force credential re-entry
        else Local Session / Break-Glass Active
            PC-->>JS: 302 /login/?reason=idle_timeout&next=...
        end
    end
```

## 4. Petty Cash Claim Workflow

```mermaid
flowchart LR
    DRAFT["DRAFT (แบบร่าง)"] -->|"Submit + Expense Month Check"| BUD{"Other Budget owners?"}
    BUD -->|"Yes"| BUDWAIT["PENDING_BUDGET_APPROVAL (ทุกฝ่ายที่เกี่ยวข้อง)"]
    BUDWAIT -->|"All approved"| SUP["PENDING_SUPERVISOR"]
    BUD -->|"No"| SUP
    SUP -->|"Approve"| ACC["PENDING_ACCOUNTING: Accounting Manager"]
    EX["PENDING_EXECUTIVE (legacy)"] -->|"Approve"| ACC
    ACC -->|"Accounting approved"| CFO{"CFO Approval Needed?"}
    CFO -->|"Yes"| CFOW["PENDING_ACCOUNTING: CFO"]
    CFO -->|"No"| PAY["PENDING_PAYMENT (CFO รับทราบแยก)"]
    CFOW -->|"CFO approved"| PAY
    PAY -->|"Pay + Slip"| PAID["PAID (รอยืนยันรับเงิน)"]
    PAID -->|"Confirm / Auto-Receive"| FIN{"Request Type?"}
    FIN -->|"PETTY_CASH"| DONE["COMPLETED"]
    FIN -->|"ADVANCE / BORROW"| CLR["PENDING_CLEARANCE -> COMPLETED"]
```

## 5. LINE Approval และอีเมลงานค้างรายวัน

- เลือกช่องทาง LINE หรือ Telegram รายผู้ใช้ ใช้ actor/รอบคำขอ/สิทธิ์เดิม ไม่ทำให้ถึง CFO ก่อน ผจก.บัญชี ทั้งเงินต้นและส่วนต่าง
- LINE ขออนุมัติแสดง WA Petty Cash, วันเวลา ค.ศ., ผู้ขอพร้อม `job_title` (ว่างใช้ระดับเดิม), เลขที่, วัตถุประสงค์, ยอด และประเภท ไม่มีปุ่มดูเว็บ เหลือคำสั่งตามสิทธิ์เดิม เมนูส่งกลับ/ไม่อนุมัติเลือกเหตุผลและย้อนกลับได้ ผลสำเร็จตอบสั้นโดยไม่แก้หรือลบการ์ดเก่า และกันกดซ้ำ
- อีเมลรายวันส่งเฉพาะงานของผู้รับที่มีอีเมลถูกต้องในโปรไฟล์และยัง active รวมทุกงานของคนเดียวเป็นฉบับเดียวต่อวัน ไม่มีงานไม่ส่ง เจ้าของ Budget เห็นเฉพาะงานและยอดที่ตนต้องอนุมัติ CFO รับทราบใช้ป้ายแยก แม้ใบปิดแล้วแต่ยังค้างรับทราบ
- ผู้รับสรุปรวมเพิ่มเติมเป็นตัวเลือกแอดมินกำหนด ส่งอีก scope แยกจากรายบุคคล ถ้าไม่มีอีเมล/อีเมลผิด จะแสดงชื่อในผลรอบส่งให้แก้ ไม่มีการส่งแทนไปหาคนอื่น
- ใช้วัน/เวลาประเทศไทย เก็บผลแยกผู้รับและล็อกวันส่ง ผู้รับสำเร็จแล้วไม่ส่งซ้ำเมื่อ retry หรือ `--force`; คนที่ล้มเหลว/แก้อีเมลใหม่ลองใหม่ได้ในรอบตรวจถัดไป การทดสอบส่งอีเมลหนึ่งคนไม่กินรอบรายวัน
- ประวัติแสดงล่าสุดบนสุดโดยไม่เปลี่ยนลำดับข้อมูลที่ business logic ใช้ วันที่เต็มแสดง dd/mm/yyyy ค.ศ.; งวดค่าใช้จ่ายยังเดือน/ปีแบบเดิม

## 6. OWASP API Security Top 10 (2023) & ThaiCERT Hardening Flow (`v2.18.0`)

```mermaid
flowchart TD
    Req["Incoming HTTP Request"] --> Size["JsonPayloadLimitMiddleware (> 2 MB on /api & webhooks -> 413)"]
    Size --> Rate["Admin / Scoped Rate Limiter (429 + Retry-After + API_RATE_LIMITED log)"]
    Rate --> Auth{"Auth & RBAC Check"}
    Auth -->|"Unauth JSON API"| E401["401 JSON (Cache-Control: no-store)"]
    Auth -->|"AUDITOR (Read-Only)"| RO["GET Blueprint / Overview / Health / Operations Only (POST -> 403)"]
    Auth -->|"Authorized"| Guard{"SSRF & Redirect Safety"}
    Guard -->|"Metadata / Cross-Origin JWKS / Open Redirect"| E400["400 Reject / Safe Dashboard Fallback"]
    Guard -->|"Outbound HTTP"| Out["allow_redirects=False + Explicit Timeout"]
```

## 7. Centralized Spoke Log Ingestion & Windows-Aligned Event Taxonomy (`v2.20.0`)

```mermaid
flowchart LR
    Action["Auth / Identity / Settings / Break-Glass / Export"] --> Audit["record_transaction_log()"]
    Audit --> Tax["ciam_event_taxonomy.resolve_event_metadata()"]
    Tax --> DB[("TransactionLog (event_id, severity, ciam_shipped_at)")]
    DB -->|"transaction.on_commit (non-blocking worker)"| Ship["ciam_log_shipper.ship_logs_batch() (Redacted JSON, timeout=2.5s)"]
    Ship -->|"POST /api/v1/logs/ingest"| CIAM["Central IAM SIEM Hub"]
    DB -->|"Fallback if ciam_shipped_at IS NULL (<=100)"| Agent["ciam_agent.run_agent_cycle() logs[]"]
    Agent -->|"POST /api/v1/agent/heartbeat"| CIAM
```
