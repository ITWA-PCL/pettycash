import re

from django import forms
from django.core.validators import validate_email

from .models import SystemSettings


def recipient_addresses(value):
    addresses = []
    for entry in re.split(r'[,;\r\n]+', value or ''):
        entry = entry.strip().lower()
        if not entry:
            continue
        validate_email(entry)
        if entry not in addresses:
            addresses.append(entry)
    if len(addresses) > 50:
        raise forms.ValidationError('กำหนดผู้รับได้ไม่เกิน 50 อีเมล')
    return addresses


class EmailSettingsForm(forms.ModelForm):
    smtp_password = forms.CharField(required=False, strip=False,
        label='SMTP Password / App Password', widget=forms.PasswordInput(render_value=False,
        attrs={'autocomplete': 'new-password', 'placeholder': 'เว้นว่างหากไม่เปลี่ยนรหัสผ่าน'}))

    class Meta:
        model = SystemSettings
        fields = ('email_digest_enabled', 'email_digest_personal_enabled', 'daily_reminder_time', 'email_digest_recipients',
                  'smtp_from_name', 'smtp_from_email', 'smtp_host', 'smtp_port',
                  'smtp_security', 'smtp_username', 'smtp_password')
        labels = {
            'email_digest_enabled': 'เปิดส่งสรุปงานค้างประจำวันทางอีเมล',
            'daily_reminder_time': 'เวลาส่งรายวัน (เวลาไทย UTC+7)',
            'email_digest_personal_enabled': 'ส่งงานค้างรายบุคคลตามอีเมลในโปรไฟล์',
            'email_digest_recipients': 'ผู้รับสรุปรวมเพิ่มเติม (ไม่บังคับ)',
            'smtp_from_name': 'ชื่อผู้ส่ง', 'smtp_from_email': 'อีเมลผู้ส่ง (From Address)',
            'smtp_host': 'SMTP Host', 'smtp_port': 'Port', 'smtp_security': 'การเข้ารหัส',
            'smtp_username': 'SMTP Username / บัญชีส่งเมล',
        }
        widgets = {
            'daily_reminder_time': forms.TimeInput(format='%H:%M', attrs={'type': 'time'}),
            'email_digest_recipients': forms.Textarea(attrs={'rows': 3, 'placeholder': 'name@company.com, accounting@company.com'}),
            'smtp_host': forms.TextInput(attrs={'placeholder': 'เช่น smtp.gmail.com', 'autocomplete': 'off'}),
            'smtp_username': forms.TextInput(attrs={'autocomplete': 'off'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.saved_password = self.instance.smtp_password or ''

    def clean_smtp_password(self):
        return self.cleaned_data.get('smtp_password') or self.saved_password

    def clean_smtp_host(self):
        value = self.cleaned_data['smtp_host'].strip()
        if value and (re.search(r'[\s/\\:@]', value) or value.startswith('.')):
            raise forms.ValidationError('กรอกชื่อ Host หรือ IP เท่านั้น ไม่ต้องใส่ smtp:// หรือ Port')
        return value

    def clean_email_digest_recipients(self):
        return ', '.join(recipient_addresses(self.cleaned_data['email_digest_recipients']))

    def clean(self):
        data = super().clean()
        for name in ('smtp_from_name', 'smtp_username'):
            if any(char in data.get(name, '') for char in '\r\n'):
                self.add_error(name, 'ข้อมูลต้องอยู่ในบรรทัดเดียว')
        if data.get('email_digest_enabled'):
            for name in ('smtp_host', 'smtp_from_email'):
                if not data.get(name) and name not in self.errors:
                    self.add_error(name, 'กรุณากรอกข้อมูลนี้ก่อนเปิดใช้งาน')
            if not data.get('email_digest_personal_enabled') and not data.get('email_digest_recipients') and 'email_digest_recipients' not in self.errors:
                self.add_error('email_digest_recipients', 'กรุณาระบุผู้รับสรุปรวม หรือเปิดส่งงานค้างรายบุคคล')
            if data.get('smtp_username') and not data.get('smtp_password'):
                self.add_error('smtp_password', 'กรุณากรอกรหัสผ่านสำหรับบัญชี SMTP')
        return data
