from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.accounts.verification import verified_email_required
from apps.core.audit import audit
from apps.core.validators import validate_image_file
from apps.notifications.services import notify, notify_org_officers

from . import services
from .forms import OrganizationForm
from .models import Organization, OrganizationFollow, OrganizationMembership
from .permissions import is_sso, sso_required


@login_required
def org_directory_view(request):
    query = request.GET.get('search', '').strip()
    selected_category = request.GET.get('category', '').strip()

    organizations = Organization.objects.filter(status='Active')

    if query:
        organizations = organizations.filter(
            Q(name__icontains=query) | Q(acronym__icontains=query) | Q(description__icontains=query)
        )

    if selected_category:
        organizations = organizations.filter(category=selected_category)

    user_memberships = OrganizationMembership.objects.filter(
        user=request.user, status='Active'
    ).values_list('organization_id', flat=True)

    page = Paginator(organizations, 24).get_page(request.GET.get("page"))
    return render(request, "organizations/directory.html", {
        "organizations": page,
        "page_obj": page,
        "query": query,
        "selected_category": selected_category,
        "categories": Organization.CATEGORY_CHOICES,
        "total_count": page.paginator.count,
        "user_org_ids": list(user_memberships)
    })


@login_required
def org_detail_view(request, slug):
    org = get_object_or_404(Organization, slug=slug)

    membership = OrganizationMembership.objects.filter(user=request.user, organization=org).first()
    if org.status != 'Active' and not (membership or is_sso(request.user) or org.created_by_id == request.user.id):
        raise Http404("Organization not found")

    # Production ORM optimization: single JOIN query for user and profile
    active_members = OrganizationMembership.objects.filter(
        organization=org, status='Active'
    ).select_related('user', 'user__profile')

    roster_visible = bool(membership and membership.status == 'Active') or is_sso(request.user)
    member_count = active_members.count()
    if not roster_visible:
        active_members = active_members.filter(role__in=['President', 'Officer', 'Adviser'])
    is_officer = membership and membership.status == 'Active' and membership.role in ['President', 'Officer']
    is_president = membership and membership.status == 'Active' and membership.role == 'President'

    pending_count = 0
    if is_officer:
        pending_count = OrganizationMembership.objects.filter(organization=org, status='Pending').count()

    return render(request, "organizations/detail.html", {
        "org": org,
        "membership": membership,
        "active_members": active_members,
        "member_count": member_count,
        "roster_visible": roster_visible,
        "is_following": not membership and org.followers.filter(user=request.user).exists(),
        "is_officer": is_officer,
        "is_president": is_president,
        "pending_count": pending_count,
    })


@login_required
@verified_email_required
def org_create_view(request):
    if request.method == "POST":
        form = OrganizationForm(request.POST, request.FILES)
        if not form.is_valid():
            messages.error(request, form.first_error())
            return redirect("organizations:create")
        logo = form.cleaned_data.get("logo")
        if logo:
            is_valid, error_msg = validate_image_file(logo)
            if not is_valid:
                messages.error(request, error_msg)
                return redirect("organizations:create")
        data = form.cleaned_data
        name, acronym, category = data["name"], data["acronym"], data["category"]
        contact_email, description = data["contact_email"], data["description"]

        # 1. Create Organization
        org = Organization.objects.create(
            name=name,
            acronym=acronym,
            category=category,
            contact_email=contact_email,
            description=description,
            logo=logo,
            created_by=request.user,
            college=data.get("college", ""),
            status='Pending'
        )

        # 2. Auto-assign Creator as President with Active status
        membership = OrganizationMembership.objects.create(
            user=request.user,
            organization=org,
            role='Member',
            status='Active'
        )
        services.set_role(membership, 'President')
        services.submit_registration(org)
        audit(request, "org.registered", org.name, organization=org)

        messages.success(request, f"'{org.name}' was submitted to the Student Success Office for approval. "
                                  "You are its President; it will appear in the directory once approved.")
        return redirect("organizations:detail", slug=org.slug)

    return render(request, "organizations/create.html", {
        "categories": Organization.CATEGORY_CHOICES,
        "colleges": Organization.COLLEGE_CHOICES,
    })


