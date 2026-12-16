from decimal import Decimal

from django.contrib.auth.models import User
from django.db import models
from django.db.models import Q, Sum

from apps.core.models import SoftDeleteModel, SoftDeleteQuerySet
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
