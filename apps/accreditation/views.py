from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.core.audit import audit
from apps.documents.models import Document
from apps.organizations.models import Organization
from apps.organizations.permissions import org_access, sso_required

from . import services
from .forms import AttachDocumentForm, CycleForm, RequirementForm
from .models import AccreditationCycle, AccreditationRequirement, AccreditationSubmission


def _active_cycle():
    return AccreditationCycle.objects.filter(is_active=True).first()


@login_required
def org_accreditation_view(request, org_slug):
    """Members and SSO can view; only officers act. Viewing never creates data."""
    org = get_object_or_404(Organization, slug=org_slug)
    access = org_access(request.user, org)
    if not (access["is_member"] or access["is_sso"]):
        messages.error(request, "Accreditation records are visible to the organization's members and the SSO only.")
        return redirect("organizations:detail", slug=org.slug)

    active_cycle = _active_cycle()
    submission = None
    requirements_data = []
    missing_mandatory = 0
    events = []

    if active_cycle:
        submission = AccreditationSubmission.objects.filter(organization=org, cycle=active_cycle).first()
        if submission is None:
            # Unsaved placeholder for display only.
            submission = AccreditationSubmission(organization=org, cycle=active_cycle, status=services.DRAFT)
        attached = {}
        if submission.pk:
            attached = {sd.requirement_id: sd for sd in submission.submitted_documents.select_related("document")}
            events = submission.events.select_related("actor")[:20]
        for req in active_cycle.requirements.all():
            submitted = attached.get(req.id)
            doc = submitted.document if submitted else None
            if req.is_mandatory and not doc:
                missing_mandatory += 1
            requirements_data.append({
                "requirement": req, "attached_doc": doc, "comment": submitted.review_comment if submitted else "",
            })

    can_edit = bool(access["is_officer"] and submission and submission.status in services.EDITABLE_STATUSES)
    if can_edit:
        documents = list(Document.objects.filter(organization=org))
        for item in requirements_data:
            category = item["requirement"].document_category
            item["choices"] = [d for d in documents if not category or d.category == category]

    return render(request, "accreditation/org_status.html", {
        "org": org,
        **access,
        "active_cycle": active_cycle,
        "submission": submission,
        "requirements_data": requirements_data,
        "missing_mandatory": missing_mandatory,
        "can_edit": can_edit,
        "can_endorse": bool(access["is_adviser"] and submission and submission.status in services.REVIEWABLE_STATUSES),
        "events": events,
    })


@login_required
@require_POST
def attach_document_view(request, org_slug):
    org = get_object_or_404(Organization, slug=org_slug)
    if not org_access(request.user, org)["is_officer"]:
        messages.error(request, "Only officers can attach accreditation documents.")
        return redirect("accreditation:org_status", org_slug=org.slug)

    active_cycle = _active_cycle()
    if not active_cycle:
        messages.error(request, "There is no active accreditation cycle.")
        return redirect("accreditation:org_status", org_slug=org.slug)

    form = AttachDocumentForm(request.POST)
    if not form.is_valid():
        messages.error(request, form.first_error())
        return redirect("accreditation:org_status", org_slug=org.slug)

    requirement = get_object_or_404(AccreditationRequirement, id=form.cleaned_data["requirement_id"], cycle=active_cycle)
    document = get_object_or_404(Document, id=form.cleaned_data["document_id"], organization=org)
    if requirement.document_category and document.category != requirement.document_category:
        messages.error(request, f"'{requirement.title}' needs a document in the category '{requirement.get_document_category_display()}'.")
        return redirect("accreditation:org_status", org_slug=org.slug)

    submission, _ = AccreditationSubmission.objects.get_or_create(
        organization=org, cycle=active_cycle, defaults={"submitted_by": request.user, "status": services.DRAFT}
    )
    if submission.status not in services.EDITABLE_STATUSES:
        messages.error(request, "Documents can't be changed while the submission is under review or decided.")
        return redirect("accreditation:org_status", org_slug=org.slug)

    submission.submitted_documents.update_or_create(requirement=requirement, defaults={"document": document, "review_comment": ""})
    messages.success(request, f"Attached '{document.title}' to '{requirement.title}'.")
    return redirect("accreditation:org_status", org_slug=org.slug)


