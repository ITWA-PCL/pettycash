from django.core.management.base import BaseCommand, CommandError

from apps.claims.pending_work import responsible_user  # Compatibility for existing callers.


class Command(BaseCommand):
    help = "Send personal pending work to profile emails and optional SMTP overviews; no daily Telegram/LINE messages."

    def add_arguments(self, parser):
        parser.add_argument("--if-due", action="store_true", help="Check the saved Bangkok schedule and today's delivery records.")
        parser.add_argument("--force", action="store_true", help="Check now, ignoring the scheduled time, without resending successful deliveries.")

    def handle(self, *args, **options):
        if options["if_due"] and options["force"]:
            raise CommandError("Use either --if-due or --force, not both.")
        from apps.core.email_digest import run_daily_digest
        result = run_daily_digest(force=not options["if_due"])
        self.stdout.write(f"Daily email digest: {result}")
