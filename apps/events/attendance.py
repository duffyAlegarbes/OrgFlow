"""QR check-in: officers display a code, signed-in students scan it and confirm."""
import segno
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from apps.core.audit import audit
from apps.organizations.permissions import org_access
from apps.reports.csv_export import csv_response

from .models import Event, EventAttendance, checkin_token


def _managed_event(request, event_id):
    event = get_object_or_404(Event.objects.select_related("organization"), pk=event_id, status=Event.APPROVED)
    access = org_access(request.user, event.organization)
    if not (access["is_officer"] or access["is_sso"]):
        raise Http404("Event not found")
    return event


def _attendees(event):
    return event.attendance.select_related("user", "user__profile")


def _full_name(user):
    profile = getattr(user, "profile", None)
    return (profile.full_name if profile else "") or user.username


@login_required
def attendance_view(request, event_id):
    event = _managed_event(request, event_id)
    if not event.checkin_code:
        # Conditional update so two officers opening the page at once share one code.
        Event.objects.filter(pk=event.pk, checkin_code__isnull=True).update(checkin_code=checkin_token())
        event.refresh_from_db(fields=["checkin_code"])
    url = request.build_absolute_uri(reverse("events:checkin", args=[event.checkin_code]))
    return render(request, "events/attendance.html", {
        "event": event,
        "checkin_url": url,
        "qr": segno.make(url, error="m").svg_data_uri(scale=8, border=2, light="#fff"),
        "attendees": _attendees(event),
    })


@login_required
def attendance_csv_view(request, event_id):
    event = _managed_event(request, event_id)
    audit(request, "export.attendance", event.title, organization=event.organization)
    return csv_response(
        f"event-{event.pk}-attendance", ["Username", "Full name", "Checked in"],
        ([a.user.username, _full_name(a.user), timezone.localtime(a.checked_in_at).strftime("%Y-%m-%d %H:%M")] for a in _attendees(event)),
    )


@login_required
def checkin_view(request, code):
    event = get_object_or_404(Event.objects.select_related("organization"), checkin_code=code, status=Event.APPROVED)
    already = EventAttendance.objects.filter(event=event, user=request.user).exists()
    if request.method == "POST" and not already:
        if event.checkin_open:
            EventAttendance.objects.get_or_create(event=event, user=request.user)
            messages.success(request, "You're checked in. Enjoy the event!")
        else:
            messages.error(request, "Check-in is not open for this event.")
        return redirect("events:checkin", code=code)
    return render(request, "events/checkin.html", {"event": event, "already": already})