@login_required
@require_POST
def submit_accreditation_view(request, org_slug):
    org = get_object_or_404(Organization, slug=org_slug)
    if not org_access(request.user, org)["is_officer"]:
        messages.error(request, "Only officers can submit accreditation applications.")
        return redirect("accreditation:org_status", org_slug=org.slug)

    submission = AccreditationSubmission.objects.filter(organization=org, cycle=_active_cycle()).first()
    if submission is None:
        messages.error(request, "Attach the required documents before submitting.")
        return redirect("accreditation:org_status", org_slug=org.slug)
    try:
        services.submit(submission, request.user)
    except services.TransitionError as exc:
        messages.error(request, str(exc))
    else:
        audit(request, "accreditation.submitted", org.name, organization=org, cycle=submission.cycle.academic_year)
        messages.success(request, "Accreditation application submitted to the Student Success Office!")
    return redirect("accreditation:org_status", org_slug=org.slug)


@login_required
@require_POST
def endorse_accreditation_view(request, org_slug):
    org = get_object_or_404(Organization, slug=org_slug)
    submission = get_object_or_404(AccreditationSubmission, organization=org, cycle=_active_cycle())
    if not org_access(request.user, org)["is_adviser"]:
        messages.error(request, "Only the organization's adviser can endorse its accreditation.")
        return redirect("accreditation:org_status", org_slug=org.slug)
    try:
        services.endorse(submission, request.user)
    except services.TransitionError as exc:
        messages.error(request, str(exc))
    else:
        audit(request, "accreditation.endorsed", org.name, organization=org, cycle=submission.cycle.academic_year)
        messages.success(request, "Endorsement recorded.")
    return redirect("accreditation:org_status", org_slug=org.slug)


@sso_required
def sso_dashboard_view(request):
    """SSO desk: every active organization for the cycle, including those not started."""
    active_cycle = _active_cycle()
    cycles = AccreditationCycle.objects.order_by("-start_date", "-id")
    cycle_id = request.GET.get("cycle", "").strip()
    cycle = cycles.filter(id=cycle_id).first() if cycle_id.isdigit() else active_cycle

    status_filter = request.GET.get("status", "").strip()
    search = request.GET.get("search", "").strip()

    rows = []
    counts = {}
    if cycle:
        subs = {
            s.organization_id: s
            for s in AccreditationSubmission.objects.filter(cycle=cycle).select_related("organization", "cycle", "submitted_by")
        }
        orgs = Organization.objects.filter(status__in=["Active", "Pending"]).order_by("name")
        if search:
            orgs = orgs.filter(name__icontains=search) | orgs.filter(acronym__icontains=search)
        for org in orgs:
            sub = subs.get(org.id)
            status = sub.status if sub else "Not Started"
            counts[status] = counts.get(status, 0) + 1
            if status_filter and status != status_filter:
                continue
            rows.append({"org": org, "submission": sub, "status": status})

    statuses = [("Not Started", "Not Started")] + list(AccreditationSubmission.STATUS_CHOICES)
    return render(request, "accreditation/sso_dashboard.html", {
        "active_cycle": active_cycle,
        "cycle": cycle,
        "cycles": cycles,
        "rows": rows,
        "counts": counts,
        "status_filter": status_filter,
        "search": search,
        "statuses": statuses,
    })


