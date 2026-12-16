"""Remind officers of organizations that haven't submitted before the cycle deadline.

Schedule daily (cron / Task Scheduler):  python manage.py send_accreditation_reminders
"""

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.accreditation.models import AccreditationCycle, AccreditationSubmission
from apps.notifications.services import notify_org_officers
from apps.organizations.models import Organization

DONE = ("Submitted", "Under Review", "Approved")


class Command(BaseCommand):
    help = "Notify officers whose organization has not submitted accreditation as the deadline approaches."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, nargs="*", default=[14, 7, 3, 1],
                            help="Send reminders when this many days remain (default: 14 7 3 1).")

    def handle(self, *args, **options):
        cycle = AccreditationCycle.objects.filter(is_active=True, deadline__isnull=False).first()
        if not cycle:
            self.stdout.write("No active cycle with a deadline.")
            return
        days_left = (cycle.deadline - timezone.localdate()).days
        if days_left not in options["days"]:
            self.stdout.write(f"{days_left} day(s) left; no reminder scheduled today.")
            return
        done_ids = set(
            AccreditationSubmission.objects.filter(cycle=cycle, status__in=DONE).values_list("organization_id", flat=True)
        )
        sent = 0
        for org in Organization.objects.filter(status="Active").exclude(id__in=done_ids):
            notify_org_officers(
                org,
                f"Reminder: {org.name}'s accreditation for {cycle.academic_year} is due on "
                f"{cycle.deadline:%B %d, %Y} ({days_left} day(s) left).",
                notification_type="Accreditation",
                link=f"/accreditation/org/{org.slug}/",
            )
            sent += 1
        self.stdout.write(self.style.SUCCESS(f"Reminded {sent} organization(s)."))
