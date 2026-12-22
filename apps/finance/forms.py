from decimal import Decimal

from django import forms
from django.utils import timezone

from apps.core.forms import BaseForm, BaseModelForm
from apps.core.validators import validate_document_file
from apps.events.models import Event

from .models import BudgetRequest, FinancialTransaction, LiquidationItem


class TransactionForm(BaseModelForm):
    project_id = forms.IntegerField(required=False)
    amount = forms.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0.01"))

    class Meta:
        model = FinancialTransaction
        fields = ["title", "transaction_type", "category", "amount", "transaction_date", "notes"]


RECEIPT_EXTENSIONS = (".pdf", ".jpg", ".jpeg", ".png")


class BudgetRequestForm(BaseModelForm):
    amount_requested = forms.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0.01"), label="Amount requested (₱)",
                                          widget=forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}))

    class Meta:
        model = BudgetRequest
        fields = ["title", "event", "amount_requested", "purpose"]
        labels = {"event": "Related event (optional)", "purpose": "Purpose and itemized breakdown"}
        widgets = {
            "title": forms.TextInput(attrs={"class": "form-control"}),
            "event": forms.Select(attrs={"class": "form-select"}),
            "purpose": forms.Textarea(attrs={"class": "form-control", "rows": 5}),
        }

    def __init__(self, *args, organization, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["event"].queryset = Event.objects.filter(organization=organization).exclude(
            status__in=[Event.REJECTED, Event.CANCELLED]
        )
        self.fields["event"].label_from_instance = lambda e: e.title


class LiquidationItemForm(BaseModelForm):
    amount = forms.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0.01"), label="Amount (₱)",
                                widget=forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}))

    class Meta:
        model = LiquidationItem
        fields = ["description", "amount", "spent_on", "receipt"]
        widgets = {
            "description": forms.TextInput(attrs={"class": "form-control"}),
            "spent_on": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "receipt": forms.FileInput(attrs={"class": "form-control", "accept": ",".join(RECEIPT_EXTENSIONS)}),
        }

    def clean_spent_on(self):
        value = self.cleaned_data["spent_on"]
        if value > timezone.localdate():
            raise forms.ValidationError("The date cannot be in the future.")
        return value

    def clean_receipt(self):
        receipt = self.cleaned_data["receipt"]
        if not receipt.name.lower().endswith(RECEIPT_EXTENSIONS):
            raise forms.ValidationError("Upload the receipt as a PDF, JPG or PNG.")
        ok, error = validate_document_file(receipt)
        if not ok:
            raise forms.ValidationError(error)
        return receipt


class BudgetDecisionForm(BaseForm):
    action = forms.ChoiceField(choices=[(a, a) for a in ("approve", "revision", "reject", "close", "return")])
    amount_approved = forms.DecimalField(
        max_digits=12, decimal_places=2, min_value=Decimal("0.01"), required=False, label="Approved amount"
    )
    remarks = forms.CharField(required=False, max_length=2000)
