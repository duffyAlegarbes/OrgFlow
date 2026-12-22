from datetime import timedelta

from django.contrib.auth.models import User
from django.urls import reverse
from django.utils import timezone

from apps.events.models import BlackoutDate, Event
from apps.organizations.models import OrganizationMembership

from .base import OrgFlowTestCase


class EventTests(OrgFlowTestCase):
    def make(self, org=None, status=Event.DRAFT, venue="Gym", days=5, **kw):
        start = timezone.now().replace(minute=0, second=0, microsecond=0) + timedelta(days=days)
        return Event.objects.create(organization=org or self.org, title=kw.pop("title", "Hack Night"), description="d", venue=venue,
                                    start=start, end=start + timedelta(hours=2), status=status, **kw)

    def post(self, name, event, *args, **data):
        return self.client.post(reverse(f"events:{name}", args=[event.pk, *args]), data)

    def test_officer_creates_member_cannot(self):
        start = timezone.localtime() + timedelta(days=3)
        data = {"title": "Expo", "description": "d", "venue": "Hall", "start": start.strftime("%Y-%m-%dT%H:%M"),
                "end": (start + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M"), "expected_attendees": 10, "estimated_budget": 0}
        url = reverse("events:create", args=[self.org.slug])
        self.login(self.member)
        self.client.post(url, data)
        self.assertFalse(Event.objects.exists())
        self.login(self.officer)
        self.client.post(url, {**data, "end": data["start"]})
        self.assertFalse(Event.objects.exists())
        self.client.post(url, data)
        self.assertEqual(Event.objects.get().status, Event.DRAFT)

    def test_full_workflow(self):
        event = self.make()
        self.login(self.officer)
        self.post("submit", event)
        event.refresh_from_db()
        self.assertEqual(event.status, Event.SUBMITTED)
        self.assertTrue(self.sso.notifications.filter(link=reverse("events:detail", args=[event.pk])).exists())
        self.post("decide", event, action="approve")
        event.refresh_from_db()
        self.assertEqual(event.status, Event.SUBMITTED)
        self.login(self.sso)
        self.post("decide", event, action="reject")
        event.refresh_from_db()
        self.assertEqual(event.status, Event.SUBMITTED, "remarks are required to reject")
        self.post("decide", event, action="approve")
        event.refresh_from_db()
        self.assertEqual(event.status, Event.APPROVED)

    def test_endorsement_roles(self):
        event = self.make(status=Event.SUBMITTED)
        adviser = User.objects.create_user("adv", "adv@cit.edu", "x")
        OrganizationMembership.objects.create(user=adviser, organization=self.org, role="Adviser", status="Active")
        self.login(self.officer)
        self.post("endorse", event, "adviser")
        event.refresh_from_db()
        self.assertIsNone(event.adviser_endorsed_at)
        self.login(adviser)
        self.post("endorse", event, "adviser")
        self.other_org.is_student_government = True
        self.other_org.save()
        self.login(self.other_pres)
        self.assertEqual(self.client.get(reverse("events:detail", args=[event.pk])).status_code, 200)
        self.post("endorse", event, "ssg")
        event.refresh_from_db()
        self.assertEqual((event.adviser_endorsed_by, event.ssg_endorsed_by), (adviser, self.other_pres))

    def test_visibility(self):
        draft = self.make()
        private = self.make(status=Event.APPROVED, is_public=False, title="Private retreat")
        public = self.make(status=Event.APPROVED, title="Open forum")
        self.login(self.outsider)
        for event, code in [(draft, 404), (private, 404), (public, 200)]:
            self.assertEqual(self.client.get(reverse("events:detail", args=[event.pk])).status_code, code)
        ics = self.client.get(reverse("events:calendar_ics")).content.decode()
        self.assertIn("Open forum", ics)
        self.assertNotIn("Private retreat", ics)
        listing = self.client.get(reverse("events:org_events", args=[self.org.slug]))
        self.assertNotContains(listing, "Hack Night")

    def test_conflict_warnings(self):
        self.make(org=self.other_org, status=Event.APPROVED, venue="gym", title="Clashing gig")
        event = self.make(status=Event.SUBMITTED)
        BlackoutDate.objects.create(date=timezone.localdate(event.start), reason="Midterms")
        self.login(self.sso)
        response = self.client.get(reverse("events:detail", args=[event.pk]))
        self.assertContains(response, "Clashing gig")
        self.assertContains(response, "Midterms")
        self.assertContains(self.client.get(reverse("events:sso_queue")), "Check")

    def test_calendar_handles_bad_month(self):
        self.login(self.member)
        for month in ["", "abc", "2026-13", "9999-12", "0-0", "2026-02"]:
            self.assertEqual(self.client.get(reverse("events:calendar"), {"month": month}).status_code, 200)

    def test_revision_can_be_edited_and_actions_are_post_only(self):
        event = self.make(status=Event.REVISION)
        self.login(self.officer)
        self.assertEqual(self.client.get(reverse("events:edit", args=[event.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse("events:submit", args=[event.pk])).status_code, 405)
        event.status = Event.APPROVED
        event.save()
        self.assertEqual(self.client.get(reverse("events:edit", args=[event.pk])).status_code, 302)
