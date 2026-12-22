from django import forms
from django.utils import timezone

from apps.core.forms import BaseForm, BaseModelForm

from .models import Question, Survey


class SurveyForm(BaseModelForm):
    class Meta:
        model = Survey
        fields = ["title", "description", "audience", "closes_on", "is_anonymous"]
        labels = {"closes_on": "Last day to answer (optional)", "is_anonymous": "Anonymous: don't store names with the answers"}
        widgets = {
            "title": forms.TextInput(attrs={"class": "form-control"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "audience": forms.Select(attrs={"class": "form-select"}),
            "closes_on": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "is_anonymous": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def clean_closes_on(self):
        value = self.cleaned_data["closes_on"]
        if value and value < timezone.localdate():
            raise forms.ValidationError("Choose today or a later date.")
        return value


class QuestionForm(BaseModelForm):
    class Meta:
        model = Question
        fields = ["text", "kind", "options", "is_required"]
        labels = {"text": "Question", "kind": "Type", "options": "Options, one per line (for Pick one)", "is_required": "Required"}
        widgets = {
            "text": forms.TextInput(attrs={"class": "form-control"}),
            "kind": forms.Select(attrs={"class": "form-select"}),
            "options": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "is_required": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def clean(self):
        data = super().clean()
        if data.get("kind") == Question.CHOICE:
            count = len(Question(kind=Question.CHOICE, options=data.get("options") or "").choices)
            if not 2 <= count <= 12:
                raise forms.ValidationError("Give between 2 and 12 different options.")
        return data


class AnswerForm(BaseForm):
    """Built from a survey's questions; field names are q<question id>."""

    def __init__(self, *args, questions, **kwargs):
        super().__init__(*args, **kwargs)
        for q in questions:
            if q.kind == Question.TEXT:
                widget = forms.Textarea(attrs={"class": "form-control", "rows": 3})
                field = forms.CharField(max_length=2000, required=q.is_required, widget=widget)
            else:
                field = forms.ChoiceField(choices=[(c, c) for c in q.choices], required=q.is_required, widget=forms.RadioSelect)
            field.label = q.text
            self.fields[f"q{q.pk}"] = field
