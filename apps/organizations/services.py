"""Membership and organization-lifecycle rules."""

from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.notifications.services import notify, notify_org_officers, notify_sso

from .models import OfficerTerm, Organization, current_academic_year
from .permissions import OFFICER_ROLES

TERM_ROLES = OFFICER_ROLES + ("Adviser",)


@transaction.atomic
def set_role(membership, new_role):
    """Change a member's role and keep the officer-term history in sync."""
    old_role = membership.role
    if old_role == new_role:
        return membership
    OfficerTerm.objects.filter(
        user=membership.user, organization=membership.organization, ended_at__isnull=True
    ).update(ended_at=timezone.now())
    membership.role = new_role
    membership.save(update_fields=["role", "updated_at"])
    if new_role in TERM_ROLES:
        OfficerTerm.objects.create(
            user=membership.user, organization=membership.organization,
            role=new_role, academic_year=current_academic_year(),
        )
    return membership


@transaction.atomic
def hand_over(president, successor, *, retire_officers):
    """Year-end turnover: `successor` becomes President and `president` a member, optionally with all other officers."""
    org = president.organization
    set_role(successor, "President")
    outgoing = [president]
    if retire_officers:
        outgoing += org.memberships.filter(status="Active", role__in=OFFICER_ROLES).exclude(pk__in=[president.pk, successor.pk])
    for membership in outgoing:
        set_role(membership, "Member")
    link = f"/organizations/{org.slug}/"
    notify(successor.user, f"You are now President of {org.name}.", notification_type="Membership", link=link)
    for membership in outgoing[1:]:
        notify(membership.user, f"Your officer term in {org.name} has ended. You are still a member.",
               notification_type="Membership", link=link)
    return outgoing


def end_terms(user, organization):
    OfficerTerm.objects.filter(user=user, organization=organization, ended_at__isnull=True).update(ended_at=timezone.now())


def submit_registration(org):
    notify_sso(
        f"New organization registration: {org.name}. Review it before it appears in the directory.",
        notification_type="Organization",
        link="/organizations/sso/registrations/",
    )


@transaction.atomic
def review_registration(org, reviewer, approve, remarks=""):
    org.status = "Active" if approve else "Rejected"
    org.reviewed_by = reviewer
    org.review_remarks = remarks.strip()
    org.save(update_fields=["status", "reviewed_by", "review_remarks", "updated_at"])
    verdict = "approved and is now listed in the directory" if approve else "was not approved"
    message = f"Your organization registration for {org.name} {verdict}."
    if remarks.strip():
        message += f" Remarks: {remarks.strip()}"
    notify_org_officers(org, message, notification_type="Organization", link=f"/organizations/{org.slug}/")
    creator_is_officer = org.created_by and org.memberships.filter(
        user=org.created_by, status="Active", role__in=TERM_ROLES
    ).exists()
    if org.created_by and not creator_is_officer:
        notify(org.created_by, message, notification_type="Organization", link=f"/organizations/{org.slug}/")
    return org


# action -> (status it applies to, probation it applies to, resulting status, resulting probation, reason required, message)
STANDING_ACTIONS = {
    "probation": ("Active", False, "Active", True, True, "was placed on probation"),
    "end_probation": ("Active", True, "Active", False, False, "is no longer on probation"),
    "deactivate": ("Active", None, "Inactive", False, True, "was set to inactive and is no longer listed in the directory"),
    "reactivate": ("Inactive", None, "Active", False, False, "is active again and listed in the directory"),
}


class StandingError(Exception):
    pass


@transaction.atomic
def set_standing(org, reviewer, action, remarks=""):
    """SSO: put an approved organization on probation, or make it inactive, and back."""
    status, probation, new_status, new_probation, needs_reason, verdict = STANDING_ACTIONS[action]
    remarks = remarks.strip()
    if org.status != status or (probation is not None and org.on_probation != probation):
        raise StandingError(f"That action no longer applies to {org.name}.")
    if needs_reason and not remarks:
        raise StandingError("Please give a reason. The organization's officers will see it.")
    org.status, org.on_probation, org.reviewed_by, org.review_remarks = new_status, new_probation, reviewer, remarks
    if new_status == "Inactive":
        org.is_student_government = False
    org.save(update_fields=["status", "on_probation", "reviewed_by", "review_remarks", "is_student_government", "updated_at"])
    notify_org_officers(org, f"{org.name} {verdict}." + (f" Remarks: {remarks}" if remarks else ""),
                        notification_type="Organization", link=f"/organizations/{org.slug}/")
    return org


@transaction.atomic
def set_student_government(org, verified):
    """Only one organization can be the verified Supreme Student Government."""
    if verified:
        Organization.objects.exclude(pk=org.pk).filter(is_student_government=True).update(is_student_government=False)
    org.is_student_government = verified
    org.save(update_fields=["is_student_government", "updated_at"])
    return org


def audience(org):
    """Active members and followers of `org`, without duplicates."""
    return User.objects.filter(
        Q(pk__in=org.memberships.filter(status="Active").values("user")) | Q(pk__in=org.followers.values("user")), is_active=True
    )
