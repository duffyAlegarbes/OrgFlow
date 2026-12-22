from datetime import timedelta

from django.urls import reverse
from django.utils import timezone

from apps.events.models import Event

from .base import OrgFlowTestCase


class AttendanceTests(OrgFlowTestCase):
    def make(self, start_in_minutes=-10, status=Event.APPROVED):
        start = timezone.now() + timedelta(minutes=start_in_minutes)
        return Event.objects.create(organization=self.org, title="Assembly", description="d", venue="Gym", start=start,
                                    end=start + timedelta(hours=1), status=status)

    def code(self, event):
        self.login(self.officer)
        response = self.client.get(reverse("events:attendance", args=[event.pk]))
        self.assertContains(response, "data:image/svg+xml")
        event.refresh_from_db()
        return reverse("events:checkin", args=[event.checkin_code])

    def test_scan_and_check_in_once(self):
        event = self.make()
        url = self.code(event)
        self.client.logout()
        self.assertIn("next=", self.client.get(url).url)
        self.login(self.outsider)
        self.client.get(url)
        self.assertEqual(event.attendance.count(), 0, "opening the link must not check in")
        self.client.post(url)
        self.client.post(url)
        self.assertEqual(event.attendance.count(), 1)
        self.login(self.officer)
        self.assertContains(self.client.get(reverse("events:attendance_csv", args=[event.pk])), "outsider")

    def test_closed_window(self):
        for minutes in (120, -300):
            event = self.make(minutes)
            url = self.code(event)
            self.login(self.member)
            self.client.post(url)
            self.assertFalse(event.attendance.exists())

    def test_list_is_for_officers_and_sso(self):
        event = self.make()
        for user, code in [(self.member, 404), (self.other_pres, 404), (self.sso, 200)]:
            self.login(user)
            self.assertEqual(self.client.get(reverse("events:attendance", args=[event.pk])).status_code, code)

    def test_cancelled_event_stops_accepting(self):
        event = self.make()
        url = self.code(event)
        event.status = Event.CANCELLED
        event.save()
        self.assertEqual(self.client.post(url).status_code, 404)
