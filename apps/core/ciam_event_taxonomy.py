"""
Central IAM v2.20.0 — Windows-Aligned Numeric Event ID Taxonomy (Section 17.2).

Maps internal (category, action, status) audit events to Microsoft Windows Security
Event IDs (46xx/47xx) and Window Asia CIAM codes (51xx-56xx) without altering existing
TransactionLog call sites.
"""
from typing import Any, Dict, Optional, Tuple

SEVERITY_CHOICES: Tuple[str, ...] = ("INFO", "LOW", "MEDIUM", "HIGH", "CRITICAL")

EVENT_ID_LABELS: Dict[int, str] = {
    4624: "เข้าสู่ระบบสำเร็จ",
    4625: "เข้าสู่ระบบล้มเหลว / ถูกปฏิเสธ",
    4634: "ออกจากระบบ",
    4647: "ตัดเซสชันอัตโนมัติ (Idle Timeout)",
    4648: "ยืนยันตัวตนข้ามระบบ (SSO / OIDC)",
    4719: "แก้ไขการตั้งค่าระบบ / นโยบายความปลอดภัย",
    4720: "สร้างบัญชีผู้ใช้ / ค้นพบบัญชีใหม่",
    4722: "เปิดใช้งานบัญชีผู้ใช้",
    4723: "ผู้ใช้เปลี่ยนรหัสผ่านเอง",
    4724: "ผู้ดูแลระบบรีเซ็ตรหัสผ่าน",
    4725: "ปิดใช้งาน / ระงับสิทธิ์บัญชีผู้ใช้",
    4726: "ลบบัญชีผู้ใช้",
    4728: "เปลี่ยนแปลงบทบาท / สิทธิ์ผู้ดูแล",
    4738: "แก้ไขข้อมูลโปรไฟล์ / บัญชีผู้ใช้",
    4740: "บัญชีถูกล็อก / บล็อกบอทและ Rate Limit",
    5104: "เปิดดู / ส่งออกข้อมูลลับหรือการตั้งค่าเซิร์ฟเวอร์",
    5105: "เปิดดู / ส่งออกเอกสาร System Blueprint",
    5301: "ซิงก์ข้อมูลบัญชีกับ Central IAM",
    5601: "เปิด/ปิดโหมดฉุกเฉิน Break-Glass",
    5602: "ส่งออกข้อมูล / รายงานสำคัญ",
    5603: "เหตุการณ์ระบบทั่วไป",
}

EVENT_CATEGORY_CHOICES: Tuple[str, ...] = (
    "AUTH",
    "POLICY",
    "IDENTITY",
    "SYNC",
    "SPOKE_APP",
)

# (category, action) -> (event_id, severity, action_type, event_category)
_EXACT_EVENT_MAP: Dict[Tuple[str, str], Tuple[int, str, str, str]] = {
    ("ciam_sso", "login_success"): (4648, "INFO", "SPOKE_SSO_LOGIN_SUCCESS", "AUTH"),
    ("authentication", "login_success"): (4624, "INFO", "SPOKE_LOGIN_SUCCESS", "AUTH"),
    ("security_break_glass", "fallback_ad_login"): (4624, "LOW", "SPOKE_BREAK_GLASS_AD_LOGIN", "AUTH"),
    ("ciam_sso", "login_failed"): (4625, "MEDIUM", "SPOKE_SSO_LOGIN_FAILED", "AUTH"),
    ("authentication", "login_failed"): (4625, "MEDIUM", "SPOKE_LOGIN_FAILED", "AUTH"),
    ("authentication", "logout"): (4634, "INFO", "SPOKE_LOGOUT", "AUTH"),
    ("ciam_sso", "logout"): (4634, "INFO", "SPOKE_LOGOUT", "AUTH"),
    ("ciam_sso", "session_idle_timeout"): (4647, "LOW", "SPOKE_IDLE_TIMEOUT", "AUTH"),
    ("system_setting", "update_ciam_settings"): (4719, "MEDIUM", "SPOKE_SETTINGS_CHANGED", "POLICY"),
    ("system_setting", "update_system_settings"): (4719, "MEDIUM", "SPOKE_SETTINGS_CHANGED", "POLICY"),
    ("system_setting", "update_email_settings"): (4719, "MEDIUM", "SPOKE_SETTINGS_CHANGED", "POLICY"),
    ("system_setting", "update_server_configuration"): (4719, "MEDIUM", "SPOKE_SETTINGS_CHANGED", "POLICY"),
    ("system_setting", "export_server_configuration"): (5104, "HIGH", "SPOKE_SECRET_EXPORT", "POLICY"),
    ("ciam_sso", "auto_provision_user"): (4720, "LOW", "SPOKE_USER_CREATED", "IDENTITY"),
    ("identity", "create_user"): (4720, "LOW", "SPOKE_USER_CREATED", "IDENTITY"),
    ("ciam_sso", "account_reactivated"): (4722, "LOW", "SPOKE_USER_ENABLED", "IDENTITY"),
    ("identity", "enable_user"): (4722, "LOW", "SPOKE_USER_ENABLED", "IDENTITY"),
    ("password_policy", "change_password"): (4723, "LOW", "SPOKE_PASSWORD_CHANGED", "IDENTITY"),
    ("password_policy", "admin_reset_password"): (4724, "MEDIUM", "SPOKE_PASSWORD_RESET", "IDENTITY"),
    ("ciam_sso", "account_deactivated"): (4725, "HIGH", "SPOKE_USER_DISABLED", "IDENTITY"),
    ("identity", "disable_user"): (4725, "HIGH", "SPOKE_USER_DISABLED", "IDENTITY"),
    ("identity", "delete_user"): (4726, "HIGH", "SPOKE_USER_DELETED", "IDENTITY"),
    ("identity", "update_user_roles"): (4728, "HIGH", "SPOKE_ROLE_CHANGED", "IDENTITY"),
    ("identity", "update_user"): (4738, "LOW", "SPOKE_USER_UPDATED", "IDENTITY"),
    ("security_break_glass", "toggle_break_glass"): (5601, "CRITICAL", "SPOKE_BREAK_GLASS_TOGGLED", "SPOKE_APP"),
    ("data_export", "export_claims"): (5602, "LOW", "SPOKE_DATA_EXPORT", "SPOKE_APP"),
}


def resolve_event_metadata(
    category: str,
    action: str,
    status: str = "success",
    details: Optional[Any] = None,
) -> Tuple[int, str, str, str]:
    """Return (event_id, severity, action_type, event_category) for a TransactionLog entry."""
    cat = (category or "").strip()
    act = (action or "").strip()
    st = (status or "success").strip().lower()

    exact = _EXACT_EVENT_MAP.get((cat, act))
    if exact is not None:
        return exact

    if cat in ("bot_defense", "rate_limit"):
        return (4740, "HIGH", "SPOKE_BOT_OR_RATE_LIMIT", "AUTH")
    if cat == "system_blueprint":
        return (5105, "INFO", "SPOKE_BLUEPRINT_ACCESS", "POLICY")
    if cat == "ciam_sync":
        return (5301, "INFO", "SPOKE_DIRECTORY_SYNC", "SYNC")

    default_severity = "INFO" if st in ("success", "info") else "MEDIUM"
    clean_action = (act or "event").upper().replace(" ", "_")
    return (5603, default_severity, f"SPOKE_{clean_action}"[:80], "SPOKE_APP")
