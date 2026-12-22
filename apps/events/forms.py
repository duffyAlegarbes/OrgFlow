from django import forms
from django.utils import timezone

from apps.core.forms import BaseForm, BaseModelForm

from .models import BlackoutDate, Event

_DT = {"type": "datetime-local", "class": "form-control"}


class EventForm(BaseModelForm):
    class Meta:
        model = Event
        fields = ["title", "description", "venue", "start", "end", "expected_attendees", "estimated_budget", "is_public"]
        widgets = {
            "title": forms.TextInput(attrs={"class": "form-control", "maxlength": 200}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 4}),
            "venue": forms.TextInput(attrs={"class": "form-control", "placeholder": "e.g. CIT-U Gymnasium"}),
            "start": forms.DateTimeInput(attrs=_DT, format="%Y-%m-%dT%H:%M"),
            "end": forms.DateTimeInput(attrs=_DT, format="%Y-%m-%dT%H:%M"),
            "expected_attendees": forms.NumberInput(attrs={"class": "form-control", "min": 0}),
            "estimated_budget": forms.NumberInput(attrs={"class": "form-control", "min": 0, "step": "0.01"}),
            "is_public": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }
        labels = {"is_public": "Show on the campus calendar once approved", "estimated_budget": "Estimated budget (₱)"}

    def clean_estimated_budget(self):
        value = self.cleaned_data["estimated_budget"]
        if value < 0:
            raise forms.ValidationError("Budget cannot be negative.")
        return value

    def clean(self):
        data = super().clean()
        start, end = data.get("start"), data.get("end")
        if start and end:
            if end <= start:
                raise forms.ValidationError("The event must end after it starts.")
            if (end - start).days > 14:
                raise forms.ValidationError("Events can last at most 14 days.")
            if start <= timezone.now() and not (self.instance.pk and self.instance.start == start):
                raise forms.ValidationError("The event must start in the future.")
        return data


class BlackoutForm(BaseModelForm):
    class Meta:
        model = BlackoutDate
        fields = ["date", "reason"]
        widgets = {
            "date": forms.DateInput(attrs={"type": "date", "class": "form-control"}),
            "reason": forms.TextInput(attrs={"class": "form-control", "placeholder": "e.g. Midterm examinations"}),
        }


class DecisionForm(BaseForm):
    action = forms.ChoiceField(choices=[("approve", "Approve"), ("revision", "Return for revision"), ("reject", "Reject")])
    remarks = forms.CharField(required=False, max_length=2000)
