"""Remind people about their open tasks that are due soon or just became overdue.

Schedule daily (cron / Task Scheduler):  python manage.py send_task_reminders
"""

from collections import defaultdict
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db.models import Exists, OuterRef
from django.utils import timezone

from apps.notifications.services import notify
from apps.organizations.models import OrganizationMembership
from apps.projects.models import ProjectActivity

WHEN = {3: "due in 3 days", 1: "due tomorrow", 0: "due today", -1: "overdue since yesterday"}


class Command(BaseCommand):
    help = "Notify assignees whose open tasks are due in 3 days, tomorrow, today, or were due yesterday."

    def handle(self, *args, **options):
        today = timezone.localdate()
        active = OrganizationMembership.objects.filter(
            user=OuterRef("assigned_to"), organization=OuterRef("project__organization"), status="Active")
        tasks = (
            ProjectActivity.objects.filter(
                Exists(active), status="Pending", due_date__in=[today + timedelta(days=d) for d in WHEN], assigned_to__is_active=True)
            .exclude(project__status="Archived")
            .select_related("assigned_to__usersettings")
            .order_by("due_date", "id")
        )
        by_user = defaultdict(list)
        for task in tasks:
            prefs = getattr(task.assigned_to, "usersettings", None)
            if prefs is None or prefs.task_reminders:
                by_user[task.assigned_to].append(f"'{task.title}' is {WHEN[(task.due_date - today).days]}")
        for user, lines in by_user.items():  # one message per person, however many tasks
            notify(user, "Task reminder: " + "; ".join(lines) + ".", notification_type="Project Task", link="/projects/my-tasks/")
        self.stdout.write(self.style.SUCCESS(f"Reminded {len(by_user)} person(s)."))
