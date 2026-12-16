from django import forms
from django.conf import settings
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User


class RegistrationForm(UserCreationForm):
    full_name = forms.CharField(label="Full name", max_length=150)
    email = forms.EmailField(label="School email", help_text="Used for notifications and password recovery.")
    privacy_consent = forms.BooleanField(
        label="I agree to the Privacy Notice",
        help_text="OrgFlow processes your name, email and organization activity under the Data Privacy Act of 2012 (RA 10173).",
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("full_name", "username", "email")

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        domains = [d.lower() for d in settings.REGISTRATION_EMAIL_DOMAINS]
        if domains and email.rsplit("@", 1)[-1] not in domains:
            raise forms.ValidationError(f"Please use your institutional email ({', '.join('@' + d for d in domains)}).")
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        full_name = self.cleaned_data["full_name"].strip()
        parts = full_name.split(" ", 1)
        user.first_name, user.last_name = parts[0][:150], (parts[1] if len(parts) > 1 else "")[:150]
        if commit:
            user.save()
            profile = getattr(user, "profile", None)
            if profile is not None:
                profile.full_name = full_name
                profile.save(update_fields=["full_name"])
        return user
