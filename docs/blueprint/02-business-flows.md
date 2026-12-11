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
    DRAFT["DRAFT (แบบร่าง)"] -->|"Submit + Expense Month Check"| SUP["PENDING_SUPERVISOR"]
    SUP -->|"Approve"| EXEC{"Amount > threshold or Manager?"}
    EXEC -->|"Yes"| EX["PENDING_EXECUTIVE"]
    EXEC -->|"No"| ACC["PENDING_ACCOUNTING"]
    EX -->|"Approve"| ACC
    ACC -->|"Approve"| CFO{"CFO Approval Needed?"}
    CFO -->|"Yes"| CFOW["PENDING_CFO"]
    CFO -->|"No"| PAY["APPROVED (รอจ่ายเงิน)"]
    CFOW -->|"Approve"| PAY
    PAY -->|"Pay + Slip"| PAID["PAID (รอยืนยันรับเงิน)"]
    PAID -->|"Confirm / Auto-Receive"| FIN{"Request Type?"}
    FIN -->|"PETTY_CASH"| DONE["COMPLETED"]
    FIN -->|"ADVANCE / BORROW"| CLR["PENDING_CLEARANCE -> COMPLETED"]
```
