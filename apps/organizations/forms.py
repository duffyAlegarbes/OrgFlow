from django import forms

from orgflow_config.forms import BaseModelForm

from .models import Organization


class OrganizationForm(BaseModelForm):
    logo = forms.FileField(required=False)

    class Meta:
        model = Organization
        fields = ["name", "acronym", "category", "contact_email", "description"]

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        if Organization.objects.filter(name__iexact=name).exists():
            raise forms.ValidationError(f"An organization named '{name}' already exists.")
        if not any(ch.isalnum() for ch in name):
            raise forms.ValidationError("The name must contain letters or numbers.")
        return name
