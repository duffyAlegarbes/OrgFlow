from django.urls import reverse
from django.utils import timezone

from apps.finance.models import FinancialTransaction

from .base import OrgFlowTestCase


class UxTests(OrgFlowTestCase):
    def test_errors_render_as_danger_alerts_on_any_page(self):
        self.login(self.member)
        response = self.client.post(reverse("finance:add", args=[self.org.slug]), {"title": "x"}, follow=True)
        self.assertContains(response, "alert-danger")

    def test_outsider_sees_finance_totals_not_entries(self):
        FinancialTransaction.objects.create(organization=self.org, title="Secret vendor", transaction_type="Expense",
                                            amount=12345.5, transaction_date=timezone.localdate())
        self.login(self.outsider)
        response = self.client.get(reverse("finance:ledger", args=[self.org.slug]))
        self.assertContains(response, "12,345.50")
        self.assertNotContains(response, "Secret vendor")

    def test_outsider_sees_officers_only(self):
        self.login(self.outsider)
        response = self.client.get(reverse("organizations:detail", args=[self.org.slug]))
        self.assertContains(response, "Showing officers only")
        self.assertNotContains(response, "@mem")

    def test_profile_shows_real_roles(self):
        self.login(self.outsider)
        self.assertNotContains(self.client.get(reverse("accounts:profile")), "Student Officer")
        self.login(self.president)
        self.assertContains(self.client.get(reverse("accounts:profile")), "President · CES")

    def test_sso_without_org_lands_on_desk(self):
        self.login(self.sso)
        self.assertRedirects(self.client.get("/"), reverse("accreditation:sso_dashboard"))

    def test_pending_request_shown_and_cancellable(self):
        self.login(self.outsider)
        self.client.post(reverse("organizations:join", args=[self.org.slug]))
        self.assertContains(self.client.get("/"), "pending since")
        self.assertContains(self.client.get(reverse("organizations:detail", args=[self.org.slug])), "Cancel request")
        self.client.post(reverse("organizations:leave", args=[self.org.slug]))
        self.assertFalse(self.org.memberships.filter(user=self.outsider).exists())
