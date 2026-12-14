"""SSRF & Outbound URL/Host Validation (OWASP API7:2023)."""
import ipaddress
import re
from urllib.parse import urlsplit

CLOUD_METADATA_HOSTS = {
    "metadata.google.internal",
    "metadata.goog",
    "metadata",
    "instance-data",
    "169.254.169.254",
    "fd00:ec2::254",
}

ALWAYS_BLOCKED_NETWORKS = (
    ipaddress.ip_network("169.254.0.0/16"),   # Link-local / Cloud Metadata IPv4
    ipaddress.ip_network("0.0.0.0/8"),        # Unspecified IPv4
    ipaddress.ip_network("fe80::/10"),        # Link-local IPv6
    ipaddress.ip_network("fd00:ec2::254/128"),# AWS IMDSv2 IPv6
    ipaddress.ip_network("::/128"),           # Unspecified IPv6
)

PRIVATE_NETWORKS = (
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("fc00::/7"),
)


def _is_metadata_hostname(hostname: str) -> bool:
    host = hostname.strip().rstrip(".").lower()
    if host in CLOUD_METADATA_HOSTS:
        return True
    if host.endswith(".metadata.google.internal") or host.endswith(".internal"):
        return host == "metadata.google.internal" or host.endswith(".metadata.google.internal")
    return False


def _parse_ip(hostname: str):
    cleaned = hostname.strip().strip("[]")
    try:
        return ipaddress.ip_address(cleaned)
    except ValueError:
        return None


def _effective_port(parsed) -> int | None:
    try:
        if parsed.port is not None:
            return parsed.port
    except ValueError:
        return None
    if parsed.scheme == "https":
        return 443
    if parsed.scheme == "http":
        return 80
    return None


def validate_outbound_url(
    url: str,
    *,
    allow_private: bool = True,
    allowed_schemes: tuple = ("https", "http"),
    require_same_origin_as: str = "",
) -> str:
    """
    Validate an outbound HTTP(S) URL against SSRF vectors (API7:2023).
    Blocks control characters, embedded credentials, cloud metadata/link-local IPs,
    and optionally private/loopback networks or cross-origin mismatches.
    """
    raw = (url or "").strip()
    if not raw:
        raise ValueError("กรุณาระบุ URL")
    if any(ch in raw for ch in ("\r", "\n", "\x00")) or any(ord(ch) < 32 for ch in raw):
        raise ValueError("URL มีอักขระควบคุมที่ไม่ได้รับอนุญาต")

    try:
        parsed = urlsplit(raw)
    except ValueError as exc:
        raise ValueError("รูปแบบ URL ไม่ถูกต้อง") from exc

    scheme = (parsed.scheme or "").lower()
    if scheme not in allowed_schemes:
        raise ValueError(f"URL ต้องขึ้นต้นด้วย {', '.join(allowed_schemes)}")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("ไม่อนุญาตให้ฝัง username/password ใน URL")
    if not parsed.hostname:
        raise ValueError("ไม่พบชื่อ Host ใน URL")

    try:
        _ = parsed.port
    except ValueError as exc:
        raise ValueError("หมายเลข Port ใน URL ไม่ถูกต้อง") from exc

    hostname = parsed.hostname.strip().rstrip(".").lower()
    if _is_metadata_hostname(hostname):
        raise ValueError("ไม่อนุญาตให้เชื่อมต่อ Cloud Metadata Host")

    ip_obj = _parse_ip(hostname)
    if ip_obj is not None:
        if any(ip_obj in net for net in ALWAYS_BLOCKED_NETWORKS):
            raise ValueError("ไม่อนุญาตให้เชื่อมต่อ Link-Local หรือ Cloud Metadata IP")
        if not allow_private and (
            ip_obj.is_private
            or ip_obj.is_loopback
            or ip_obj.is_link_local
            or ip_obj.is_reserved
            or ip_obj.is_multicast
            or any(ip_obj in net for net in PRIVATE_NETWORKS)
        ):
            raise ValueError("ไม่อนุญาตให้ใช้ Private หรือ Loopback IP สำหรับ Public URL")
    elif not allow_private and hostname in ("localhost", "localhost.localdomain"):
        raise ValueError("ไม่อนุญาตให้ใช้ localhost สำหรับ Public URL")

    if require_same_origin_as:
        ref = urlsplit(require_same_origin_as.strip())
        ref_scheme = (ref.scheme or "").lower()
        ref_host = (ref.hostname or "").strip().rstrip(".").lower()
        if (scheme, hostname, _effective_port(parsed)) != (ref_scheme, ref_host, _effective_port(ref)):
            raise ValueError("URL ปลายทางต้องอยู่ใน Origin เดียวกับระบบต้นทาง")

    return raw.rstrip("/")


def validate_outbound_host(host: str) -> str:
    """Validate an SMTP/service hostname or IP against injection and metadata SSRF."""
    raw = (host or "").strip()
    if not raw:
        return ""
    if any(ch in raw for ch in ("\r", "\n", "\x00")) or re.search(r"[\s/\\:@]", raw) or raw.startswith("."):
        raise ValueError("กรอกชื่อ Host หรือ IP เท่านั้น ไม่ต้องใส่ scheme หรือ Port")
    cleaned = raw.strip("[]").rstrip(".").lower()
    if _is_metadata_hostname(cleaned):
        raise ValueError("ไม่อนุญาตให้ใช้ Cloud Metadata Host")
    ip_obj = _parse_ip(cleaned)
    if ip_obj is not None and any(ip_obj in net for net in ALWAYS_BLOCKED_NETWORKS):
        raise ValueError("ไม่อนุญาตให้ใช้ Link-Local หรือ Cloud Metadata IP")
    return raw