@login_required
@require_POST
@verified_email_required
def org_join_view(request, slug):
    """Submits a membership request to an organization."""
    org = get_object_or_404(Organization, slug=slug, status='Active')

    membership, created = OrganizationMembership.objects.get_or_create(
        user=request.user,
        organization=org,
        defaults={'role': 'Member', 'status': 'Pending'}
    )

    if not created:
        if membership.status == 'Active':
            messages.info(request, "You are already an active member of this organization.")
        elif membership.status == 'Pending':
            messages.info(request, "Your membership request is already pending review.")
        elif membership.status == 'Rejected':
            membership.status = 'Pending'
            membership.save()
            created = True
            messages.success(request, "Your membership request has been re-submitted for review.")
    else:
        messages.success(request, f"Membership request submitted to {org.name}! Awaiting officer approval.")
    if created:
        notify_org_officers(
            org, f"@{request.user.username} requested to join {org.name}.",
            include_adviser=False, notification_type="Membership",
            link=f"/organizations/{org.slug}/manage-members/",
        )

    return redirect("organizations:detail", slug=org.slug)


@login_required
@require_POST
def org_leave_view(request, slug):
    """Allows a member to leave an organization."""
    org = get_object_or_404(Organization, slug=slug)
    membership = get_object_or_404(OrganizationMembership, user=request.user, organization=org)

    if membership.role == 'President':
        # Safety check: prevent leaving if sole President
        presidents_count = OrganizationMembership.objects.filter(
            organization=org, role='President', status='Active'
        ).count()
        if presidents_count <= 1:
            messages.error(request, "As the sole President, you cannot leave the organization without appointing a new President.")
            return redirect("organizations:detail", slug=org.slug)

    services.end_terms(request.user, org)
    membership.delete()
    messages.success(request, f"You have left {org.name}.")
    return redirect("organizations:directory")


@login_required
def manage_members_view(request, slug):
    """Officer dashboard for reviewing requests, assigning roles, and managing members."""
    org = get_object_or_404(Organization, slug=slug)

    # Permission check: User MUST be an active President or Officer
    officer_membership = OrganizationMembership.objects.filter(
        user=request.user, organization=org, status='Active', role__in=['President', 'Officer']
    ).first()

    if not officer_membership:
        messages.error(request, "You do not have administrative permission to manage this organization's members.")
        return redirect("organizations:detail", slug=org.slug)

    is_president = officer_membership.role == 'President'

    # 1. Handle Role Updates & Member Removal (President Only)
    if request.method == "POST":
        action = request.POST.get("action")
        target_membership_id = request.POST.get("membership_id")
        target_membership = get_object_or_404(OrganizationMembership, id=target_membership_id, organization=org)

        target = target_membership
        is_self = target.user_id == request.user.id
        active_presidents = OrganizationMembership.objects.filter(organization=org, role='President', status='Active')

        if action == "update_role" and is_president:
            new_role = request.POST.get("new_role")
            valid_roles = dict(OrganizationMembership.ROLE_CHOICES)
            if target.status != 'Active':
                messages.error(request, "Roles can only be assigned to active members.")
            elif new_role not in valid_roles:
                messages.error(request, "Invalid role.")
            elif target.role == 'President' and new_role != 'President' and active_presidents.count() <= 1:
                messages.error(request, "An organization must always have at least one President. Appoint another President first.")
            else:
                old_role = target.role
                services.set_role(target, new_role)
                audit(request, "member.role_changed", target.user.username, organization=org, old=old_role, new=new_role)
                notify(target.user, f"Your role in {org.name} is now {valid_roles[new_role]}.",
                       notification_type="Membership", link=f"/organizations/{org.slug}/")
                messages.success(request, f"Updated {target.user.username}'s role to {new_role}.")

        elif action == "hand_over" and is_president:
            if is_self or target.status != "Active" or target.role == "Adviser":
                messages.error(request, "Choose another active student member as the next President.")
            else:
                outgoing = services.hand_over(officer_membership, target, retire_officers=request.POST.get("retire_officers") == "on")
                audit(request, "org.handover", target.user.username, organization=org,
                      stepped_down=", ".join(m.user.username for m in outgoing))
                messages.success(request, f"{target.user.username} is now President of {org.name}. You are now a regular member.")
                return redirect("organizations:detail", slug=org.slug)

        elif action == "remove_member" and is_president:
            if is_self:
                messages.error(request, "You cannot remove yourself from this panel.")
            elif target.role == 'President' and target.status == 'Active' and active_presidents.count() <= 1:
                messages.error(request, "You cannot remove the only President.")
            else:
                services.end_terms(target.user, org)
                target.delete()
                audit(request, "member.removed", target.user.username, organization=org)
                messages.success(request, f"Removed {target.user.username} from the organization.")

        elif action in ("approve_request", "reject_request"):
            if target.status != 'Pending':
                messages.error(request, "That request is no longer pending.")
            elif action == "approve_request":
                target.status = 'Active'
                target.role = 'Member'
                target.save(update_fields=["status", "role", "updated_at"])
                audit(request, "member.approved", target.user.username, organization=org)
                notify(target.user, f"Welcome! Your request to join {org.name} has been approved.",
                       notification_type="Membership", link=f"/organizations/{org.slug}/")
                messages.success(request, f"Approved {target.user.username}'s membership!")
            else:
                target.status = 'Rejected'
                target.save(update_fields=["status", "updated_at"])
                notify(target.user, f"Update: Your request to join {org.name} was declined.",
                       notification_type="Membership")
                messages.info(request, f"Rejected {target.user.username}'s membership request.")
        else:
            messages.error(request, "You don't have permission to perform that action.")

        return redirect("organizations:manage_members", slug=org.slug)

    # Queries
    active_members = OrganizationMembership.objects.filter(
        organization=org, status='Active'
    ).select_related('user', 'user__profile')

    pending_requests = OrganizationMembership.objects.filter(
        organization=org, status='Pending'
    ).select_related('user', 'user__profile')

    return render(request, "organizations/manage_members.html", {
        "org": org,
        "is_president": is_president,
        "active_members": active_members,
        "pending_requests": pending_requests,
        "roles": OrganizationMembership.ROLE_CHOICES,
    })


