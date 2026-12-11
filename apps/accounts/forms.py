import base64
from io import BytesIO

from django import forms
from django.contrib.auth.models import Group
from django.core.files.base import ContentFile
from django.core.exceptions import ValidationError
from django.contrib.auth.password_validation import validate_password
from django.utils import timezone
from PIL import Image

from apps.core.models import BusinessUnit, LineContact
from .models import User
from .password_policy import apply_local_password, validate_local_password
from .roles import ACCOUNTANT, ACCOUNTING_APPROVER, REQUESTER, ROLE_NAMES, SUPERVISOR_APPROVER


class ProfilePasswordForm(forms.Form):
    password = forms.CharField(
        label="รหัสผ่านใหม่",
        widget=forms.PasswordInput(render_value=False, attrs={"autocomplete": "new-password", "placeholder": "ตั้งรหัสผ่านใหม่"}),
        help_text="ความยาว 8-16 ตัวอักษร ประกอบด้วยตัวพิมพ์ใหญ่ พิมพ์เล็ก ตัวเลข อักขระพิเศษ ห้ามมี Username และห้ามซ้ำรหัสเดิม",
    )

    def __init__(self, user, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user

    def clean_password(self):
        password = self.cleaned_data["password"]
        validate_local_password(
            password,
            user=self.user,
            username=self.user.username,
            forbid_current_password=True,
        )
        validate_password(password, self.user)
        return password

    def save(self):
        apply_local_password(self.user, self.cleaned_data["password"], mark_must_change=False)
        self.user.save(update_fields=["password", "password_changed_at", "must_change_password"])
        return self.user


class ForcedPasswordChangeForm(forms.Form):
    old_password = forms.CharField(
        label="รหัสผ่านเดิม",
        widget=forms.PasswordInput(render_value=False, attrs={"autocomplete": "current-password", "placeholder": "กรอกรหัสผ่านเดิม", "class": "input-field"}),
    )
    new_password = forms.CharField(
        label="รหัสผ่านใหม่",
        widget=forms.PasswordInput(render_value=False, attrs={"autocomplete": "new-password", "placeholder": "กรอกรหัสผ่านใหม่ (8-16 ตัวอักษร)", "class": "input-field", "id": "id_new_password"}),
        help_text="8-16 ตัวอักษร มีตัวพิมพ์ใหญ่ พิมพ์เล็ก ตัวเลข และอักขระพิเศษ (ห้ามมี Username)",
    )
    confirm_password = forms.CharField(
        label="ยืนยันรหัสผ่านใหม่",
        widget=forms.PasswordInput(render_value=False, attrs={"autocomplete": "new-password", "placeholder": "กรอกรหัสผ่านใหม่อีกครั้งให้ตรงกัน", "class": "input-field", "id": "id_confirm_password"}),
    )

    def __init__(self, user, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user

    def clean_old_password(self):
        old_password = self.cleaned_data["old_password"]
        if not self.user.check_password(old_password):
            raise ValidationError("รหัสผ่านเดิมไม่ถูกต้อง")
        return old_password

    def clean(self):
        cleaned_data = super().clean()
        new_password = cleaned_data.get("new_password")
        confirm_password = cleaned_data.get("confirm_password")
        old_password = cleaned_data.get("old_password")

        if new_password:
            try:
                validate_local_password(
                    new_password,
                    user=self.user,
                    username=self.user.username,
                    forbid_current_password=True,
                )
            except ValidationError as exc:
                self.add_error("new_password", exc)
            else:
                if old_password and new_password == old_password:
                    self.add_error("new_password", "รหัสผ่านใหม่ต้องไม่ซ้ำกับรหัสผ่านเดิม")
                else:
                    try:
                        validate_password(new_password, self.user)
                    except ValidationError as exc:
                        self.add_error("new_password", exc)

        if new_password and confirm_password and new_password != confirm_password:
            self.add_error("confirm_password", "รหัสผ่านยืนยันไม่ตรงกับรหัสผ่านใหม่")

        return cleaned_data

    def save(self):
        apply_local_password(self.user, self.cleaned_data["new_password"], mark_must_change=False)
        self.user.save(update_fields=["password", "password_changed_at", "must_change_password"])
        return self.user


class SignatureSetupForm(forms.ModelForm):
    signature_upload = forms.ImageField(required=False)
    signature_data = forms.CharField(required=False, widget=forms.HiddenInput())

    class Meta:
        model = User
        fields = ()

    def clean(self):
        cleaned_data = super().clean()
        upload = cleaned_data.get("signature_upload")
        drawing = cleaned_data.get("signature_data")
        if not upload and not drawing:
            raise ValidationError("กรุณาวาดลายเซ็นหรือเลือกรูปภาพลายเซ็น")
        if upload and upload.size > 2 * 1024 * 1024:
            self.add_error("signature_upload", "ไฟล์ลายเซ็นต้องมีขนาดไม่เกิน 2 MB")
        if drawing:
            try:
                header, encoded = drawing.split(",", 1)
                if header != "data:image/png;base64":
                    raise ValueError
                image_bytes = base64.b64decode(encoded, validate=True)
                if len(image_bytes) > 2 * 1024 * 1024:
                    raise ValueError
                image = Image.open(BytesIO(image_bytes))
                image.verify()
            except (ValueError, OSError, TypeError):
                self.add_error("signature_data", "ลายเซ็นที่วาดไม่ถูกต้อง กรุณาลองใหม่")
        return cleaned_data

    def save(self, commit=True):
        user = self.instance
        upload = self.cleaned_data.get("signature_upload")
        drawing = self.cleaned_data.get("signature_data")
        if upload:
            user.signature.save(upload.name, upload, save=False)
        elif drawing:
            _, encoded = drawing.split(",", 1)
            user.signature.save("signature.png", ContentFile(base64.b64decode(encoded)), save=False)
        user.signature_updated_at = timezone.now()
        user.onboarding_completed = True
        if commit:
            user.save(update_fields=["signature", "signature_updated_at", "onboarding_completed"])
        return user


class LineContactSelect(forms.Select):
    def create_option(self, name, value, label, selected, index, subindex=None, attrs=None):
        option = super().create_option(name, value, label, selected, index, subindex, attrs)
        if value and hasattr(value, 'instance'):
            option['attrs']['data-line-id'] = value.instance.line_user_id
        return option


class UserManagementForm(forms.ModelForm):
    line_contact = forms.ModelChoiceField(queryset=LineContact.objects.none(), required=False,
        label='เลือกบัญชี LINE ที่เพิ่มเพื่อน', empty_label='เลือกบัญชี LINE', widget=LineContactSelect)
    business_unit = forms.ChoiceField(label="BU", required=False)
    password = forms.CharField(
        label="รหัสผ่านชั่วคราว",
        required=False,
        widget=forms.PasswordInput(render_value=False),
        help_text="ผู้ใช้สามารถเปลี่ยนภายหลังได้",
    )

    class Meta:
        model = User
        fields = ("username", "first_name", "last_name", "email", "job_title", "position_level", "business_unit", "department", "work_location", "supervisor", "accounting_manager", "accountant", "alternate_payer", "notification_channel", "line_user_id", "telegram_user_id", "telegram_notifications_enabled", "is_ad_auth", "groups", "is_active")
        labels = {
            "username": "ชื่อผู้ใช้", "first_name": "ชื่อ", "last_name": "นามสกุล", "email": "อีเมล",
            "business_unit": "BU", "department": "แผนก", "work_location": "สถานที่ทำงาน",
            "position_level": "ระดับตำแหน่ง",
            "supervisor": "ผู้อนุมัติ", "accounting_manager": "ผู้จัดการบัญชี", "accountant": "เจ้าหน้าที่บัญชี",
            "telegram_user_id": "Telegram User ID", "telegram_notifications_enabled": "เปิดรับการแจ้งเตือนผ่าน Telegram",
            "notification_channel": "ช่องทางแจ้งเตือนของผู้ใช้นี้", "line_user_id": "LINE User ID",
            "is_ad_auth": "ใช้ Username นี้สำหรับ Login ด้วย Active Directory",
            "groups": "Role", "is_active": "เปิดใช้งานบัญชี",
        }
        widgets = {"groups": forms.CheckboxSelectMultiple}

    def __init__(self, *args, creating=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.creating = creating
        self.fields['notification_channel'].required = False
        from apps.core.line_contacts import available_contacts
        self.fields['line_contact'].queryset = available_contacts(self.instance.pk)
        self.fields['line_contact'].empty_label = 'ใช้บัญชีที่ผูกไว้เดิม' if self.instance.line_user_id else 'เลือกบัญชี LINE'
        if self.instance.pk and self.instance.line_user_id:
            contact = self.fields['line_contact'].queryset.filter(line_user_id=self.instance.line_user_id).first()
            if contact:
                self.initial['line_contact'] = contact.pk
        bu_codes = list(BusinessUnit.objects.order_by("code").values_list("code", flat=True))
        if self.instance.pk and self.instance.business_unit and self.instance.business_unit not in bu_codes:
            bu_codes.append(self.instance.business_unit)
        self.fields["business_unit"].choices = [("", "เลือก BU (Distribution Rule)")] + [(code, code) for code in sorted(bu_codes)]
        self.fields["position_level"].required = False
        self.fields["groups"].queryset = Group.objects.filter(name__in=ROLE_NAMES).order_by("name")
        self.fields["work_location"].choices = ((User.WorkLocation.HEAD_OFFICE, "สำนักงานใหญ่"), (User.WorkLocation.BRANCH, "กาญจนบุรี"))
        active_users = User.objects.filter(is_active=True).order_by("first_name", "username")
        self.fields["supervisor"].queryset = active_users.filter(groups__name=SUPERVISOR_APPROVER).distinct()
        self.fields["accounting_manager"].queryset = active_users.filter(groups__name=ACCOUNTING_APPROVER).distinct()
        self.fields["accountant"].queryset = active_users.filter(groups__name=ACCOUNTANT).distinct()
        self.fields["alternate_payer"].queryset = active_users.filter(groups__name=ACCOUNTANT).distinct()
        for field_name in ('supervisor', 'accounting_manager', 'accountant', 'alternate_payer'):
            self.fields[field_name].label_from_instance = lambda user: user.name_with_position
        if self.instance.pk:
            for field_name in ("supervisor", "accounting_manager", "accountant", "alternate_payer"):
                self.fields[field_name].queryset = self.fields[field_name].queryset.exclude(pk=self.instance.pk)
        if creating:
            self.fields["password"].help_text = "จำเป็นสำหรับบัญชีภายในระบบเท่านั้น (8-16 ตัวอักษร มีตัวใหญ่ ตัวเล็ก ตัวเลข อักขระพิเศษ) หากเปิด AD Login สามารถเว้นว่างได้"
        else:
            self.fields["password"].help_text = "เว้นว่างไว้หากไม่ต้องการรีเซ็ตรหัสผ่าน (หากระบุรหัสผ่านชั่วคราว ผู้ใช้จะถูกบังคับเปลี่ยนเมื่อเข้าใช้งานครั้งถัดไป)"
        self.password_was_reset = False

    def clean_line_user_id(self):
        return (self.cleaned_data.get('line_user_id') or '').strip() or None

    def save(self, commit=True):
        user = super().save(commit=False)
        user.position_level = self.cleaned_data.get("position_level") or User.PositionLevel.EMPLOYEE
        user.auth_source = User.AuthSource.AD if user.is_ad_auth else User.AuthSource.LOCAL
        password = self.cleaned_data.get("password")
        self.password_was_reset = False
        if password and not user.is_ad_auth:
            if self.creating:
                apply_local_password(user, password, mark_must_change=False)
            else:
                apply_local_password(user, password, mark_must_change=True)
                self.password_was_reset = True
        elif user.is_ad_auth:
            user.must_change_password = False
            if self.creating:
                user.set_unusable_password()
        if commit:
            user.save()
            self.save_m2m()
        return user

    def clean(self):
        cleaned_data = super().clean()
        cleaned_data['notification_channel'] = cleaned_data.get('notification_channel') or self.instance.notification_channel or User.NotificationChannel.TELEGRAM
        contact = cleaned_data.get('line_contact')
        if contact and cleaned_data['notification_channel'] == User.NotificationChannel.LINE:
            cleaned_data['line_user_id'] = contact.line_user_id
        password = cleaned_data.get("password")
        is_ad = cleaned_data.get("is_ad_auth")
        username = cleaned_data.get("username") or (self.instance.username if self.instance else "")

        if (self.creating or (self.instance.pk and not self.instance.has_usable_password())) and not is_ad and not password:
            self.add_error("password", "กรุณากำหนดรหัสผ่านสำหรับบัญชีภายในระบบ")
        elif password and not is_ad:
            target_user = self.instance if self.instance and self.instance.pk else None
            if target_user is not None:
                candidate_user = User(
                    pk=target_user.pk,
                    username=username,
                    first_name=cleaned_data.get("first_name", target_user.first_name) or "",
                    last_name=cleaned_data.get("last_name", target_user.last_name) or "",
                    email=cleaned_data.get("email", target_user.email) or "",
                    password=target_user.password,
                    is_ad_auth=False,
                    auth_source=User.AuthSource.LOCAL,
                )
            else:
                candidate_user = User(
                    username=username,
                    first_name=cleaned_data.get("first_name", "") or "",
                    last_name=cleaned_data.get("last_name", "") or "",
                    email=cleaned_data.get("email", "") or "",
                    is_ad_auth=False,
                    auth_source=User.AuthSource.LOCAL,
                )
            try:
                validate_local_password(
                    password,
                    user=candidate_user,
                    username=username,
                    forbid_current_password=bool(target_user),
                    run_django_validators=True,
                )
            except ValidationError as exc:
                self.add_error("password", exc)
        roles = cleaned_data.get("groups")
        if roles and REQUESTER in set(roles.values_list("name", flat=True)):
            for field_name in ("supervisor", "accounting_manager", "accountant"):
                if field_name == "accountant" and ACCOUNTANT in set(roles.values_list("name", flat=True)) and cleaned_data.get("alternate_payer"):
                    continue
                if not cleaned_data.get(field_name):
                    self.add_error(field_name, "กรุณากำหนดสายอนุมัติสำหรับผู้ขอเบิก")
        if cleaned_data.get('notification_channel') == User.NotificationChannel.LINE and not cleaned_data.get('line_user_id'):
            self.add_error('line_contact', 'กรุณาเลือกบัญชี LINE ที่เพิ่มเพื่อนก่อนบันทึก')
        if cleaned_data.get('notification_channel') != User.NotificationChannel.LINE and cleaned_data.get("telegram_notifications_enabled") and not cleaned_data.get("telegram_user_id"):
            self.add_error("telegram_user_id", "กรุณาระบุ Telegram User ID ก่อนเปิดการแจ้งเตือน")
        return cleaned_data


class ProfileDetailsForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ("first_name", "last_name", "email", "job_title", "telegram_user_id")
        labels = {
            "first_name": "ชื่อ",
            "last_name": "นามสกุล",
            "email": "อีเมล",
            "telegram_user_id": "Telegram User ID",
        }
        widgets = {
            "first_name": forms.TextInput(attrs={"placeholder": "ชื่อ"}),
            "last_name": forms.TextInput(attrs={"placeholder": "นามสกุล"}),
            "email": forms.EmailInput(attrs={"placeholder": "name@example.com"}),
            "telegram_user_id": forms.TextInput(attrs={"placeholder": "กรอกเมื่อทราบ Telegram User ID"}),
        }
