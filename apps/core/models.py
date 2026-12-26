from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.utils import timezone
from .secret_fields import SecretTextField


AUDIT_ACTION_LABELS = {
    'UPDATE_EMAIL_SETTINGS': 'แก้ไขการตั้งค่าอีเมล', 'TEST_EMAIL': 'ส่งอีเมลทดสอบ', 'DAILY_EMAIL_DIGEST': 'ส่งสรุปงานค้างทางอีเมล',
    "CORRECT_REQUESTED": "บัญชีแก้ยอดก่อนจ่าย",
    "LOGIN_LOCAL": "เข้าสู่ระบบ (บัญชีภายใน)", "LOGIN_AD": "เข้าสู่ระบบ (Active Directory)", "LOGIN_SSO": "เข้าสู่ระบบ (SSO)",
    "CREATE_USER": "สร้างผู้ใช้", "UPDATE_USER": "แก้ไขผู้ใช้", "ENABLE_USER": "เปิดใช้งานผู้ใช้", "DISABLE_USER": "ปิดใช้งานผู้ใช้", "DELETE_USER": "ลบผู้ใช้",
    "CREATE_CLAIM": "สร้างคำขอ", "UPDATE_CLAIM": "แก้ไขคำขอ", "SUBMIT_CLAIM": "ส่งคำขออนุมัติ", "APPROVE_CLAIM": "อนุมัติคำขอ", "ACKNOWLEDGE_CLAIM": "CFO รับทราบคำขอ", "RETURN_CLAIM": "ส่งกลับแก้ไข", "REJECT_CLAIM": "ไม่อนุมัติคำขอ",
    "PAY_CLAIM": "บันทึกจ่ายเงิน", "CONFIRM_RECEIPT": "ยืนยันรับเงิน", "RECORD_ACTUAL": "บันทึกยอดใช้จริง", "COMPLETE_CLAIM": "ปิดรายการ", "CANCEL_CLAIM": "ยกเลิกคำขอ (รับเงินคืนครบ)", "EXPORT_CLAIMS": "ส่งออกรายการคำขอเป็น Excel", "DELETE_CLAIM": "ลบคำขอ", "DELETE_ATTACHMENT": "ลบไฟล์แนบ",
    "CREATE_BUDGET": "เพิ่ม Budget", "UPDATE_BUDGET": "แก้ไข Budget", "DELETE_BUDGET": "ลบ Budget",
    "CREATE_BU": "เพิ่ม BU", "UPDATE_BU": "แก้ไข BU", "DELETE_BU": "ลบ BU", "IMPORT_BUDGET_MASTER": "นำเข้า BU และ Budget", "CLEAR_TEST_CLAIMS": "ล้างคำขอทดสอบ",
    "DAILY_PENDING_REMINDER": "ส่งแจ้งเตือนงานค้างประจำวัน", "AUTO_CONFIRM_RECEIPT": "ระบบถือว่ารับเงินอัตโนมัติ",
    "UPDATE_SYSTEM_SETTINGS": "แก้ไขการตั้งค่าระบบ", "TEST_DATABASE": "ทดสอบฐานข้อมูล", "TEST_AD": "ทดสอบ AD Gateway", "TEST_TELEGRAM": "ทดสอบ Telegram Bot", "TEST_TELEGRAM_WEBHOOK": "ทดสอบ Telegram Webhook",
    "SET_TELEGRAM_WEBHOOK": "เชื่อมต่อ Telegram Webhook", "TELEGRAM_BOT_STARTED": "เปิดใช้งาน Telegram Bot", "UPDATE_SERVER_CONFIGURATION": "แก้ชุดค่าตั้งต้นเซิร์ฟเวอร์", "EXPORT_SERVER_CONFIGURATION": "ดาวน์โหลดชุดค่าตั้งต้นเซิร์ฟเวอร์",
    "VIEW_SYSTEM_BLUEPRINT": "เปิดดูเอกสาร System Blueprint", "EXPORT_SYSTEM_BLUEPRINT": "ส่งออกเอกสาร System Blueprint",
    'LINE_ACTION': 'ดำเนินการผ่าน LINE', 'TEST_LINE': 'ทดสอบการแจ้งเตือน LINE', 'LINE_DEMO': 'ทดสอบปุ่ม LINE', 'LINK_LINE_ACCOUNT': 'ผูกบัญชี LINE',
}


