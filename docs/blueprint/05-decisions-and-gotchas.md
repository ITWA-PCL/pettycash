# 05 — Architecture Decisions & Gotchas (Petty Cash)

## 1. Architecture Decision Records (ADRs)

- **ADR-01: Zero `.env` Dependency for Integrations:** CIAM, AD Gateway, and Telegram runtime configurations live in `SystemSettings` (`SecretTextField` encrypted at rest), editable at runtime without container rebuilds.
- **ADR-02: Server-Side PKCE Session + `ciam_sub` Binding:** `code_verifier`, `state`, and return target are stored in Django server-side sessions (not browser `sessionStorage`), and SSO users bind strictly to `User.ciam_sub` to prevent account takeover on username reuse.
- **ADR-03: Clock-Skew-Proof Bot Timing Guard (`v2.16.0`):** `login_challenge` compares `server_now - signed_server_ts` (HMAC-SHA256 with `SECRET_KEY` + `SECRET_KEY_FALLBACKS`) so client clock skew and browser password managers never cause false rejections.
- **ADR-04: Background Polling Isolation from Idle Timeout:** `IdleTimeoutMiddleware` enforces both `ciam_session_ttl_minutes` and `ciam_idle_timeout_minutes`, while excluding `/notifications/feed/`, `/settings/overview/health/`, and `/profile/telegram/check/` from resetting `last_activity_at`.
- **ADR-05: In-App System Blueprint Without Extra Dependencies:** `apps/core/blueprint.py` reads the whitelisted `docs/blueprint/*.md` files and renders HTML + Mermaid blocks in pure Python without adding external Markdown libraries to `requirements.txt`.
- **ADR-06: Zero-Trust Coordinated SSO Idle Logout & `prompt=login` Enforcement (`v2.17.0`):** On idle timeout, active SSO sessions revoke both Spoke and CIAM central sessions via `{ciam_base_url}/api/v1/oauth/logout?full_logout=1&reason=idle_timeout` before returning to `/login/?reason=idle_timeout`, and store `sso_force_reauth_reason=idle_timeout` in Django session (mirrored in `sessionStorage` on `/login/`) so any subsequent SSO click appends `&prompt=login&reason=idle_timeout` until login succeeds. Local or Break-Glass sessions fall back directly to Spoke `/login/?reason=idle_timeout`.

## 2. Critical Implementation Gotchas

- **`verify_bot_defense(request)` Return Contract:** Existing tests (`apps/accounts/tests_return_target.py`) patch `verify_bot_defense` with `return_value=(True, '', 200)`. Always preserve the 3-tuple `(bool, str, int)` signature and pass extra info via `request._bot_defense_meta`.
- **No `<form>` Submit Inside `#idle-timeout-dialog`:** `templates/base.html` attaches a global `submit` listener that activates `#page-loading-overlay`. All buttons in `#idle-timeout-dialog` must be `type="button"` using `fetch()` or triggering the existing logout form intentionally.
- **System Settings Generic Loop Exclusion:** Any new `ciam_*` field added to `SystemSettingsForm` must also be excluded from the generic loop in `templates/core/system_settings.html` so it does not render twice.
- **Section E (In-App AI Copilot):** Intentionally omitted because PettyCash currently has no in-app AI chat feature.
- **Push SOP:** Always read `HANDOFF.md`, run `git fetch origin`, work on `Sec1`, and never push directly to `main`.

## 3. Pre-Commit Verification Checklist

- [ ] `.venv\Scripts\python.exe manage.py check` passes with 0 issues
- [ ] `.venv\Scripts\python.exe manage.py makemigrations --check --dry-run` reports `No changes detected`
- [ ] `.venv\Scripts\python.exe manage.py test apps.accounts apps.core apps.claims` passes 100%
- [ ] `docs/blueprint/*.md` updated to match any code/API/model changes and contains **zero secrets**
- [ ] `git diff --check` clean and `git status` contains no `.env`, DB dumps, or credential files
