from decimal import Decimal

from django import forms

from apps.core.forms import BaseModelForm

from .models import FinancialTransaction


class TransactionForm(BaseModelForm):
    project_id = forms.IntegerField(required=False)
    amount = forms.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0.01"))

    class Meta:
        model = FinancialTransaction
        fields = ["title", "transaction_type", "category", "amount", "transaction_date", "notes"]
