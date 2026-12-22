from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone

from apps.events.services import student_government
from apps.notifications.services import broadcast, notify, notify_org_officers, notify_sso
from apps.organizations.permissions import get_membership, is_officer, is_sso

from .models import Petition, Signature

MAX_ACTIVE_PER_STUDENT = 2

# action -> (statuses it applies to, resulting status)
REVIEWS = {
    "publish": ((Petition.PENDING,), Petition.OPEN),
    "decline": ((Petition.PENDING,), Petition.DECLINED),
    "answer": ((Petition.OPEN,), Petition.ANSWERED),
}


def is_reviewer(user):
    """SSO staff and officers of the verified student government."""
    if is_sso(user):
        return True
    ssg = student_government()
    return bool(ssg and is_officer(get_membership(user, ssg)))


def _link(petition):
    return reverse("petitions:detail", args=[petition.pk])


def _notify_reviewers(petition, message):
    kwargs = {"notification_type": "Petition", "link": _link(petition)}
    notify_sso(message, **kwargs)
    ssg = student_government()
    if ssg:
        notify_org_officers(ssg, message, include_adviser=False, **kwargs)


def can_create(user):
    active = user.petitions.filter(status=Petition.PENDING).count()
    active += user.petitions.filter(status=Petition.OPEN, closes_on__gte=timezone.localdate()).count()
    return active < MAX_ACTIVE_PER_STUDENT


def submit(petition, user):
    petition.created_by = user
    petition.save()
    _notify_reviewers(petition, f"New petition to review: {petition.title}")


def review(petition, user, action, response):
    """Apply a reviewer's decision; returns False if it no longer applies."""
    applies_to, result = REVIEWS[action]
    changes = {"status": result, "reviewed_by": user}
    if action != "publish":
        changes.update(response=response, responded_at=timezone.now())
    # Conditional update: two reviewers acting at once can't both win.
    if not Petition.objects.filter(pk=petition.pk, status__in=applies_to).update(**changes):
        return False
    petition.refresh_from_db()
    if petition.created_by:
        verb = {"publish": "is now open for signatures", "decline": "was declined", "answer": "received an official answer"}[action]
        notify(petition.created_by, f"Your petition '{petition.title}' {verb}.", notification_type="Petition", link=_link(petition))
    if action == "answer":
        signers = User.objects.filter(is_active=True, pk__in=petition.signatures.values("user")).exclude(pk=petition.created_by_id)
        broadcast(signers, f"A petition you signed was answered: {petition.title}", notification_type="Petition", link=_link(petition))
    return True


def sign(petition, user):
    """Add a signature; returns False when already signed. Tells reviewers once, when the goal is reached."""
    try:
        with transaction.atomic():
            Signature.objects.create(petition=petition, user=user)
    except IntegrityError:
        return False
    if petition.goal_reached_at is None and petition.signatures.count() >= petition.goal:
        first = Petition.objects.filter(pk=petition.pk, goal_reached_at__isnull=True).update(goal_reached_at=timezone.now())
        if first:
            _notify_reviewers(petition, f"Petition reached {petition.goal} signatures: {petition.title}")
    return True
