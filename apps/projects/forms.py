from decimal import Decimal

from django import forms

from apps.core.forms import BaseForm, BaseModelForm

from .models import Project


class ProjectForm(BaseModelForm):
    budget_allocated = forms.DecimalField(
        max_digits=12, decimal_places=2, min_value=Decimal("0"), required=False, initial=Decimal("0")
    )

    class Meta:
        model = Project
        fields = ["title", "description", "status", "date_start", "date_end", "budget_allocated"]

    def clean_budget_allocated(self):
        return self.cleaned_data.get("budget_allocated") or Decimal("0")

    def clean(self):
        data = super().clean()
        start, end = data.get("date_start"), data.get("date_end")
        if start and end and end < start:
            raise forms.ValidationError("The end date cannot be earlier than the start date.")
        return data


class ActivityForm(BaseForm):
    title = forms.CharField(max_length=150)
    assigned_to = forms.IntegerField(required=False)
    due_date = forms.DateField(required=False)
