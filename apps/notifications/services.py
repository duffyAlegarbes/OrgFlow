"""One place to create notifications (in-app + optional email)."""

import logging

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import send_mail

from .models import Notification

logger = logging.getLogger(__name__)


def _wants_email(user):
    prefs = getattr(user, "usersettings", None)
    return bool(user.email) and (prefs is None or prefs.email_notifications)


def notify(user, message, notification_type="General", link="", email=True):
    if user is None:
        return None
    notif = Notification.objects.create(
        recipient=user, message=message, notification_type=notification_type, link=link or ""
    )
    if email and _wants_email(user):
        try:
            send_mail(
                subject=f"[OrgFlow] {notification_type}",
                message=message + (f"\n\nOpen: {settings.SITE_URL.rstrip('/')}{link}" if link else ""),
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[user.email],
                fail_silently=False,
            )
        except Exception:  # email must never break the request
            logger.warning("Notification email to user %s failed", user.pk, exc_info=True)
    return notif


def notify_many(users, message, **kwargs):
    seen = set()
    for user in users:
        if user and user.pk not in seen:
            seen.add(user.pk)
            notify(user, message, **kwargs)


def notify_org_officers(org, message, include_adviser=True, **kwargs):
    roles = ["President", "Officer"] + (["Adviser"] if include_adviser else [])
    users = [m.user for m in org.memberships.filter(status="Active", role__in=roles).select_related("user")]
    notify_many(users, message, **kwargs)


def notify_advisers(org, message, **kwargs):
    notify_many([m.user for m in org.memberships.filter(status="Active", role="Adviser").select_related("user")], message, **kwargs)


def notify_sso(message, **kwargs):
    from apps.organizations.permissions import SSO_GROUP

    User = get_user_model()
    notify_many(User.objects.filter(groups__name=SSO_GROUP, is_active=True), message, **kwargs)


def broadcast(users, message, notification_type="Announcement", link=""):
    """In-app only fan-out for campus-wide messages (no email, single bulk insert)."""
    Notification.objects.bulk_create(
        [Notification(recipient=u, message=message, notification_type=notification_type, link=link) for u in users],
        batch_size=500,
    )
