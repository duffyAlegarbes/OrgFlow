from collections import defaultdict

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.core.audit import audit
from apps.documents.models import Document
from apps.organizations.models import Organization
from apps.organizations.permissions import org_access, sso_required

from .forms import AgendaForm, KPIProgressForm, KPITargetForm
from .models import KPITarget, StudentAgenda


@login_required
def kpi_dashboard_view(request, org_slug):
    """KPI targets grouped by institutional Student Agenda (2 queries total)."""
    org = get_object_or_404(Organization, slug=org_slug)
    access = org_access(request.user, org)

    agendas = list(StudentAgenda.objects.all().order_by("-academic_year", "title"))
    by_agenda = defaultdict(list)
    for target in KPITarget.objects.filter(organization=org).select_related("evidence", "confirmed_by"):
        by_agenda[target.agenda_id].append(target)

    agenda_data, total_targets, total_pct = [], 0, 0
    for agenda in agendas:
        targets = by_agenda.get(agenda.id, [])
        progress = int(sum(t.progress_percentage for t in targets) / len(targets)) if targets else 0
        total_targets += len(targets)
        total_pct += progress
        agenda_data.append({"agenda": agenda, "targets": targets, "progress": progress})

    return render(request, "kpi/dashboard.html", {
        "org": org,
        **access,
        "agenda_data": agenda_data,
        "documents": Document.objects.filter(organization=org).order_by("-uploaded_at") if access["is_officer"] else [],
        "can_confirm": access["is_sso"] and not access["is_officer"],
        "total_targets": total_targets,
        "overall_progress": int(total_pct / len(agendas)) if agendas else 0,
    })


@login_required
def kpi_target_create_view(request, org_slug):
    org = get_object_or_404(Organization, slug=org_slug)
    if not org_access(request.user, org)["is_officer"]:
        messages.error(request, "Only officers can define KPI targets.")
        return redirect("kpi:dashboard", org_slug=org.slug)

    if request.method == "POST":
        form = KPITargetForm(request.POST)
        if not form.is_valid():
            messages.error(request, form.first_error())
            return redirect("kpi:create", org_slug=org.slug)
        agenda = get_object_or_404(StudentAgenda, id=form.cleaned_data["agenda_id"])
        target = KPITarget.objects.create(
            organization=org,
            agenda=agenda,
            metric_name=form.cleaned_data["metric_name"],
            target_value=form.cleaned_data["target_value"],
            achieved_value=form.cleaned_data.get("achieved_value") or 0,
        )
        messages.success(request, f"Target '{target.metric_name}' defined under {agenda.title}!")
        return redirect("kpi:dashboard", org_slug=org.slug)

    return render(request, "kpi/create.html", {"org": org, "agendas": StudentAgenda.objects.all()})


@login_required
@require_POST
def kpi_target_update_view(request, target_id):
    target = get_object_or_404(KPITarget.objects.select_related("organization"), id=target_id)
    org = target.organization
    if not org_access(request.user, org)["is_officer"]:
        messages.error(request, "Only officers can update progress records.")
        return redirect("kpi:dashboard", org_slug=org.slug)
    form = KPIProgressForm(request.POST, organization=org)
    if not form.is_valid():
        messages.error(request, form.first_error())
        return redirect("kpi:dashboard", org_slug=org.slug)
    target.achieved_value = form.cleaned_data["achieved_value"]
    target.evidence = form.cleaned_data["evidence"]
    target.updated_at = timezone.now()
    target.confirmed_by = target.confirmed_at = None  # a new result needs a new check
    target.save(update_fields=["achieved_value", "evidence", "updated_at", "confirmed_by", "confirmed_at"])
    audit(request, "kpi.update", target.metric_name, organization=org, achieved=target.achieved_value)
    messages.success(request, f"Updated progress for '{target.metric_name}' to {target.achieved_value}!")
    return redirect("kpi:dashboard", org_slug=org.slug)


@sso_required
@require_POST
def kpi_target_confirm_view(request, target_id):
    """SSO confirms a result after checking its evidence."""
    target = get_object_or_404(KPITarget.objects.select_related("organization"), id=target_id)
    org = target.organization
    if org_access(request.user, org)["is_officer"]:
        raise PermissionDenied  # no confirming your own organization's numbers
    form = KPIProgressForm(request.POST, organization=org)
    # Matching the value the reviewer saw stops a result that changed meanwhile from being confirmed.
    confirmed = form.is_valid() and form.cleaned_data["evidence"] and KPITarget.objects.filter(
        pk=target.pk, achieved_value=form.cleaned_data["achieved_value"], evidence=form.cleaned_data["evidence"], confirmed_at__isnull=True,
    ).update(confirmed_by=request.user, confirmed_at=timezone.now())
    if confirmed:
        audit(request, "kpi.confirm", target.metric_name, organization=org, achieved=target.achieved_value)
        messages.success(request, f"Confirmed '{target.metric_name}'.")
    else:
        messages.error(request, "Not confirmed. The result changed or has no evidence, so check it again.")
    return redirect("kpi:dashboard", org_slug=org.slug)


@sso_required
def sso_agendas_view(request):
    """SSO: create and manage institutional Student Agendas."""
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "create_agenda":
            form = AgendaForm(request.POST)
            if not form.is_valid():
                messages.error(request, form.first_error())
                return redirect("kpi:sso_agendas")
            agenda = form.save()
            messages.success(request, f"Student Agenda '{agenda.title}' published!")
        elif action == "delete_agenda":
            agenda = get_object_or_404(StudentAgenda, id=request.POST.get("agenda_id"))
            in_use = agenda.kpi_targets.count()
            if in_use:
                messages.error(request, f"'{agenda.title}' has {in_use} KPI target(s) from organizations and can't be deleted.")
            else:
                agenda.delete()
                messages.info(request, f"Removed Student Agenda '{agenda.title}'.")
        else:
            messages.error(request, "Unknown action.")
        return redirect("kpi:sso_agendas")

    agendas = StudentAgenda.objects.all().order_by("-academic_year", "title")
    return render(request, "kpi/sso_agendas.html", {"agendas": agendas})
