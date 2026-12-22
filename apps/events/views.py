import calendar
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.core.audit import audit
from apps.organizations.models import Organization, OrganizationMembership
from apps.organizations.permissions import org_access, sso_required

from . import services
from .forms import BlackoutForm, DecisionForm, EventForm
from .models import BlackoutDate, Event


def _month_from(request):
    today = timezone.localdate()
    try:
        year, month = (int(p) for p in request.GET.get("month", "").split("-"))
        if 2000 <= year <= 2100:
            return date(year, month, 1)
    except (ValueError, TypeError):
        pass
    return today.replace(day=1)


@login_required
def calendar_view(request):
    first = _month_from(request)
    cal = calendar.Calendar(firstweekday=6)
    weeks = cal.monthdatescalendar(first.year, first.month)
    tz = timezone.get_current_timezone()
    start = datetime.combine(weeks[0][0], datetime.min.time(), tz)
    end = datetime.combine(weeks[-1][-1] + timedelta(days=1), datetime.min.time(), tz)

    events = list(services.visible_calendar(request.user, start, end))
    by_day = defaultdict(list)
    for event in events:
        day, last = timezone.localdate(event.start), timezone.localdate(event.end)
        while day <= last:
            by_day[day].append(event)
            day += timedelta(days=1)
    blackouts = {b.date: b for b in BlackoutDate.objects.filter(date__range=(weeks[0][0], weeks[-1][-1]))}

    prev_month = (first - timedelta(days=1)).replace(day=1)
    next_month = (first + timedelta(days=32)).replace(day=1)
    return render(request, "events/calendar.html", {
        "month": first,
        "weeks": [[{"date": d, "events": by_day.get(d, []), "blackout": blackouts.get(d), "in_month": d.month == first.month}
                   for d in week] for week in weeks],
        "month_events": [e for e in events if timezone.localdate(e.end) >= first and timezone.localdate(e.start) < next_month],
        "month_blackouts": [b for d, b in sorted(blackouts.items()) if d.month == first.month],
        "prev_month": prev_month,
        "next_month": next_month,
        "today": timezone.localdate(),
        "weekdays": ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"],
    })


def _ics_escape(text):
    return text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\r", "").replace("\n", "\\n")


