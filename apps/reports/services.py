"""Cross-organization aggregates for the SSO analytics page and exports.

Every function issues a fixed number of grouped queries regardless of how many
organizations exist.
"""
from collections import defaultdict
from decimal import Decimal

from django.db.models import Count, Q, Sum

from apps.accreditation.models import AccreditationSubmission
from apps.finance.models import FinancialTransaction
from apps.kpi.models import KPITarget
from apps.organizations.models import Organization, OrganizationMembership
from apps.projects.models import Project

NOT_STARTED = "Not Started"
ZERO = Decimal("0.00")


def org_overview(cycle):
    """One row per Active/Pending organization with members, accreditation, KPI and finance."""
    orgs = list(Organization.objects.filter(status__in=["Active", "Pending"]).order_by("name"))

    members = dict(
        OrganizationMembership.objects.filter(status="Active")
        .values_list("organization").annotate(c=Count("id")).values_list("organization", "c")
    )
    officers = dict(
        OrganizationMembership.objects.filter(status="Active", role__in=["President", "Officer"])
        .values_list("organization").annotate(c=Count("id")).values_list("organization", "c")
    )
    finance = {
        row["organization"]: row
        for row in FinancialTransaction.objects.values("organization").annotate(
            income=Sum("amount", filter=Q(transaction_type="Income")),
            expenses=Sum("amount", filter=Q(transaction_type="Expense")),
        )
    }
    kpi = defaultdict(list)
    for org_id, target, achieved in KPITarget.objects.values_list("organization", "target_value", "achieved_value"):
        if target:
            kpi[org_id].append(min(achieved / target, 1))
    projects = dict(
        Project.objects.exclude(status="Archived").values_list("organization").annotate(c=Count("id"))
        .values_list("organization", "c")
    )
    subs = {}
    if cycle:
        subs = {s.organization_id: s for s in AccreditationSubmission.objects.filter(cycle=cycle)}

    rows = []
    for org in orgs:
        fin = finance.get(org.id, {})
        income, expenses = fin.get("income") or ZERO, fin.get("expenses") or ZERO
        ratios = kpi.get(org.id, [])
        sub = subs.get(org.id)
        rows.append({
            "org": org,
            "members": members.get(org.id, 0),
            "officers": officers.get(org.id, 0),
            "accreditation": sub.status if sub else NOT_STARTED,
            "submission": sub,
            "kpi_targets": len(ratios),
            "kpi_pct": round(sum(ratios) / len(ratios) * 100) if ratios else None,
            "projects": projects.get(org.id, 0),
            "income": income,
            "expenses": expenses,
            "balance": income - expenses,
        })
    return rows


def summarize(rows):
    """Headline figures and breakdowns derived from org_overview rows."""
    active = [r for r in rows if r["org"].status == "Active"]
    status_order = [NOT_STARTED] + [s for s, _ in AccreditationSubmission.STATUS_CHOICES]
    by_status = {s: 0 for s in status_order}
    for r in active:
        by_status[r["accreditation"]] += 1

    college_labels = dict(Organization.COLLEGE_CHOICES)
    by_college = defaultdict(lambda: {"orgs": 0, "approved": 0, "members": 0})
    for r in active:
        key = college_labels.get(r["org"].college, "Unassigned")
        by_college[key]["orgs"] += 1
        by_college[key]["members"] += r["members"]
        by_college[key]["approved"] += r["accreditation"] == "Approved"

    approved = by_status["Approved"]
    kpis = [r["kpi_pct"] for r in active if r["kpi_pct"] is not None]
    max_status = max(by_status.values(), default=0) or 1
    max_college = max((c["orgs"] for c in by_college.values()), default=0) or 1
    return {
        "active_orgs": len(active),
        "pending_orgs": len(rows) - len(active),
        "members": sum(r["members"] for r in active),
        "approved": approved,
        "approved_pct": round(approved / len(active) * 100) if active else 0,
        "awaiting_review": by_status["Submitted"] + by_status["Under Review"],
        "avg_kpi": round(sum(kpis) / len(kpis)) if kpis else None,
        "total_balance": sum((r["balance"] for r in active), ZERO),
        "by_status": [
            {"label": s, "count": c, "pct": round(c / max_status * 100)} for s, c in by_status.items()
        ],
        "by_college": sorted(
            ({"label": k, **v, "pct": round(v["orgs"] / max_college * 100)} for k, v in by_college.items()),
            key=lambda c: (-c["orgs"], c["label"]),
        ),
        "attention": sorted(
            (r for r in active if r["accreditation"] in (NOT_STARTED, "Draft", "Requires Revision") or r["officers"] == 0),
            key=lambda r: r["org"].name,
        )[:8],
    }
