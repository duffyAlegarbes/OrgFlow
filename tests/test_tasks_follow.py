from datetime import timedelta

from django.urls import reverse
from django.utils import timezone

from apps.events.models import Event
from apps.organizations.models import OrganizationFollow
from apps.projects.models import Project, ProjectActivity

from .base import OrgFlowTestCase


class MyTasksTests(OrgFlowTestCase):
    def setUp(self):
        super().setUp()
        self.project = Project.objects.create(organization=self.org, title="Fair", description="d", status="Ongoing")
        self.task = ProjectActivity.objects.create(project=self.project, title="Book sound system", assigned_to=self.member,
                                                   due_date=timezone.localdate() - timedelta(days=1))

    def test_lists_only_my_tasks_and_flags_overdue(self):
        self.login(self.member)
        response = self.client.get(reverse("projects:my_tasks"))
        self.assertContains(response, "Book sound system")
        self.assertContains(response, "Overdue")
        self.assertContains(self.client.get("/"), "(1 open)")
        self.login(self.officer)
        self.assertNotContains(self.client.get(reverse("projects:my_tasks")), "Book sound system")

    def test_toggle_returns_to_task_list_and_rejects_external_next(self):
        self.login(self.member)
        url = reverse("projects:activity_toggle", args=[self.task.pk])
        self.assertRedirects(self.client.post(url, {"next": reverse("projects:my_tasks")}), reverse("projects:my_tasks"))
        self.assertRedirects(self.client.post(url, {"next": "https://evil.example/"}), reverse("projects:detail", args=[self.project.pk]))

    def test_former_member_no_longer_sees_task(self):
        self.org.memberships.filter(user=self.member).delete()
        self.login(self.member)
        self.assertNotContains(self.client.get(reverse("projects:my_tasks")), "Book sound system")

    def test_due_date_saved(self):
        self.login(self.officer)
        self.client.post(reverse("projects:activity_add", args=[self.project.pk]), {"title": "Posters", "due_date": "2027-01-15"})
        self.assertEqual(str(ProjectActivity.objects.get(title="Posters").due_date), "2027-01-15")


class FollowTests(OrgFlowTestCase):
    def test_toggle_and_pending_org_blocked(self):
        self.login(self.outsider)
        url = reverse("organizations:follow", args=[self.org.slug])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertContains(self.client.post(url, follow=True), "Unfollow")
        self.client.post(url)
        self.assertFalse(OrganizationFollow.objects.exists())
        self.org.status = "Pending"
        self.org.save()
        self.assertEqual(self.client.post(url).status_code, 404)

    def test_followers_get_announcements_and_events_once(self):
        for user in (self.outsider, self.member):
            OrganizationFollow.objects.create(user=user, organization=self.org)
        self.login(self.president)
        self.client.post(reverse("posts:create"), {"organization_id": self.org.pk, "title": "Hello", "content": "c", "post_type": "Announcement"})
        for user in (self.outsider, self.member):
            self.assertEqual(user.notifications.filter(message__contains="Hello").count(), 1)
        start = timezone.now() + timedelta(days=3)
        event = Event.objects.create(organization=self.org, title="Expo", description="d", venue="Gym", start=start,
                                     end=start + timedelta(hours=1), status=Event.SUBMITTED)
        self.login(self.sso)
        self.client.post(reverse("events:decide", args=[event.pk]), {"action": "approve"})
        self.assertEqual(self.outsider.notifications.filter(message__contains="Expo").count(), 1)
        self.assertEqual(self.officer.notifications.filter(message__contains="Expo").count(), 1)
