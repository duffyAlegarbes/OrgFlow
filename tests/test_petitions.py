from datetime import timedelta

from django.urls import reverse
from django.utils import timezone

from apps.organizations.models import Organization
from apps.petitions.models import Petition

from .base import OrgFlowTestCase


class PetitionTests(OrgFlowTestCase):
    def make(self, status=Petition.OPEN, **kw):
        kw.setdefault("closes_on", timezone.localdate() + timedelta(days=10))
        return Petition.objects.create(title="Longer library hours", body="Please", status=status, created_by=self.member, **kw)

    def post(self, name, petition, **data):
        return self.client.post(reverse(f"petitions:{name}", args=[petition.pk]), data)

    def make_ssg(self):
        Organization.objects.filter(pk=self.other_org.pk).update(is_student_government=True)

    def test_submit_is_private_until_published(self):
        self.login(self.member)
        data = {"title": "T", "body": "B", "goal": 10, "closes_on": timezone.localdate() + timedelta(days=5)}
        self.client.post(reverse("petitions:create"), data)
        petition = Petition.objects.get()
        self.assertEqual((petition.status, petition.created_by), (Petition.PENDING, self.member))
        self.assertTrue(self.sso.notifications.filter(notification_type="Petition").exists())
        url = reverse("petitions:detail", args=[petition.pk])
        self.login(self.outsider)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.post("sign", petition).status_code, 404)
        self.login(self.sso)
        self.post("review", petition, action="publish")
        self.login(self.outsider)
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_date_and_active_limits(self):
        self.login(self.member)
        url = reverse("petitions:create")
        base = {"title": "T", "body": "B", "goal": 10}
        for days in (0, 121):
            self.client.post(url, {**base, "closes_on": timezone.localdate() + timedelta(days=days)})
        self.assertFalse(Petition.objects.exists())
        for _ in range(3):
            self.client.post(url, {**base, "closes_on": timezone.localdate() + timedelta(days=5)})
        self.assertEqual(Petition.objects.count(), 2)

    def test_sign_once_withdraw_and_goal_notice_once(self):
        petition = self.make(goal=1)
        self.login(self.outsider)
        for _ in range(2):
            self.post("sign", petition)
        self.assertEqual(petition.signatures.count(), 1)
        self.post("sign", petition, action="withdraw")
        self.assertEqual(petition.signatures.count(), 0)
        self.post("sign", petition)
        self.assertEqual(self.sso.notifications.filter(message__contains="reached").count(), 1)

    def test_no_signing_after_close_or_answer(self):
        self.login(self.outsider)
        for petition in (self.make(closes_on=timezone.localdate() - timedelta(days=1)), self.make(status=Petition.ANSWERED)):
            self.post("sign", petition)
            self.assertFalse(petition.signatures.exists())

    def test_only_reviewers_review_and_see_signers(self):
        petition = self.make()
        csv = reverse("petitions:csv", args=[petition.pk])
        for user in (self.member, self.president, self.other_pres):
            self.login(user)
            self.assertEqual(self.post("review", petition, action="answer", response="x").status_code, 403)
            self.assertEqual(self.client.get(csv).status_code, 403)
        self.make_ssg()
        self.assertEqual(self.client.get(csv).status_code, 200)
        self.post("sign", petition)
        self.login(self.outsider)
        self.post("sign", petition)
        self.assertNotContains(self.client.get(reverse("petitions:detail", args=[petition.pk])), "other_pres")
        self.login(self.other_pres)
        self.post("review", petition, action="answer")
        petition.refresh_from_db()
        self.assertEqual(petition.status, Petition.OPEN)
        self.post("review", petition, action="answer", response="Approved from June.")
        petition.refresh_from_db()
        self.assertEqual(petition.status, Petition.ANSWERED)
        for user in (self.member, self.outsider):
            self.assertTrue(user.notifications.filter(notification_type="Petition").exists())
        self.post("review", petition, action="decline", response="x")
        petition.refresh_from_db()
        self.assertEqual(petition.status, Petition.ANSWERED)

    def test_reviewer_cannot_review_own(self):
        self.make_ssg()
        petition = self.make(status=Petition.PENDING)
        Petition.objects.update(created_by=self.other_pres)
        self.login(self.other_pres)
        self.assertEqual(self.post("review", petition, action="publish").status_code, 403)
