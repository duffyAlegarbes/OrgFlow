from datetime import timedelta

from django import forms
from django.utils import timezone

from apps.core.forms import BaseForm, BaseModelForm

from .models import Petition

MAX_DAYS = 120


class PetitionForm(BaseModelForm):
    class Meta:
        model = Petition
        fields = ["title", "body", "goal", "closes_on"]
        labels = {"title": "What are you asking for?", "body": "Why it matters and what should change",
                  "goal": "Signature goal", "closes_on": "Last day to sign"}
        widgets = {
            "title": forms.TextInput(attrs={"class": "form-control"}),
            "body": forms.Textarea(attrs={"class": "form-control", "rows": 7, "maxlength": 5000}),
            "goal": forms.NumberInput(attrs={"class": "form-control", "min": 5, "max": 20000}),
            "closes_on": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
        }

    def clean_closes_on(self):
        value, today = self.cleaned_data["closes_on"], timezone.localdate()
        if not today < value <= today + timedelta(days=MAX_DAYS):
            raise forms.ValidationError(f"Choose a date within the next {MAX_DAYS} days.")
        return value


class ReviewForm(BaseForm):
    action = forms.ChoiceField(choices=[(a, a) for a in ("publish", "decline", "answer")])
    response = forms.CharField(label="Reply", required=False, max_length=5000)

    def clean(self):
        data = super().clean()
        if data.get("action") in ("decline", "answer") and not data.get("response"):
            raise forms.ValidationError("Write a reply so students know the reason.")
        return data
