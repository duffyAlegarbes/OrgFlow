from django import forms

from apps.core.forms import BaseModelForm

from .models import Organization


class OrganizationForm(BaseModelForm):
    logo = forms.FileField(required=False)

    class Meta:
        model = Organization
        fields = ["name", "acronym", "category", "college", "contact_email", "description"]

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        if Organization.objects.filter(name__iexact=name).exists():
            raise forms.ValidationError(f"An organization named '{name}' already exists.")
        lowered = name.lower()
        if any(term in lowered for term in ("student government", "supreme student", "student council")):
            raise forms.ValidationError("Student government bodies are registered by the Student Success Office.")
        if not any(ch.isalnum() for ch in name):
            raise forms.ValidationError("The name must contain letters or numbers.")
        return name

    def clean_acronym(self):
        acronym = self.cleaned_data.get("acronym", "").strip()
        if acronym.upper() in ("SSG", "SSC", "CSG"):
            raise forms.ValidationError("That acronym is reserved for the student government.")
        return acronym