@sso_required
def sso_review_view(request, submission_id):
    submission = get_object_or_404(
        AccreditationSubmission.objects.select_related("organization", "cycle", "submitted_by"), id=submission_id
    )
    if request.method == "POST":
        action = request.POST.get("action", "")
        remarks = request.POST.get("remarks", "")
        try:
            comments = {
                sd_id: request.POST[f"comment_{sd_id}"]
                for sd_id in submission.submitted_documents.values_list("id", flat=True) if f"comment_{sd_id}" in request.POST
            }
            services.decide(submission, request.user, action, remarks, comments)
        except services.TransitionError as exc:
            messages.error(request, str(exc))
            return redirect("accreditation:sso_review", submission_id=submission.id)
        audit(request, f"accreditation.{action}", submission.organization.name, organization=submission.organization,
              status=submission.status, remarks=remarks)
        messages.success(request, f"{submission.organization.name}: status set to '{submission.status}'.")
        return redirect("accreditation:sso_dashboard")

    return render(request, "accreditation/sso_review.html", {
        "submission": submission,
        "submitted_docs": submission.submitted_documents.select_related("requirement", "document"),
        "events": submission.events.select_related("actor"),
        "can_decide": submission.status in services.REVIEWABLE_STATUSES,
        "missing": services.missing_mandatory_requirements(submission),
    })


@sso_required
def sso_cycles_view(request):
    """SSO: create/activate cycles and manage requirements."""
    if request.method == "POST":
        action = request.POST.get("action")

        if action == "create_cycle":
            form = CycleForm(request.POST)
            if not form.is_valid():
                messages.error(request, form.first_error())
                return redirect("accreditation:sso_cycles")
            cycle = form.save(commit=False)
            if cycle.is_active:
                AccreditationCycle.objects.update(is_active=False)
            cycle.save()
            messages.success(request, f"Accreditation Cycle '{cycle.title}' created!")

        elif action == "activate_cycle":
            cycle = get_object_or_404(AccreditationCycle, id=request.POST.get("cycle_id"))
            AccreditationCycle.objects.update(is_active=False)
            cycle.is_active = True
            cycle.save(update_fields=["is_active"])
            messages.success(request, f"'{cycle.title} ({cycle.academic_year})' is now the active accreditation cycle.")

        elif action == "add_requirement":
            cycle = get_object_or_404(AccreditationCycle, id=request.POST.get("cycle_id"))
            form = RequirementForm(request.POST)
            if not form.is_valid():
                messages.error(request, form.first_error())
                return redirect("accreditation:sso_cycles")
            AccreditationRequirement.objects.create(
                cycle=cycle, title=form.cleaned_data["req_title"], is_mandatory=form.cleaned_data["is_mandatory"],
                document_category=form.cleaned_data["document_category"],
            )
            messages.success(request, f"Added requirement '{form.cleaned_data['req_title']}' to {cycle.academic_year}.")

        elif action == "delete_requirement":
            req = get_object_or_404(AccreditationRequirement, id=request.POST.get("requirement_id"))
            if req.submitteddocument_set.exists():
                messages.error(request, f"'{req.title}' already has submitted documents and can't be deleted.")
            else:
                req.delete()
                messages.info(request, f"Removed requirement '{req.title}'.")
        else:
            messages.error(request, "Unknown action.")

        return redirect("accreditation:sso_cycles")

    cycles = AccreditationCycle.objects.prefetch_related("requirements").order_by("-start_date", "-id")
    return render(request, "accreditation/sso_cycles.html", {
        "cycles": cycles, "document_categories": Document.CATEGORY_CHOICES,
    })


@login_required
def certificate_view(request, submission_id):
    """Printable certificate of recognition for an approved submission (members and SSO)."""
    submission = get_object_or_404(
        AccreditationSubmission.objects.select_related("organization", "cycle", "reviewed_by__profile"), pk=submission_id, status="Approved"
    )
    access = org_access(request.user, submission.organization)
    if not (access["is_member"] or access["is_sso"]):
        raise Http404("Certificate not found")
    approval = submission.events.filter(to_status="Approved").order_by("-created_at").first()
    return render(request, "accreditation/certificate.html", {
        "submission": submission, "org": submission.organization, "approved_at": approval.created_at if approval else None,
    })
