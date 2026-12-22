from django.contrib.auth.models import Group
from django.urls import reverse

from apps.organizations.models import OfficerTerm, Organization
from apps.organizations.permissions import VIEWER_GROUP

from .base import OrgFlowTestCase


class OversightTests(OrgFlowTestCase):
    analytics = "/reports/sso/"
    export = "/reports/sso/organizations.csv"

    def test_administration_reads_analytics_but_gets_no_sso_powers(self):
        self.outsider.groups.add(Group.objects.get(name=VIEWER_GROUP))
        self.login(self.outsider)
        self.assertContains(self.client.get(self.analytics), "Combined balance")
        self.assertIn("Balance", self.client.get(self.export).content.decode())
        for url in (reverse("accreditation:sso_dashboard"), reverse("finance:sso_budgets")):
            self.assertRedirects(self.client.get(url), reverse("core:home"))
        self.assertEqual(self.client.get(reverse("reports:export_ledger", args=[self.org.slug])).status_code, 403)

    def test_student_government_sees_analytics_without_finance(self):
        self.login(self.other_pres)
        self.assertRedirects(self.client.get(self.analytics), reverse("core:home"))
        Organization.objects.filter(pk=self.other_org.pk).update(is_student_government=True)
        page = self.client.get(self.analytics)
        self.assertEqual(page.status_code, 200)
        self.assertNotContains(page, "alance")
        self.assertNotContains(page, reverse("accreditation:sso_dashboard"))
        self.assertNotIn("Balance", self.client.get(self.export).content.decode())


class HandoverTests(OrgFlowTestCase):
    def hand_over(self, user, to, **data):
        self.login(user)
        membership = self.org.memberships.get(user=to)
        return self.client.post(reverse("organizations:manage_members", args=[self.org.slug]),
                                {"action": "hand_over", "membership_id": membership.pk, **data})

    def role(self, user):
        return self.org.memberships.get(user=user).role

    def test_president_hands_over(self):
        self.hand_over(self.president, self.member)
        self.assertEqual([self.role(u) for u in (self.member, self.president, self.officer)], ["President", "Member", "Officer"])
        self.assertTrue(OfficerTerm.objects.filter(user=self.member, role="President", ended_at__isnull=True).exists())
        self.assertTrue(self.member.notifications.exists())

    def test_can_retire_other_officers(self):
        self.hand_over(self.president, self.member, retire_officers="on")
        self.assertEqual(self.role(self.officer), "Member")
        self.assertTrue(self.officer.notifications.exists())

    def test_refused_for_non_presidents_self_and_inactive(self):
        self.hand_over(self.officer, self.member)
        self.hand_over(self.president, self.president)
        self.org.memberships.filter(user=self.member).update(status="Pending")
        self.hand_over(self.president, self.member)
        self.assertEqual([self.role(u) for u in (self.president, self.officer, self.member)], ["President", "Officer", "Member"])
