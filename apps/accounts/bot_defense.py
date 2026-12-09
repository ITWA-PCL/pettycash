import hashlib
import hmac
import ipaddress
import secrets
import threading
import time
from typing import Any, Dict, List, Optional, Set, Tuple
from django.conf import settings
from django.http import HttpRequest

LOGIN_CHALLENGE_MIN_ELAPSED_MS = 350
LOGIN_CHALLENGE_MAX_AGE_MS = 24 * 3600 * 1000


class SpokeRateLimiter:
    """
    Layer 1: Sliding-Window IP Rate Limiter (Section 12 / หมวด F)
    - 10 requests / 60 seconds per client IP
    - Corporate Whitelist: internal LAN, CIAM server, office WANs
    """
    def __init__(self, limit: int = 10, window: int = 60):
        self.limit = limit
        self.window = window
        self.records: Dict[str, List[float]] = {}
        self.lock = threading.Lock()
        self.whitelist = {
            "127.0.0.1",
            "localhost",
            "::1",
            "172.18.0.1",
            "157.173.219.153",
            "49.231.185.245",
            "58.8.190.63",
        }

    def is_allowed(self, ip: str) -> Tuple[bool, int]:
        if ip in self.whitelist:
            return True, 0

        now = time.time()
        with self.lock:
            timestamps = [t for t in self.records.get(ip, []) if t > (now - self.window)]
            if len(timestamps) >= self.limit:
                retry_after = max(1, int(timestamps[0] + self.window - now))
                self.records[ip] = timestamps
                return False, retry_after

            timestamps.append(now)
            self.records[ip] = timestamps
            return True, 0


spoke_rate_limiter = SpokeRateLimiter(limit=10, window=60)


# Explicit trusted reverse proxy IP set (e.g. localhost/loopback or configured in settings.TRUSTED_PROXIES)
DEFAULT_TRUSTED_PROXIES: Set[str] = {
    "127.0.0.1",
    "::1",
}


def is_trusted_proxy_ip(ip_str: str) -> bool:
    """
    Strict validation that the direct peer REMOTE_ADDR is an authorized reverse proxy.
    Matches settings.TRUSTED_PROXIES if configured, or loopback.
    """
    if not ip_str:
        return False

    configured = getattr(settings, "TRUSTED_PROXIES", None)
    if configured:
        if isinstance(configured, (list, tuple, set)):
            if ip_str in configured:
                return True
            for item in configured:
                try:
                    if "/" in str(item) and ipaddress.ip_address(ip_str) in ipaddress.ip_network(item, strict=False):
                        return True
                except ValueError:
                    continue
        return False

    # Default strictly to loopback addresses
    if ip_str in DEFAULT_TRUSTED_PROXIES:
        return True
    try:
        ip_obj = ipaddress.ip_address(ip_str)
        return ip_obj.is_loopback
    except ValueError:
        return False


def extract_client_ip(request: HttpRequest) -> str:
    """
    Resolve client IP safely without trusting spoofable client headers.
    Only inspects X-Forwarded-For if REMOTE_ADDR is an authorized local reverse proxy.
    """
    remote_addr = (request.META.get("REMOTE_ADDR") or "").strip()

    if is_trusted_proxy_ip(remote_addr):
        xff = request.META.get("HTTP_X_FORWARDED_FOR")
        if xff:
            parts = [ip.strip() for ip in xff.split(",") if ip.strip()]
            if parts:
                return parts[0]

    return remote_addr or "127.0.0.1"


def create_login_challenge(secret_key: Optional[str] = None) -> Dict[str, Any]:
    """
    Create a Clock-Skew-Proof Server-Signed HMAC Login Challenge (v2.16.0 Section F.4).
    """
    key = str(secret_key or settings.SECRET_KEY)
    ts_ms = int(time.time() * 1000)
    nonce = secrets.token_hex(8)
    sig = hmac.new(
        key.encode("utf-8"),
        f"{ts_ms}.{nonce}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return {
        "challenge_token": f"{ts_ms}.{nonce}.{sig}",
        "server_ts_ms": ts_ms,
        "min_elapsed_ms": LOGIN_CHALLENGE_MIN_ELAPSED_MS,
    }


