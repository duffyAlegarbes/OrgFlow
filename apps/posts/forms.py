from django import forms

from apps.core.forms import BaseForm
from apps.organizations.models import Organization

from .models import PartnershipRequest, Post

_CATEGORY_LABELS = [label for _, label in Organization.CATEGORY_CHOICES] + ["Any Organization"]


class PostForm(BaseForm):
    organization_id = forms.IntegerField(min_value=1)
    title = forms.CharField(max_length=200)
    content = forms.CharField(max_length=10000)
    post_type = forms.ChoiceField(choices=Post.POST_TYPE_CHOICES)
    target_category = forms.CharField(max_length=50, required=False)


class PostEditForm(BaseForm):
    title = forms.CharField(max_length=200)
    content = forms.CharField(max_length=10000)
    target_category = forms.CharField(max_length=50, required=False)
    partnership_status = forms.ChoiceField(choices=PartnershipRequest.STATUS_CHOICES, required=False)


class PartnershipOfferForm(BaseForm):
    organization_id = forms.IntegerField(min_value=1, label="Organization")
    message = forms.CharField(max_length=2000, label="Message")


class CommentForm(BaseForm):
    text = forms.CharField(max_length=1000, label="Comment")
