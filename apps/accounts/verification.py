"""Prove that an account's email address belongs to the person using the account."""

import logging
from functools import wraps

from django.conf import settings
from django.contrib import messages
from django.core import signing
from django.core.cache import cache
from django.core.mail import send_mail
from django.shortcuts import redirect
from django.urls import reverse

from .models import Profile

logger = logging.getLogger(__name__)

SALT = "orgflow.email-verification"
MAX_AGE = 3 * 24 * 60 * 60
RESEND_WAIT = 60


def domain_error(email):
    """Message when `email` is outside the allowed school domains, else None."""
    domains = [d.lower() for d in settings.REGISTRATION_EMAIL_DOMAINS]
    if domains and email.rsplit("@", 1)[-1].lower() not in domains:
        return f"Please use your institutional email ({', '.join('@' + d for d in domains)})."
    return None


def is_verified(user):
    profile = getattr(user, "profile", None)
    return bool(profile and profile.email_is_verified)


def make_token(user):
    return signing.dumps({"user": user.pk, "email": user.email.lower()}, salt=SALT)


def send_link(user):
    """Email a confirmation link. Returns False if none was sent (no address, sent a moment ago, or mail failed)."""
    key = f"verify-email:{user.pk}:{user.email.lower()}"
    if not user.email or not cache.add(key, 1, RESEND_WAIT):
        return False
    link = settings.SITE_URL.rstrip("/") + reverse("accounts:verify_email", args=[make_token(user)])
    try:
        send_mail(
            "Confirm your OrgFlow email",
            f"Hi {user.username},\n\nSign in to OrgFlow and confirm this address by opening:\n\n{link}\n\n"
            "The link works for 3 days. If you don't have an OrgFlow account, ignore this email.",
            settings.DEFAULT_FROM_EMAIL, [user.email],
        )
    except Exception:  # a mail outage must not break sign-up or profile edits
        cache.delete(key)
        logger.warning("Verification email to user %s failed", user.pk, exc_info=True)
        return False
    return True


def token_matches(user, token):
    """The link only works for the signed-in account it was made for, and only for its current address."""
    try:
        data = signing.loads(token, salt=SALT, max_age=MAX_AGE)
    except signing.BadSignature:
        return False
    return data == {"user": user.pk, "email": user.email.lower()}


def mark_verified(user):
    Profile.objects.update_or_create(user=user, defaults={"verified_email": user.email.lower()})


def verified_email_required(view_func):
    """Block an action until the email is confirmed. Off unless REQUIRE_VERIFIED_EMAIL is set. Use under login_required."""

    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if settings.REQUIRE_VERIFIED_EMAIL and not is_verified(request.user):
            messages.error(request, "Confirm your school email first. You can send yourself a link from this page.")
            return redirect("accounts:profile")
        return view_func(request, *args, **kwargs)

    return wrapper
