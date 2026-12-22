"""Event proposal workflow: Draft -> Submitted -> Approved / Requires Revision / Rejected.

Adviser and SSG endorsements are optional and only recorded while Submitted.
"""
from datetime import timedelta

from django.db.models import Q
from django.urls import reverse
from django.utils import timezone

from apps.notifications.services import broadcast, notify_many, notify_org_officers, notify_sso
from apps.organizations.models import Organization
from apps.organizations.services import audience

from .models import BlackoutDate, Event


class TransitionError(Exception):
    pass


def _local_dates(event):
    start, end = timezone.localdate(event.start), timezone.localdate(event.end)
    return [start + timedelta(days=i) for i in range((end - start).days + 1)]


def conflicts(event):
    """Warnings (not blockers) for SSO and officers: venue clashes, busy days, blackout dates."""
    active = Event.objects.filter(status__in=[Event.SUBMITTED, Event.APPROVED]).exclude(pk=event.pk)
    overlapping = active.filter(start__lt=event.end, end__gt=event.start).select_related("organization")
    venue = event.venue.strip()
    days = _local_dates(event)
    return {
        "venue": [e for e in overlapping if e.venue.strip().lower() == venue.lower()],
        "same_time": [e for e in overlapping if e.venue.strip().lower() != venue.lower()],
        "blackouts": list(BlackoutDate.objects.filter(date__in=days)),
    }


def has_conflicts(found):
    return any(found.values())


def _link(event):
    return reverse("events:detail", args=[event.pk])


def submit(event, user):
    if event.status not in Event.EDITABLE:
        raise TransitionError("Only drafts or proposals returned for revision can be submitted.")
    if event.start <= timezone.now():
        raise TransitionError("The event must start in the future.")
    event.status = Event.SUBMITTED
    event.adviser_endorsed_by = event.adviser_endorsed_at = None
    event.ssg_endorsed_by = event.ssg_endorsed_at = None
    event.save()
    notify_sso(f"{event.organization.name} submitted an event proposal: {event.title}.",
               notification_type="Event", link=_link(event))
    advisers = [m.user for m in event.organization.memberships.filter(role="Adviser", status="Active").select_related("user")]
    notify_many(advisers, f"Please review {event.organization.name}'s proposal: {event.title}.",
                notification_type="Event", link=_link(event))


def endorse(event, user, as_role):
    if event.status != Event.SUBMITTED:
        raise TransitionError("Only submitted proposals can be endorsed.")
    now = timezone.now()
    if as_role == "adviser":
        event.adviser_endorsed_by, event.adviser_endorsed_at = user, now
    elif as_role == "ssg":
        event.ssg_endorsed_by, event.ssg_endorsed_at = user, now
    else:
        raise TransitionError("Unknown endorsement.")
    event.save()
    notify_sso(f"{event.title} ({event.organization.name}) was endorsed by the {'adviser' if as_role == 'adviser' else 'SSG'}.",
               notification_type="Event", link=_link(event), email=False)


DECISIONS = {"approve": Event.APPROVED, "revision": Event.REVISION, "reject": Event.REJECTED}


def decide(event, reviewer, action, remarks):
    if event.status != Event.SUBMITTED:
        raise TransitionError("Only submitted proposals can be reviewed.")
    if action not in DECISIONS:
        raise TransitionError("Unknown action.")
    remarks = (remarks or "").strip()
    if action in ("revision", "reject") and not remarks:
        raise TransitionError("Remarks are required when returning or rejecting a proposal.")
    event.status, event.reviewed_by, event.remarks = DECISIONS[action], reviewer, remarks
    event.save()
    notify_org_officers(event.organization, f"SSO set your event '{event.title}' to {event.status}." +
                        (f" Remarks: {remarks}" if remarks else ""), notification_type="Event", link=_link(event))
    if event.status == Event.APPROVED and event.is_public:
        officers = event.organization.memberships.filter(status="Active", role__in=["President", "Officer", "Adviser"])
        when = timezone.localtime(event.start)
        broadcast(audience(event.organization).exclude(pk__in=officers.values("user")),
                  f"New event: {event.title} on {when:%b %d}, {event.venue}.", notification_type="Event", link=_link(event))


def cancel(event, user):
    if event.status in (Event.CANCELLED, Event.REJECTED):
        raise TransitionError("This event is already closed.")
    was_approved = event.status == Event.APPROVED
    event.status = Event.CANCELLED
    event.save()
    if was_approved:
        notify_sso(f"{event.organization.name} cancelled an approved event: {event.title}.",
                   notification_type="Event", link=_link(event), email=False)


def student_government():
    return Organization.objects.filter(is_student_government=True, status="Active").first()


def visible_calendar(user, start, end):
    """Approved public events, plus the viewer's own orgs' approved private ones."""
    qs = Event.objects.filter(status=Event.APPROVED, start__lt=end, end__gt=start).select_related("organization")
    my_orgs = user.memberships.filter(status="Active").values("organization")
    return qs.filter(Q(is_public=True) | Q(organization__in=my_orgs))
