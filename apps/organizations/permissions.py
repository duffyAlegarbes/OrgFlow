"""Single source of truth for organization roles and access checks."""

from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect

OFFICER_ROLES = ("President", "Officer")
SSO_GROUP = "Student Success Office"
VIEWER_GROUP = "University Administration"


def get_membership(user, org):
    """Active membership of `user` in `org`, or None."""
    if not user.is_authenticated:
        return None
    from .models import OrganizationMembership

    return (
        OrganizationMembership.objects.filter(user=user, organization=org, status="Active")
        .only("id", "role", "status", "user_id", "organization_id")
        .first()
    )


def is_officer(membership):
    return bool(membership and membership.status == "Active" and membership.role in OFFICER_ROLES)


def is_president(membership):
    return bool(membership and membership.status == "Active" and membership.role == "President")


def _group_names(user):
    """The user's group names, read once per request."""
    cached = getattr(user, "_group_names_cache", None)
    if cached is None:
        cached = user._group_names_cache = set(user.groups.values_list("name", flat=True))
    return cached


def is_sso(user):
    """Student Success Office staff (group-based) or superusers."""
    if not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    return SSO_GROUP in _group_names(user)


def is_admin_viewer(user):
    """Deans and administrators: read-only campus analytics, nothing else."""
    return user.is_authenticated and VIEWER_GROUP in _group_names(user)


def org_access(user, org):
    """Resolve everything a view needs to decide access for `user` on `org`."""
    membership = get_membership(user, org)
    sso = is_sso(user)
    return {
        "membership": membership,
        "is_member": membership is not None,
        "is_officer": is_officer(membership),
        "is_president": is_president(membership),
        "is_adviser": bool(membership and membership.role == "Adviser"),
        "is_sso": sso,
        "can_oversee": sso,  # read-only institutional oversight
    }


def analytics_required(view_func):
    """SSO and administration see everything; officers of the student government see all but finances.

    Sets `request.show_finance` for the view.
    """

    @login_required
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        request.show_finance = is_sso(request.user) or is_admin_viewer(request.user)
        if not request.show_finance and not request.user.memberships.filter(
            status="Active", role__in=OFFICER_ROLES, organization__is_student_government=True, organization__status="Active"
        ).exists():
            messages.error(request, "Campus analytics are for SSO, university administration and the student government.")
            return redirect("core:home")
        return view_func(request, *args, **kwargs)

    return wrapper


def sso_required(view_func):
    """Restrict a view to Student Success Office staff."""

    @login_required
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not is_sso(request.user):
            messages.error(request, "Access restricted to Student Success Office staff.")
            return redirect("core:home")
        return view_func(request, *args, **kwargs)

    return wrapper
