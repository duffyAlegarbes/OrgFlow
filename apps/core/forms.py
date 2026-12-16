"""Shared form helpers."""

from django import forms


class FirstErrorMixin:
    """Lets views flash a single readable validation message."""

    def first_error(self):
        for field, errors in self.errors.items():
            label = self.fields[field].label if field in self.fields else ""
            message = errors[0]
            return f"{label}: {message}" if label and field != "__all__" else message
        return "Please check the form and try again."


class BaseForm(FirstErrorMixin, forms.Form):
    pass


class BaseModelForm(FirstErrorMixin, forms.ModelForm):
    pass