class SystemSettings(models.Model):
    """Singleton business settings editable by Super Admin."""
    company_name = models.CharField(max_length=255, default="บริษัท วินโดว์ เอเชีย จำกัด (มหาชน)")
    document_number_prefix = models.CharField(max_length=12, default="BR", validators=[RegexValidator(r"^[A-Za-z0-9]+$", "ใช้ได้เฉพาะตัวอักษรภาษาอังกฤษและตัวเลข")])
    head_office_document_prefix = models.CharField(max_length=12, default="HO", validators=[RegexValidator(r"^[A-Za-z0-9]+$", "ใช้ได้เฉพาะตัวอักษรภาษาอังกฤษและตัวเลข")])
    branch_document_prefix = models.CharField(max_length=12, default="BR", validators=[RegexValidator(r"^[A-Za-z0-9]+$", "ใช้ได้เฉพาะตัวอักษรภาษาอังกฤษและตัวเลข")])
    executive_approval_threshold = models.DecimalField(max_digits=12, decimal_places=2, default=5000)
    cfo = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="cfo_system_settings")
    max_attachment_count = models.PositiveSmallIntegerField(default=5)
    max_attachment_size_mb = models.PositiveSmallIntegerField(default=10)
    telegram_group_chat_id = models.CharField(max_length=64, blank=True)
    telegram_bot_token = SecretTextField(blank=True)
    telegram_webhook_secret = SecretTextField(blank=True)
    server_configuration = SecretTextField(blank=True)
    telegram_enabled = models.BooleanField(default=True)
    line_enabled = models.BooleanField(default=False)
    line_channel_access_token = SecretTextField(blank=True)
    line_channel_secret = SecretTextField(blank=True)
    require_signature_on_first_login = models.BooleanField(default=True)
    claim_print_enabled = models.BooleanField(default=True)
    auto_receive_enabled = models.BooleanField(default=True)
    auto_receive_after_days = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1), MaxValueValidator(365)])
    petty_receive_after_days = models.PositiveSmallIntegerField(default=3, validators=[MinValueValidator(1), MaxValueValidator(365)])
    daily_reminder_time = models.TimeField(default="08:00")
    email_digest_enabled = models.BooleanField(default=False)
    email_digest_personal_enabled = models.BooleanField(default=True)
    email_digest_recipients = models.TextField(blank=True)
    smtp_host = models.CharField(max_length=253, blank=True)
    smtp_port = models.PositiveIntegerField(default=587, validators=[MinValueValidator(1), MaxValueValidator(65535)])
    smtp_security = models.CharField(max_length=10, default='STARTTLS', choices=[
        ('STARTTLS', 'TLS / STARTTLS (ทั่วไปใช้ Port 587)'),
        ('SSL', 'SSL / TLS (ทั่วไปใช้ Port 465)'), ('NONE', 'ไม่เข้ารหัส (สำหรับ Mail Relay ภายใน)'),
    ])
    smtp_username = models.CharField(max_length=254, blank=True)
    smtp_password = SecretTextField(blank=True)
    smtp_from_email = models.EmailField(blank=True)
    smtp_from_name = models.CharField(max_length=150, default='WA Petty Cash')
    email_scheduler_checked_at = models.DateTimeField(null=True, blank=True)
    log_retention_days = models.PositiveSmallIntegerField(default=30, validators=[MinValueValidator(1)])
    public_base_url = models.URLField(blank=True)
    ad_gateway_url = models.URLField(blank=True)
    ad_app_id = models.CharField(max_length=150, blank=True)
    ad_secret_key = SecretTextField(blank=True)
    ad_origin_ip = models.GenericIPAddressField(blank=True, null=True)
    ad_enabled = models.BooleanField(default=True)
    ciam_enabled = models.BooleanField(default=False)
    ciam_base_url = models.URLField(default="https://ciam.windowasia.com", blank=True)
    ciam_client_id = models.CharField(max_length=150, default="pettycash-spoke-client", blank=True)
    ciam_client_secret = SecretTextField(blank=True)
    ciam_sso_enabled = models.BooleanField(default=False)
    ciam_break_glass_active = models.BooleanField(default=False)
    ciam_auto_provision_group = models.CharField(max_length=100, default="ผู้ขอเบิก", blank=True)
    ciam_session_ttl_minutes = models.PositiveIntegerField(
        default=480,
        validators=[MinValueValidator(15), MaxValueValidator(1440)],
    )
    ciam_idle_timeout_minutes = models.PositiveIntegerField(
        default=30,
        validators=[MinValueValidator(5), MaxValueValidator(1440)],
    )
    ciam_idle_warning_seconds = models.PositiveIntegerField(
        default=60,
        validators=[MinValueValidator(10), MaxValueValidator(300)],
    )
    ciam_m2m_key = SecretTextField(blank=True)
    maintenance_mode = models.BooleanField(default=False)
    maintenance_message = models.CharField(max_length=255, default="กำลังปรับปรุงระบบเพื่อให้ใช้งานได้ดียิ่งขึ้น")
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        self.pk = 1
        return super().save(*args, **kwargs)