def verify_login_challenge(
    token: str,
    secret_key: Optional[str] = None,
    min_elapsed_ms: int = LOGIN_CHALLENGE_MIN_ELAPSED_MS,
) -> Tuple[bool, Optional[int], str]:
    """
    Verify server-signed login challenge using strictly server-clock delta.
    Supports SECRET_KEY_FALLBACKS during key rotation.
    """
    parts = (token or "").split(".")
    if len(parts) != 3:
        return False, None, "INVALID_SIGNATURE"

    ts_str, nonce, sig = parts
    if not ts_str.isdigit() or not nonce:
        return False, None, "INVALID_SIGNATURE"

    keys = (
        [secret_key]
        if secret_key
        else [settings.SECRET_KEY, *getattr(settings, "SECRET_KEY_FALLBACKS", [])]
    )
    msg = f"{ts_str}.{nonce}".encode("utf-8")
    valid_sig = any(
        hmac.compare_digest(
            sig,
            hmac.new(str(k).encode("utf-8"), msg, hashlib.sha256).hexdigest(),
        )
        for k in keys
        if k
    )
    if not valid_sig:
        return False, None, "INVALID_SIGNATURE"

    delta_ms = int(time.time() * 1000) - int(ts_str)
    if delta_ms < min_elapsed_ms:
        return False, delta_ms, "TOO_FAST"
    if delta_ms > LOGIN_CHALLENGE_MAX_AGE_MS:
        return False, delta_ms, "EXPIRED_CHALLENGE"
    return True, delta_ms, "OK"


def verify_bot_defense(request: HttpRequest) -> Tuple[bool, str, int]:
    """
    Evaluates Layer 1, Layer 2, and Layer 3 Bot Defense (v2.16.0).
    Returns (is_passed: bool, error_message: str, http_status_code: int).
    Stores structured metadata in request._bot_defense_meta for headers & audit logs.
    """
    client_ip = extract_client_ip(request)
    meta: Dict[str, Any] = {
        "client_ip": client_ip,
        "event_code": "",
        "retry_after": 0,
        "challenge_expired": False,
        "reason": "OK",
    }
    request._bot_defense_meta = meta

    # Layer 1: IP Rate Limiting
    allowed, retry_after = spoke_rate_limiter.is_allowed(client_ip)
    if not allowed:
        meta["event_code"] = "IP_RATE_LIMITED"
        meta["retry_after"] = retry_after
        meta["reason"] = "RATE_LIMITED"
        return False, f"คำขอเข้าสู่ระบบถี่เกินกำหนด กรุณารอ {retry_after} วินาที แล้วลองใหม่อีกครั้ง", 429

    # Layer 2: Decoy Honeypot Trap
    corp_fax = request.POST.get("corporate_fax", "").strip()
    sec_honey = request.POST.get("security_honey", "").strip()
    if corp_fax or sec_honey:
        meta["event_code"] = "BOT_HONEYPOT_DETECTED"
        meta["reason"] = "HONEYPOT"
        return False, "ชื่อผู้ใช้หรือรหัสผ่านไม่ถูกต้อง", 401

    # Layer 3: Submission Velocity & Timing Guard (Server-Signed Challenge -> Monotonic Fallback -> Legacy TS)
    login_challenge = request.POST.get("login_challenge", "").strip()
    if login_challenge:
        ok, _, reason = verify_login_challenge(login_challenge)
        if not ok:
            meta["event_code"] = "BOT_TIMING_VIOLATION"
            meta["reason"] = reason
            meta["challenge_expired"] = reason in ("EXPIRED_CHALLENGE", "INVALID_SIGNATURE")
            msg = (
                "ตรวจพบความเร็วการส่งข้อมูลผิดปกติ กรุณาลองใหม่อีกครั้ง"
                if reason == "TOO_FAST"
                else "หน้าเข้าสู่ระบบหมดอายุ กรุณาลองใหม่อีกครั้ง"
            )
            return False, msg, 400
        return True, "", 200

    client_elapsed_ms = request.POST.get("client_elapsed_ms", "").strip()
    if client_elapsed_ms:
        try:
            elapsed = float(client_elapsed_ms)
        except ValueError:
            elapsed = -1
        if elapsed < LOGIN_CHALLENGE_MIN_ELAPSED_MS:
            meta["event_code"] = "BOT_TIMING_VIOLATION"
            meta["reason"] = "TOO_FAST_CLIENT_ELAPSED"
            return False, "ตรวจพบความเร็วการส่งข้อมูลผิดปกติ กรุณาลองใหม่อีกครั้ง", 400
        return True, "", 200

    form_render_ts = request.POST.get("form_render_ts", "").strip()
    if form_render_ts and form_render_ts.isdigit():
        now_ms = int(time.time() * 1000)
        render_ms = int(form_render_ts)
        delta_ms = now_ms - render_ms
        if delta_ms < 400 or delta_ms < -10000:
            meta["event_code"] = "BOT_TIMING_VIOLATION"
            meta["reason"] = "LEGACY_TIMING_VIOLATION"
            return False, "ตรวจพบความเร็วการส่งข้อมูลผิดปกติ กรุณาลองใหม่อีกครั้ง", 400

    return True, "", 200

