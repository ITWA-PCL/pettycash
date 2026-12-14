from django.db import migrations


AUDITOR_ROLE = "ผู้ตรวจสอบ"


def create_auditor_role(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    Group.objects.get_or_create(name=AUDITOR_ROLE)


def remove_auditor_role(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    Group.objects.filter(name=AUDITOR_ROLE).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0018_user_job_title"),
    ]

    operations = [
        migrations.RunPython(create_auditor_role, remove_auditor_role),
    ]