@login_required
def calendar_ics_view(request):
    now = timezone.now()
    events = services.visible_calendar(request.user, now - timedelta(days=31), now + timedelta(days=366))
    fmt = "%Y%m%dT%H%M%SZ"
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//OrgFlow//Campus Events//EN", "CALSCALE:GREGORIAN"]
    for e in events:
        lines += [
            "BEGIN:VEVENT",
            f"UID:orgflow-event-{e.pk}@orgflow",
            f"DTSTAMP:{now.astimezone(UTC):{fmt}}",
            f"DTSTART:{e.start.astimezone(UTC):{fmt}}",
            f"DTEND:{e.end.astimezone(UTC):{fmt}}",
            f"SUMMARY:{_ics_escape(e.title)} ({_ics_escape(e.organization.acronym or e.organization.name)})",
            f"LOCATION:{_ics_escape(e.venue)}",
            f"DESCRIPTION:{_ics_escape(e.description[:500])}",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    response = HttpResponse("\r\n".join(lines) + "\r\n", content_type="text/calendar; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="orgflow-campus-events.ics"'
    return response


@login_required
def org_events_view(request, org_slug):
    org = get_object_or_404(Organization, slug=org_slug)
    access = org_access(request.user, org)
    events = Event.objects.filter(organization=org).order_by("-start")
    if not (access["is_member"] or access["is_sso"]):
        events = events.filter(status=Event.APPROVED, is_public=True)
    return render(request, "events/org_events.html", {"org": org, "events": events, **access})


def _officer_org(request, org_slug):
    org = get_object_or_404(Organization, slug=org_slug, status="Active")
    if not org_access(request.user, org)["is_officer"]:
        messages.error(request, "Only officers can propose events.")
        return org, False
    return org, True


@login_required
def event_create_view(request, org_slug):
    org, ok = _officer_org(request, org_slug)
    if not ok:
        return redirect("events:org_events", org_slug=org.slug)
    form = EventForm(request.POST or None)
    if request.method == "POST":
        if form.is_valid():
            event = form.save(commit=False)
            event.organization, event.created_by = org, request.user
            event.save()
            audit(request, "event.create", event.title, organization=org)
            messages.success(request, "Draft saved. Review the conflict check, then submit it to SSO.")
            return redirect("events:detail", event_id=event.pk)
        messages.error(request, form.first_error())
    return render(request, "events/form.html", {"org": org, "form": form})


@login_required
def event_edit_view(request, event_id):
    event = get_object_or_404(Event.objects.select_related("organization"), pk=event_id)
    org, ok = _officer_org(request, event.organization.slug)
    if not ok or not event.is_editable:
        if ok:
            messages.error(request, "Only drafts or proposals returned for revision can be edited.")
        return redirect("events:detail", event_id=event.pk)
    form = EventForm(request.POST or None, instance=event)
    if request.method == "POST":
        if form.is_valid():
            form.save()
            audit(request, "event.edit", event.title, organization=org)
            messages.success(request, "Proposal updated.")
            return redirect("events:detail", event_id=event.pk)
        messages.error(request, form.first_error())
    return render(request, "events/form.html", {"org": org, "form": form, "event": event})


def _roles(user, event):
    access = org_access(user, event.organization)
    membership = access["membership"]
    ssg = services.student_government()
    ssg_president = bool(ssg and ssg.pk != event.organization_id and OrganizationMembership.objects.filter(
        user=user, organization=ssg, role="President", status="Active").exists())
    return {
        **access,
        "is_adviser": bool(membership and membership.role == "Adviser"),
        "is_ssg_president": ssg_president,
    }


@login_required
def event_detail_view(request, event_id):
    event = get_object_or_404(
        Event.objects.select_related("organization", "created_by", "reviewed_by", "adviser_endorsed_by", "ssg_endorsed_by"),
        pk=event_id,
    )
    roles = _roles(request.user, event)
    public = event.status == Event.APPROVED and event.is_public
    can_view = public or roles["is_member"] or roles["is_sso"] or (roles["is_ssg_president"] and event.status == Event.SUBMITTED)
    if not can_view:
        raise Http404("Event not found")
    found = services.conflicts(event) if event.status in (Event.DRAFT, Event.REVISION, Event.SUBMITTED) else None
    submitted = event.status == Event.SUBMITTED
    return render(request, "events/detail.html", {
        "event": event,
        "conflicts": found,
        "has_conflicts": bool(found) and services.has_conflicts(found),
        "can_edit": roles["is_officer"] and event.is_editable,
        "can_cancel": roles["is_officer"] and event.status not in (Event.CANCELLED, Event.REJECTED),
        "can_endorse_adviser": roles["is_adviser"] and submitted and not event.adviser_endorsed_at,
        "can_endorse_ssg": roles["is_ssg_president"] and submitted and not event.ssg_endorsed_at,
        "can_decide": roles["is_sso"] and submitted,
        **roles,
    })


def _act(request, event_id, action):
    event = get_object_or_404(Event.objects.select_related("organization"), pk=event_id)
    roles = _roles(request.user, event)
    allowed = {
        "submit": roles["is_officer"],
        "cancel": roles["is_officer"],
        "endorse_adviser": roles["is_adviser"],
        "endorse_ssg": roles["is_ssg_president"],
        "decide": roles["is_sso"],
    }[action]
    if not allowed:
        messages.error(request, "You are not allowed to do that.")
        return redirect("events:detail", event_id=event.pk)
    try:
        if action == "submit":
            services.submit(event, request.user)
            messages.success(request, "Proposal submitted to the Student Success Office.")
        elif action == "cancel":
            services.cancel(event, request.user)
            messages.success(request, "Event cancelled.")
        elif action.startswith("endorse"):
            services.endorse(event, request.user, action.split("_")[1])
            messages.success(request, "Endorsement recorded.")
        else:
            form = DecisionForm(request.POST)
            if not form.is_valid():
                raise services.TransitionError(form.first_error())
            services.decide(event, request.user, form.cleaned_data["action"], form.cleaned_data["remarks"])
            messages.success(request, f"Proposal set to {event.status}.")
    except services.TransitionError as exc:
        messages.error(request, str(exc))
        return redirect("events:detail", event_id=event.pk)
    audit(request, f"event.{action}", event.title, organization=event.organization, status=event.status)
    return redirect("events:sso_queue" if action == "decide" else "events:detail", **({} if action == "decide" else {"event_id": event.pk}))


@require_POST
@login_required
def event_submit_view(request, event_id):
    return _act(request, event_id, "submit")


@require_POST
@login_required
def event_cancel_view(request, event_id):
    return _act(request, event_id, "cancel")


@require_POST
@login_required
def event_endorse_view(request, event_id, role):
    if role not in ("adviser", "ssg"):
        raise Http404
    return _act(request, event_id, f"endorse_{role}")


@require_POST
@sso_required
def event_decide_view(request, event_id):
    return _act(request, event_id, "decide")


@sso_required
def sso_queue_view(request):
    form = BlackoutForm(request.POST or None)
    if request.method == "POST":
        if request.POST.get("delete_blackout", "").isdigit():
            BlackoutDate.objects.filter(pk=request.POST["delete_blackout"]).delete()
            messages.success(request, "Blackout date removed.")
            return redirect("events:sso_queue")
        if form.is_valid():
            blackout = form.save(commit=False)
            blackout.created_by = request.user
            blackout.save()
            audit(request, "event.blackout_add", str(blackout))
            messages.success(request, "Blackout date added.")
            return redirect("events:sso_queue")
        messages.error(request, form.first_error())
    pending = list(Event.objects.filter(status=Event.SUBMITTED).select_related("organization").order_by("start"))
    for event in pending:
        event.has_conflicts = services.has_conflicts(services.conflicts(event))
    upcoming = Event.objects.filter(status=Event.APPROVED, end__gte=timezone.now()).select_related("organization")[:15]
    return render(request, "events/sso_queue.html", {
        "pending": pending,
        "upcoming": upcoming,
        "blackouts": BlackoutDate.objects.filter(date__gte=timezone.localdate()),
        "form": form,
    })
