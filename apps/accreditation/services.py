"""Accreditation workflow rules: the only place submission status may change."""

from django.db import transaction

from apps.notifications.services import notify, notify_advisers, notify_org_officers, notify_sso

DRAFT = "Draft"
SUBMITTED = "Submitted"
UNDER_REVIEW = "Under Review"
REVISION = "Requires Revision"
APPROVED = "Approved"
REJECTED = "Rejected"

EDITABLE_STATUSES = (DRAFT, REVISION)
REVIEWABLE_STATUSES = (SUBMITTED, UNDER_REVIEW)

# SSO decision -> (resulting status, remarks required?)
SSO_ACTIONS = {
    "start_review": (UNDER_REVIEW, False),
    "approve": (APPROVED, False),
    "revision": (REVISION, True),
    "reject": (REJECTED, True),
}


class TransitionError(Exception):
    pass


def missing_mandatory_requirements(submission):
    mandatory = set(submission.cycle.requirements.filter(is_mandatory=True).values_list("id", flat=True))
    if not submission.pk:
        return mandatory
    attached = set(submission.submitted_documents.values_list("requirement_id", flat=True))
    return mandatory - attached


@transaction.atomic
def submit(submission, user):
    if submission.status not in EDITABLE_STATUSES:
        raise TransitionError(f"A submission that is '{submission.status}' cannot be submitted again.")
    if missing_mandatory_requirements(submission):
        raise TransitionError("You cannot submit until all mandatory requirements have attached documents.")
    old = submission.status
    submission.status = SUBMITTED
    submission.submitted_by = user
    submission.clear_endorsement()
    submission.save()
    record_event(submission, user, old, SUBMITTED, "")
    org = submission.organization
    notify_sso(
        f"{org.name} submitted its accreditation package for {submission.cycle.academic_year}.",
        notification_type="Accreditation",
        link=f"/accreditation/sso/review/{submission.pk}/",
    )
    notify_advisers(org, f"Please review {org.name}'s accreditation package for {submission.cycle.academic_year}.",
                    notification_type="Accreditation", link=f"/accreditation/org/{org.slug}/")
    return submission


def endorse(submission, adviser):
    if submission.status not in REVIEWABLE_STATUSES:
        raise TransitionError("Only packages waiting for the SSO's decision can be endorsed.")
    submission.endorse(adviser)
    notify_sso(f"{submission.organization.name}'s accreditation package was endorsed by its adviser.",
               notification_type="Accreditation", link=f"/accreditation/sso/review/{submission.pk}/", email=False)


@transaction.atomic
def decide(submission, reviewer, action, remarks, comments=None):
    """`comments` maps SubmittedDocument ids to feedback on that requirement."""
    if action not in SSO_ACTIONS:
        raise TransitionError("Unknown review action.")
    new_status, remarks_required = SSO_ACTIONS[action]
    if submission.status not in REVIEWABLE_STATUSES:
        raise TransitionError(f"Only submitted packages can be reviewed (current status: {submission.status}).")
    if action == "start_review" and submission.status != SUBMITTED:
        raise TransitionError("This submission is already under review.")
    if remarks_required and not remarks.strip():
        raise TransitionError("Remarks are required when requesting revisions or rejecting.")
    if new_status == APPROVED and missing_mandatory_requirements(submission):
        raise TransitionError("Cannot approve: mandatory requirements are missing.")

    old = submission.status
    submission.status = new_status
    submission.reviewed_by = reviewer
    if remarks.strip():
        submission.remarks = remarks.strip()
    submission.save()
    record_event(submission, reviewer, old, new_status, remarks)
    for submitted in submission.submitted_documents.all():
        comment = (comments or {}).get(submitted.pk, submitted.review_comment).strip()[:1000]
        if comment != submitted.review_comment:
            submitted.review_comment = comment
            submitted.save(update_fields=["review_comment"])

    org = submission.organization
    if new_status == APPROVED and org.status not in ("Active", "Inactive"):  # SSO reactivates explicitly
        org.status = "Active"
        org.save(update_fields=["status"])

    message = f"SSO update for {org.name} ({submission.cycle.academic_year}): accreditation is now '{new_status}'."
    if remarks.strip():
        message += f" Remarks: {remarks.strip()}"
    notify_org_officers(org, message, notification_type="Accreditation",
                        link=f"/accreditation/org/{org.slug}/")
    if submission.submitted_by and not org.memberships.filter(user=submission.submitted_by, status="Active").exists():
        notify(submission.submitted_by, message, notification_type="Accreditation")
    return submission


def record_event(submission, actor, from_status, to_status, remarks):
    """Append an entry to the submission's decision timeline."""
    from .models import SubmissionEvent

    SubmissionEvent.objects.create(
        submission=submission, actor=actor, from_status=from_status or "", to_status=to_status, remarks=remarks or ""
    )
