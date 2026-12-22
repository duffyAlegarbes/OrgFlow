from datetime import timedelta
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone

from apps.finance.models import BudgetRequest, LiquidationItem
from apps.organizations.models import OrganizationMembership

from .base import OrgFlowTestCase, pdf_upload


class BudgetTests(OrgFlowTestCase):
    def make(self, status=BudgetRequest.SUBMITTED, **kw):
        return BudgetRequest.objects.create(organization=self.org, title="Expo fund", purpose="p", amount_requested=1000,
                                            created_by=self.officer, status=status, **kw)

    def post(self, name, obj, **data):
        return self.client.post(reverse(f"finance:{name}", args=[obj.pk]), data)

    def item(self, budget, receipt=None, **kw):
        return self.post("item_add", budget, description="Tarpaulin", amount="250.50", spent_on=kw.get("spent_on", timezone.localdate()),
                         receipt=receipt or pdf_upload("r.pdf"))

    def test_full_cycle(self):
        self.login(self.officer)
        self.client.post(reverse("finance:budget_create", args=[self.org.slug]), {"title": "Expo", "purpose": "p", "amount_requested": "1000"})
        budget = BudgetRequest.objects.get()
        self.post("budget_decide", budget, action="approve")
        budget.refresh_from_db()
        self.assertEqual(budget.status, BudgetRequest.SUBMITTED, "officers cannot approve their own request")
        self.login(self.sso)
        self.post("budget_decide", budget, action="approve", amount_approved="800")
        budget.refresh_from_db()
        self.assertEqual((budget.status, budget.amount_approved), (BudgetRequest.APPROVED, Decimal("800")))
        self.login(self.officer)
        self.post("liquidate", budget)
        budget.refresh_from_db()
        self.assertEqual(budget.status, BudgetRequest.APPROVED, "needs at least one receipt")
        self.item(budget)
        self.post("liquidate", budget)
        self.item(budget)
        self.assertEqual(budget.items.count(), 1, "locked after submission")
        self.login(self.sso)
        self.assertContains(self.client.get(reverse("finance:budget_detail", args=[budget.pk])), "₱549.50")
        self.post("budget_decide", budget, action="return")
        budget.refresh_from_db()
        self.assertEqual(budget.status, BudgetRequest.LIQUIDATING, "remarks required")
        self.post("budget_decide", budget, action="close")
        budget.refresh_from_db()
        self.assertEqual(budget.status, BudgetRequest.CLOSED)

    def test_receipts_are_private(self):
        budget = self.make(BudgetRequest.APPROVED, amount_approved=1000)
        self.login(self.officer)
        self.item(budget)
        item = LiquidationItem.objects.get()
        url = reverse("finance:receipt", args=[item.pk])
        for user, code in [(self.officer, 200), (self.sso, 200), (self.member, 404), (self.outsider, 404), (self.other_pres, 404)]:
            self.login(user)
            self.assertEqual(self.client.get(url).status_code, code, user.username)
            self.assertEqual(self.client.get(reverse("finance:budget_detail", args=[budget.pk])).status_code, code)
        self.assertEqual(self.client.get(f"/media/{item.receipt.name}").status_code, 404)

    def test_bad_items_rejected(self):
        budget = self.make(BudgetRequest.APPROVED, amount_approved=1000)
        self.login(self.officer)
        self.item(budget, receipt=SimpleUploadedFile("r.pdf", b"<script>alert(1)</script>"))
        self.item(budget, receipt=SimpleUploadedFile("r.txt", b"plain"))
        self.item(budget, spent_on=timezone.localdate() + timedelta(days=2))
        self.assertFalse(LiquidationItem.objects.exists())

    def test_revision_then_resubmit(self):
        budget = self.make()
        self.login(self.sso)
        self.post("budget_decide", budget, action="revision", remarks="Itemize food")
        self.login(self.officer)
        self.client.post(reverse("finance:budget_edit", args=[budget.pk]), {"title": "Expo v2", "purpose": "items", "amount_requested": "900"})
        budget.refresh_from_db()
        self.assertEqual((budget.status, budget.title), (BudgetRequest.SUBMITTED, "Expo v2"))

    def test_sso_officer_cannot_approve_own_org(self):
        OrganizationMembership.objects.create(user=self.sso, organization=self.org, role="Officer", status="Active")
        budget = self.make()
        self.login(self.sso)
        self.post("budget_decide", budget, action="approve")
        budget.refresh_from_db()
        self.assertEqual(budget.status, BudgetRequest.SUBMITTED)
