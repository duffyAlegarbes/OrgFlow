from decimal import Decimal

from django.contrib.auth.models import User
from django.db import models
from django.db.models import Q, Sum

from apps.core.models import AdviserEndorsable, SoftDeleteModel, SoftDeleteQuerySet
from apps.core.validators import receipt_upload_to
from apps.events.models import Event
from apps.organizations.models import Organization
from apps.projects.models import Project


class TransactionQuerySet(SoftDeleteQuerySet):
    def totals(self):
        """(income, expenses, balance) in one query."""
        zero = Decimal("0.00")
        agg = self.aggregate(
            income=Sum("amount", filter=Q(transaction_type="Income")),
            expenses=Sum("amount", filter=Q(transaction_type="Expense")),
        )
        income, expenses = agg["income"] or zero, agg["expenses"] or zero
        return income, expenses, income - expenses


class TransactionManager(models.Manager.from_queryset(TransactionQuerySet)):
    def get_queryset(self):
        return super().get_queryset().filter(deleted_at__isnull=True)


class FinancialTransaction(SoftDeleteModel):
    TYPE_CHOICES = [
        ('Income', 'Income / Fund Allocation'),
        ('Expense', 'Expense'),
    ]

    CATEGORY_CHOICES = [
        ('Dues', 'Membership Dues & Fees'),
        ('Allocation', 'University / Grant Allocation'),
        ('Sponsorship', 'Sponsorship & Fundraising'),
        ('Event', 'Event & Logistics'),
        ('Supplies', 'Office & Publication Supplies'),
        ('Food', 'Food & Refreshments'),
        ('Other', 'Other'),
    ]

    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name='transactions')
    project = models.ForeignKey(Project, on_delete=models.SET_NULL, null=True, blank=True, related_name='transactions')
    transaction_type = models.CharField(max_length=10, choices=TYPE_CHOICES, default='Expense')
    category = models.CharField(max_length=30, choices=CATEGORY_CHOICES, default='Other')
    title = models.CharField(max_length=200)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    transaction_date = models.DateField()
    notes = models.TextField(blank=True)
    recorded_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='recorded_transactions')
    created_at = models.DateTimeField(auto_now_add=True)

    objects = TransactionManager()
    all_objects = models.Manager.from_queryset(TransactionQuerySet)()

    class Meta:
        ordering = ['-transaction_date', '-created_at']
        indexes = [models.Index(fields=['organization', 'transaction_type'])]

    def __str__(self):
        return f"[{self.transaction_type}] {self.title} - ₱{self.amount}"


class BudgetRequest(AdviserEndorsable):
    """Submitted -> Approved -> Liquidating -> Closed, with returns for revision on both legs."""

    SUBMITTED, REVISION, REJECTED, APPROVED, LIQUIDATING, CLOSED = (
        "Submitted", "Requires Revision", "Rejected", "Approved", "Liquidation Submitted", "Closed",
    )
    STATUS_CHOICES = [(s, s) for s in (SUBMITTED, REVISION, REJECTED, APPROVED, LIQUIDATING, CLOSED)]

    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="budget_requests")
    event = models.ForeignKey(Event, on_delete=models.SET_NULL, null=True, blank=True, related_name="budget_requests")
    title = models.CharField(max_length=200)
    purpose = models.TextField()
    amount_requested = models.DecimalField(max_digits=12, decimal_places=2)
    amount_approved = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    status = models.CharField(max_length=25, choices=STATUS_CHOICES, default=SUBMITTED)
    remarks = models.TextField(blank=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="+")
    reviewed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "created_at"])]

    def __str__(self):
        return f"{self.title} ({self.organization})"

    def spent(self):
        return self.items.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")


class LiquidationItem(models.Model):
    budget = models.ForeignKey(BudgetRequest, on_delete=models.CASCADE, related_name="items")
    description = models.CharField(max_length=200)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    spent_on = models.DateField()
    receipt = models.FileField(upload_to=receipt_upload_to)
    added_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="+")

    class Meta:
        ordering = ["spent_on", "id"]

    def __str__(self):
        return f"{self.description}: ₱{self.amount}"
