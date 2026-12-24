from django import forms

from apps.core.forms import BaseForm, BaseModelForm

from .models import AccreditationCycle, AccreditationRequirement


class AttachDocumentForm(BaseForm):
    requirement_id = forms.IntegerField(min_value=1)
    document_id = forms.IntegerField(min_value=1)


class CycleForm(BaseModelForm):
    class Meta:
        model = AccreditationCycle
        fields = ["title", "academic_year", "start_date", "deadline", "is_active"]


class RequirementForm(BaseForm):
    req_title = forms.CharField(label="Requirement title", max_length=150)
    is_mandatory = forms.BooleanField(required=False)
    document_category = forms.ChoiceField(
        label="Document category", required=False,
        choices=[("", "Any category"), *AccreditationRequirement._meta.get_field("document_category").choices])
