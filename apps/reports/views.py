from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, render

from apps.accreditation.models import AccreditationCycle
from apps.core.audit import audit
from apps.finance.models import FinancialTransaction
from apps.kpi.models import KPITarget
from apps.organizations.models import Organization, OrganizationMembership
from apps.organizations.permissions import analytics_required, is_sso, org_access

from . import services
from .csv_export import csv_response


def _selected_cycle(request):
    cycles = AccreditationCycle.objects.order_by("-start_date", "-id")
    cycle_id = request.GET.get("cycle", "").strip()
    cycle = cycles.filter(id=cycle_id).first() if cycle_id.isdigit() else None
    return cycles, cycle or cycles.filter(is_active=True).first() or cycles.first()


@analytics_required
def sso_analytics_view(request):
    cycles, cycle = _selected_cycle(request)
    rows = services.org_overview(cycle)
    return render(request, "reports/sso_analytics.html", {
        "cycles": cycles,
        "cycle": cycle,
        "rows": [r for r in rows if r["org"].status == "Active"],
        "summary": services.summarize(rows),
        "show_finance": request.show_finance,
        "can_review": is_sso(request.user),
    })


@analytics_required
def export_orgs_csv(request):
    _, cycle = _selected_cycle(request)
    rows = services.org_overview(cycle)
    audit(request, "export.organizations", cycle.title if cycle else "-")
    finance = request.show_finance
    return csv_response(
        "orgflow-organizations",
        ["Organization", "Acronym", "College", "Category", "Status", "SSG", "Active members", "Officers",
         f"Accreditation ({cycle.academic_year if cycle else 'no cycle'})", "KPI targets", "KPI progress %",
         "Open projects", *(["Income", "Expenses", "Balance"] if finance else []), "Contact email"],
        (
            [r["org"].name, r["org"].acronym, r["org"].get_college_display(), r["org"].category, r["org"].status,
             "Yes" if r["org"].is_student_government else "", r["members"], r["officers"], r["accreditation"],
             r["kpi_targets"], "" if r["kpi_pct"] is None else r["kpi_pct"], r["projects"],
             *([r["income"], r["expenses"], r["balance"]] if finance else []), r["org"].contact_email]
            for r in rows
        ),
    )


def _org_for_export(request, org_slug, *, officers_only=False):
    org = get_object_or_404(Organization, slug=org_slug)
    access = org_access(request.user, org)
    allowed = access["is_sso"] or (access["is_officer"] if officers_only else access["is_member"])
    if not allowed:
        raise PermissionDenied
    return org


@login_required
def export_ledger_csv(request, org_slug):
    org = _org_for_export(request, org_slug)
    tx = FinancialTransaction.objects.filter(organization=org).select_related("project", "recorded_by").order_by(
        "transaction_date", "id"
    )
    audit(request, "export.ledger", org.name, organization=org)
    return csv_response(
        f"{org.slug}-ledger",
        ["Date", "Type", "Category", "Title", "Amount", "Project", "Recorded by", "Notes"],
        (
            [t.transaction_date, t.transaction_type, t.get_category_display(), t.title, t.amount,
             t.project.title if t.project else "", t.recorded_by.username if t.recorded_by else "", t.notes]
            for t in tx
        ),
    )


@login_required
def export_roster_csv(request, org_slug):
    org = _org_for_export(request, org_slug, officers_only=True)
    members = OrganizationMembership.objects.filter(organization=org, status="Active").select_related(
        "user", "user__profile"
    ).order_by("user__username")
    audit(request, "export.roster", org.name, organization=org)

    def full_name(user):
        profile = getattr(user, "profile", None)
        return (profile.full_name if profile else "") or user.get_full_name()

    return csv_response(
        f"{org.slug}-roster",
        ["Username", "Full name", "Email", "Role", "Member since"],
        ([m.user.username, full_name(m.user), m.user.email, m.role, m.created_at.date()] for m in members),
    )


@login_required
def export_kpi_csv(request, org_slug):
    # KPI progress is public to signed-in students, like the KPI dashboard itself.
    org = get_object_or_404(Organization, slug=org_slug)
    targets = KPITarget.objects.filter(organization=org).select_related("agenda").order_by("agenda__title", "metric_name")
    audit(request, "export.kpi", org.name, organization=org)
    return csv_response(
        f"{org.slug}-kpi",
        ["Agenda", "Academic year", "Metric", "Target", "Achieved", "Progress %", "Evidence", "Confirmed by SSO"],
        (
            [t.agenda.title, t.agenda.academic_year, t.metric_name, t.target_value, t.achieved_value,
             round(min(t.achieved_value / t.target_value, 1) * 100) if t.target_value else "",
             "Yes" if t.evidence_id else "", "Yes" if t.confirmed_at else ""]
            for t in targets
        ),
    )
