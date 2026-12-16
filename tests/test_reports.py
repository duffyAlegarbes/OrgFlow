from datetime import date

from django.urls import reverse

from apps.accreditation.models import AccreditationSubmission
from apps.finance.models import FinancialTransaction
from apps.kpi.models import KPITarget, StudentAgenda

from .base import OrgFlowTestCase


class ReportsTests(OrgFlowTestCase):
    def setUp(self):
        super().setUp()
        FinancialTransaction.objects.create(organization=self.org, title="=HYPERLINK(\"http://x\")", transaction_type="Income",
                                            amount=500, transaction_date=date(2026, 7, 1))
        AccreditationSubmission.objects.create(organization=self.org, cycle=self.cycle, status="Approved")
        agenda = StudentAgenda.objects.create(title="Wellness", academic_year="2026-2027", description="d")
        KPITarget.objects.create(organization=self.org, agenda=agenda, metric_name="Seminars", target_value=4, achieved_value=2)

    def test_analytics_is_sso_only(self):
        url = reverse("reports:sso_analytics")
        self.login(self.president)
        self.assertRedirects(self.client.get(url), reverse("core:home"))
        self.login(self.sso)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        summary = response.context["summary"]
        self.assertEqual(summary["active_orgs"], 2)
        self.assertEqual(summary["approved"], 1)
        self.assertEqual(summary["approved_pct"], 50)
        self.assertEqual(summary["avg_kpi"], 50)

    def test_org_export_csv(self):
        self.login(self.sso)
        response = self.client.get(reverse("reports:export_orgs"))
        self.assertEqual(response["Content-Type"], "text/csv; charset=utf-8")
        body = response.content.decode("utf-8-sig")
        self.assertIn("Computer Engineers Society,CES", body)
        self.assertIn("Approved", body)
        self.login(self.president)
        self.assertEqual(self.client.get(reverse("reports:export_orgs")).status_code, 302)

    def test_ledger_export_members_only_and_formula_safe(self):
        url = reverse("reports:export_ledger", args=[self.org.slug])
        self.login(self.outsider)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.login(self.member)
        body = self.client.get(url).content.decode("utf-8-sig")
        self.assertIn("'=HYPERLINK", body)

    def test_roster_export_officers_and_sso_only(self):
        url = reverse("reports:export_roster", args=[self.org.slug])
        self.login(self.member)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.login(self.officer)
        self.assertIn("pres", self.client.get(url).content.decode("utf-8-sig"))
        self.login(self.sso)
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_kpi_export(self):
        self.login(self.outsider)
        body = self.client.get(reverse("reports:export_kpi", args=[self.org.slug])).content.decode("utf-8-sig")
        self.assertIn("Wellness,2026-2027,Seminars,4.00,2.00,50", body)