class Notification(models.Model):
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    title = models.CharField(max_length=200)
    message = models.CharField(max_length=500, blank=True)
    link = models.CharField(max_length=500, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        indexes = [models.Index(fields=("recipient", "is_read", "created_at"), name="notif_recipient_read_idx")]


class DailyReminderRun(models.Model):
    """One persisted marker prevents the scheduler from notifying twice per day."""
    run_date = models.DateField(unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-run_date",)


class EmailDigestRun(models.Model):
    class Status(models.TextChoices):
        RUNNING = 'RUNNING', 'กำลังส่ง'
        SUCCESS = 'SUCCESS', 'ส่งสำเร็จ'
        PARTIAL = 'PARTIAL', 'ส่งสำเร็จบางส่วน'
        FAILED = 'FAILED', 'ส่งไม่สำเร็จ'

    run_date = models.DateField(unique=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.RUNNING)
    pending_count = models.PositiveIntegerField(default=0)
    sent_count = models.PositiveIntegerField(default=0)
    failed_count = models.PositiveIntegerField(default=0)
    missing_email_users = models.JSONField(default=list, blank=True)
    last_attempt_at = models.DateTimeField(default=timezone.now)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ('-run_date',)


class EmailDigestDelivery(models.Model):
    run = models.ForeignKey(EmailDigestRun, on_delete=models.CASCADE, related_name='deliveries')
    email = models.EmailField()
    scope = models.CharField(max_length=40, default='SUMMARY')
    sent_at = models.DateTimeField(null=True, blank=True)
    error_code = models.CharField(max_length=50, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=('run', 'email', 'scope'), name='unique_digest_delivery')]


class TelegramWebhookCheck(models.Model):
    """An admin-initiated Telegram callback health check."""
    token = models.CharField(max_length=32, unique=True)
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="telegram_webhook_checks")
    created_at = models.DateTimeField(auto_now_add=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-created_at",)


class BusinessUnit(models.Model):
    """Selectable Distribution Rule from the BU master list."""

    code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=150)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("code",)

    def __str__(self):
        return self.code


class Budget(models.Model):
    """A department Budget name and type, without an allocated amount."""

    class Category(models.TextChoices):
        EXPENSE = "Expense", "Expense"
        ASSET = "Asset", "Asset"

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="budgets")
    department = models.CharField(max_length=150, blank=True)
    name = models.CharField(max_length=150)
    category = models.CharField(max_length=20, choices=Category.choices, default=Category.EXPENSE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=("department", "name"), name="unique_department_budget_name")]

    def __str__(self):
        return f"{self.owner} · {self.name}"


class AdminAuditLog(models.Model):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=100)
    target = models.CharField(max_length=255, blank=True)
    detail = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        indexes = [models.Index(fields=("created_at",), name="audit_created_at_idx")]

    @property
    def label(self):
        return AUDIT_ACTION_LABELS.get(self.action, self.action.replace("_", " ").title())


class TelegramBotContact(models.Model):
    """Verified private-chat contact for one bot; user IDs remain admin-managed."""
    bot_key = models.CharField(max_length=64)
    telegram_user_id = models.CharField(max_length=32)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    blocked_at = models.DateTimeField(null=True, blank=True)
    last_update_id = models.BigIntegerField(default=-1)

    class Meta:
        constraints = [models.UniqueConstraint(fields=('bot_key', 'telegram_user_id'), name='unique_telegram_bot_contact')]


class LineContact(models.Model):
    bot_key = models.CharField(max_length=64)
    line_user_id = models.CharField(max_length=33)
    display_name = models.CharField(max_length=200, blank=True)
    is_friend = models.BooleanField(default=True)
    last_event_timestamp = models.BigIntegerField(default=0)
    first_seen_at = models.DateTimeField(default=timezone.now)
    last_seen_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [models.UniqueConstraint(fields=('bot_key', 'line_user_id'), name='unique_line_contact')]
        ordering = ('-last_seen_at', '-pk')

    def __str__(self):
        return f'{self.display_name or "บัญชี LINE"} · …{self.line_user_id[-6:]}'


class TransactionLog(models.Model):
    """
    ISO 27001 Security Audit Trail (v2.20.0 Section 2.2 & 17.2).
    Standardized cross-application audit logging format with Windows-aligned Event IDs.
    """
    category = models.CharField(max_length=50)  # 'ciam_sso', 'security_break_glass', 'system_setting', 'password_policy', 'identity'
    action = models.CharField(max_length=100)
    event_id = models.PositiveIntegerField(default=5603)
    severity = models.CharField(max_length=16, default="INFO")
    status = models.CharField(max_length=20, default="success")  # 'success', 'failed', 'warning', 'info'
    ip_address = models.CharField(max_length=50, default="127.0.0.1 (SYSTEM)")
    message = models.CharField(max_length=500)
    details = models.TextField(blank=True, null=True)  # JSON String
    records_count = models.IntegerField(default=0)
    duration_ms = models.IntegerField(default=0)
    triggered_by = models.CharField(max_length=100)
    ciam_shipped_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        indexes = [
            models.Index(fields=("category",), name="trans_log_cat_idx"),
            models.Index(fields=("event_id",), name="trans_log_event_id_idx"),
            models.Index(fields=("severity",), name="trans_log_severity_idx"),
            models.Index(fields=("ciam_shipped_at",), name="trans_log_shipped_idx"),
            models.Index(fields=("ip_address",), name="idx_trans_logs_ip"),
            models.Index(fields=("-created_at",), name="trans_log_created_idx"),
        ]

    @property
    def event_label(self) -> str:
        from .ciam_event_taxonomy import EVENT_ID_LABELS
        return EVENT_ID_LABELS.get(self.event_id, "เหตุการณ์ระบบ")

    def __str__(self):
        return f"[{self.event_id}/{self.severity}] [{self.category}] {self.action} ({self.status}) - {self.triggered_by}"
