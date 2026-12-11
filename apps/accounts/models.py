from pathlib import Path
from uuid import uuid4

from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.utils import timezone


def signature_upload_path(instance: "User", filename: str) -> str:
    extension = Path(filename).suffix.lower() or ".png"
    return f"signatures/{instance.pk or 'pending'}/{uuid4().hex}{extension}"


class User(AbstractUser):
    class NotificationChannel(models.TextChoices):
        TELEGRAM = 'TELEGRAM', 'Telegram'
        LINE = 'LINE', 'LINE (สำหรับ CEO)'

    class PositionLevel(models.TextChoices):
        EMPLOYEE = "EMPLOYEE", "พนักงาน"
        MANAGER = "MANAGER", "ผู้จัดการ"
        EXECUTIVE = "EXECUTIVE", "ผู้บริหาร"

    class ThemePreference(models.TextChoices):
        LIGHT = "LIGHT", "โหมดสว่าง"
        DARK = "DARK", "โหมดมืด"

    class AuthSource(models.TextChoices):
        LOCAL = "LOCAL", "บัญชีภายใน"
        AD = "AD", "Active Directory"

    class WorkLocation(models.TextChoices):
        HEAD_OFFICE = "HQ", "สำนักงานใหญ่"
        BRANCH = "BRANCH", "กาญจนบุรี"
        OTHER = "OTHER", "อื่นๆ"

    auth_source = models.CharField(max_length=10, choices=AuthSource.choices, default=AuthSource.LOCAL)
    is_ad_auth = models.BooleanField(default=False, verbose_name="อนุญาต AD Authentication")
    business_unit = models.CharField(max_length=150, blank=True)
    position_level = models.CharField(max_length=12, choices=PositionLevel.choices, default=PositionLevel.EMPLOYEE)
    job_title = models.CharField(max_length=150, blank=True, verbose_name='ชื่อตำแหน่ง',
                                help_text='เช่น COO, CFO หรือชื่อหน้าที่งาน ใช้แสดงข้อมูลเท่านั้น')
    department = models.CharField(max_length=150, blank=True)
    work_location = models.CharField(max_length=10, choices=WorkLocation.choices, default=WorkLocation.HEAD_OFFICE)
    work_location_other = models.CharField(max_length=150, blank=True)
    supervisor = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="direct_reports",
    )
    executive = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="executive_requesters"
    )
    accounting_manager = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="managed_requesters"
    )
    accountant = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="assigned_requesters"
    )
    telegram_user_id = models.CharField(max_length=32, null=True, blank=True)
    notification_channel = models.CharField(max_length=12, choices=NotificationChannel.choices, default=NotificationChannel.TELEGRAM)
    line_user_id = models.CharField(max_length=33, blank=True, null=True, unique=True,
        validators=[RegexValidator(r'^U[0-9a-f]{32}$', 'LINE User ID ต้องขึ้นต้นด้วย U และตามด้วยตัวเลขหรือตัวอักษร a–f จำนวน 32 ตัว')])
    alternate_payer = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="alternate_payment_requesters", verbose_name="ผู้จ่ายสำรองเมื่อเบิกเอง",
        limit_choices_to={"is_active": True, "groups__name": "เจ้าหน้าที่บัญชี"},
    )
    telegram_notifications_enabled = models.BooleanField(default=False)
    signature = models.FileField(upload_to=signature_upload_path, blank=True)
    signature_updated_at = models.DateTimeField(null=True, blank=True)
    password_changed_at = models.DateTimeField(null=True, blank=True, verbose_name="วันที่เปลี่ยนรหัสผ่านล่าสุด")
    must_change_password = models.BooleanField(default=False, verbose_name="ต้องเปลี่ยนรหัสผ่านในการเข้าใช้งานครั้งถัดไป")
    onboarding_completed = models.BooleanField(default=False)
    ciam_sub = models.CharField(
        max_length=255,
        blank=True,
        null=True,
        unique=True,
        verbose_name="Central IAM Subject Identifier",
    )
    theme_preference = models.CharField(
        max_length=10,
        choices=ThemePreference.choices,
        default=ThemePreference.LIGHT,
    )

    def __init__(self, *args, **kwargs):
        password_changed_at_explicit = bool(args) or ("password_changed_at" in kwargs)
        super().__init__(*args, **kwargs)
        self._password_changed_at_explicit = password_changed_at_explicit

    def check_password(self, raw_password) -> bool:
        """
        Verify raw_password against the stored hash.
        Preserve password_changed_at and must_change_password when Django
        upgrades the password hash in-place (rehash) during verification.
        """
        orig_changed_at = self.password_changed_at
        orig_must_change = self.must_change_password
        self._is_rehashing = True
        try:
            return super().check_password(raw_password)
        finally:
            self._is_rehashing = False
            self.password_changed_at = orig_changed_at
            self.must_change_password = orig_must_change

    def set_password(self, raw_password) -> None:
        super().set_password(raw_password)
        if raw_password is not None and not getattr(self, "_is_rehashing", False):
            self.password_changed_at = timezone.now()
            self.must_change_password = False
            self._password_changed_at_explicit = True

    def save(self, *args, **kwargs):
        if (
            self._state.adding
            and self.password_changed_at is None
            and not getattr(self, "_password_changed_at_explicit", False)
        ):
            self.password_changed_at = timezone.now()

        update_fields = kwargs.get("update_fields")
        if update_fields is not None:
            fields_set = set(update_fields)
            if "password" in fields_set and not getattr(self, "_is_rehashing", False):
                fields_set.update({"password_changed_at", "must_change_password"})
                kwargs["update_fields"] = list(fields_set)

        return super().save(*args, **kwargs)

    @property
    def is_local_account(self) -> bool:
        """True if this account manages its password locally, not via AD or external SSO."""
        return not self.is_ad_auth and self.auth_source != self.AuthSource.AD

    def check_password_expired(self) -> tuple[bool, int]:
        """
        Check 90-day password rotation policy for local accounts only.
        Returns (is_expired: bool, days_left: int). AD accounts always return (False, 90).
        """
        if not self.is_local_account:
            return False, 90
        if self.must_change_password:
            return True, 0
        from .password_policy import is_password_expired
        return is_password_expired(self.password_changed_at)

    @property
    def has_signature(self) -> bool:
        return bool(self.signature)

    @property
    def name_with_position(self):
        return f'{self.get_full_name() or self.username} ({self.get_position_level_display()})'

    def has_role(self, role_name: str) -> bool:
        """Return whether this user has a business role or is a Django superuser."""
        return self.is_superuser or self.groups.filter(name=role_name).exists()

    @property
    def role_names(self) -> list[str]:
        return list(self.groups.order_by("name").values_list("name", flat=True))

    def clean(self) -> None:
        super().clean()
        if self.supervisor_id and self.supervisor_id == self.pk:
            raise ValidationError({"supervisor": "ผู้ใช้ไม่สามารถเป็นหัวหน้าของตนเองได้"})
        for field_name in ("executive", "accounting_manager", "accountant", "alternate_payer"):
            if self.pk and getattr(self, f"{field_name}_id") == self.pk:
                raise ValidationError({field_name: "ผู้ใช้ไม่สามารถกำหนดตนเองในสายอนุมัติได้"})

    def claim_payer(self):
        """Use an explicitly configured substitute for an accountant's own claim."""
        from .roles import ACCOUNTANT
        payer = self.alternate_payer if self.alternate_payer_id and self.groups.filter(name=ACCOUNTANT).exists() else self.accountant
        if payer and payer.pk != self.pk and payer.is_active:
            if payer.pk != self.alternate_payer_id or payer.groups.filter(name=ACCOUNTANT).exists():
                return payer
        return None
