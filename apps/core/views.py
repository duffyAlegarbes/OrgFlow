from decimal import Decimal

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.shortcuts import redirect, render

from apps.organizations.models import OrganizationMembership
from apps.organizations.permissions import is_sso
from apps.projects.services import my_tasks


@login_required
def home_view(request):
    user_memberships = list(
        OrganizationMembership.objects.filter(user=request.user, status='Active').select_related('organization')
    )

    has_organizations = bool(user_memberships)
    if not has_organizations and is_sso(request.user):
        return redirect("accreditation:sso_dashboard")
    pending_requests = OrganizationMembership.objects.filter(
        user=request.user, status="Pending"
    ).select_related("organization")

    selected_membership = None
    selected_org = None
    active_members_count = 0
    pending_requests_count = 0
    is_officer = False
    is_president = False
    org_balance = Decimal('0.00')  # Default for zero-state users

    if has_organizations:
        requested_org_slug = request.GET.get('org', '').strip()

        if requested_org_slug:
            selected_membership = next((m for m in user_memberships if m.organization.slug == requested_org_slug), None)

        if not selected_membership:
            selected_membership = user_memberships[0]

        selected_org = selected_membership.organization
        is_officer = selected_membership.role in ['President', 'Officer']
        is_president = selected_membership.role == 'President'

        counts = OrganizationMembership.objects.filter(organization=selected_org).aggregate(
            active=Count('id', filter=Q(status='Active')),
            pending=Count('id', filter=Q(status='Pending')),
        )
        active_members_count = counts['active']
        if is_officer:
            pending_requests_count = counts['pending']

        _, _, org_balance = selected_org.transactions.all().totals()

    context = {
        'has_organizations': has_organizations,
        'user_memberships': user_memberships,
        'selected_membership': selected_membership,
        'selected_org': selected_org,
        'active_members_count': active_members_count,
        'pending_requests_count': pending_requests_count,
        'is_officer': is_officer,
        'is_president': is_president,
        'total_orgs_joined': len(user_memberships),
        'org_balance': org_balance,
        'pending_requests': pending_requests,
        'open_task_count': my_tasks(request.user).filter(status='Pending').count() if has_organizations else 0,
    }
    return render(request, "core/home.html", context)


def privacy_view(request):
    """Public privacy notice (RA 10173). Keep it in step with what the app stores and who can see it."""
    return render(request, "core/privacy.html", {"contact_email": settings.PRIVACY_CONTACT_EMAIL})


def healthz_view(request):
    """Liveness/readiness probe for the load balancer: checks the database."""
    from django.db import connection
    from django.http import JsonResponse

    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except Exception:
        return JsonResponse({"status": "error"}, status=503)
    return JsonResponse({"status": "ok"})
