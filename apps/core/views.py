from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from apps.organizations.models import OrganizationMembership
from apps.organizations.permissions import is_sso


@login_required
def home_view(request):
    user_memberships = OrganizationMembership.objects.filter(
        user=request.user, status='Active'
    ).select_related('organization')

    has_organizations = user_memberships.exists()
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
            selected_membership = user_memberships.filter(organization__slug=requested_org_slug).first()

        if not selected_membership:
            selected_membership = user_memberships.first()

        selected_org = selected_membership.organization
        is_officer = selected_membership.role in ['President', 'Officer']
        is_president = selected_membership.role == 'President'

        active_members_count = OrganizationMembership.objects.filter(
            organization=selected_org, status='Active'
        ).count()

        if is_officer:
            pending_requests_count = OrganizationMembership.objects.filter(
                organization=selected_org, status='Pending'
            ).count()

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
        'total_orgs_joined': user_memberships.count(),
        'org_balance': org_balance,
        'pending_requests': pending_requests,
    }
    return render(request, "core/home.html", context)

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