@sso_required
def sso_registrations_view(request):
    """SSO: approve/reject new organizations and verify the Supreme Student Government."""
    if request.method == "POST":
        org = get_object_or_404(Organization, id=request.POST.get("org_id"))
        action = request.POST.get("action")
        remarks = request.POST.get("remarks", "")
        if action in ("approve", "reject"):
            if org.status != "Pending":
                messages.error(request, f"{org.name} is not pending review.")
            elif action == "reject" and not remarks.strip():
                messages.error(request, "Please give a reason when rejecting a registration.")
            else:
                services.review_registration(org, request.user, approve=(action == "approve"), remarks=remarks)
                audit(request, f"org.{action}d", org.name, organization=org, remarks=remarks)
                messages.success(request, f"{org.name}: registration {action}d.")
        elif action in services.STANDING_ACTIONS:
            try:
                services.set_standing(org, request.user, action, remarks)
            except services.StandingError as exc:
                messages.error(request, str(exc))
            else:
                audit(request, f"org.{action}", org.name, organization=org, remarks=remarks)
                messages.success(request, f"{org.name}: standing updated, and its officers were notified.")
        elif action == "verify_ssg" and org.status != "Active":
            messages.error(request, "Only an active organization can be the verified student government.")
        elif action in ("verify_ssg", "unverify_ssg"):
            services.set_student_government(org, action == "verify_ssg")
            audit(request, f"org.{action}", org.name, organization=org)
            messages.success(request, f"{org.name}: student government verification updated.")
        else:
            messages.error(request, "Unknown action.")
        return redirect("organizations:sso_registrations")

    return render(request, "organizations/sso_registrations.html", {
        "pending": Organization.objects.filter(status="Pending").select_related("created_by").order_by("created_at"),
        "active": Organization.objects.filter(status="Active").order_by("-is_student_government", "name"),
        "inactive": Organization.objects.filter(status="Inactive").order_by("name"),
        "rejected": Organization.objects.filter(status="Rejected").order_by("-updated_at")[:20],
    })


@login_required
@require_POST
def org_follow_view(request, slug):
    """Toggle following an active organization."""
    org = get_object_or_404(Organization, slug=slug, status="Active")
    follow, created = OrganizationFollow.objects.get_or_create(user=request.user, organization=org)
    if created:
        messages.success(request, f"You now follow {org.name}. Its announcements and events will appear in your notifications.")
    else:
        follow.delete()
        messages.info(request, f"You unfollowed {org.name}.")
    return redirect("organizations:detail", slug=org.slug)
