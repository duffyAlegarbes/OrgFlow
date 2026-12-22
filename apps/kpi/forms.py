from decimal import Decimal

from django import forms

from apps.core.forms import BaseForm, BaseModelForm
from apps.documents.models import Document

from .models import StudentAgenda

_VALUE = dict(max_digits=10, decimal_places=2, min_value=Decimal("0"))


class KPITargetForm(BaseForm):
    agenda_id = forms.IntegerField(min_value=1)
    metric_name = forms.CharField(max_length=150)
    target_value = forms.DecimalField(label="Target value", **_VALUE)
    achieved_value = forms.DecimalField(label="Achieved value", required=False, **_VALUE)

    def clean_target_value(self):
        value = self.cleaned_data["target_value"]
        if value <= 0:
            raise forms.ValidationError("Must be greater than zero.")
        return value


class KPIProgressForm(BaseForm):
    achieved_value = forms.DecimalField(label="Achieved value", **_VALUE)
    evidence = forms.ModelChoiceField(label="Evidence", queryset=Document.objects.none(), required=False)

    def __init__(self, *args, organization, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["evidence"].queryset = Document.objects.filter(organization=organization)


class AgendaForm(BaseModelForm):
    class Meta:
        model = StudentAgenda
        fields = ["title", "academic_year", "description"]
