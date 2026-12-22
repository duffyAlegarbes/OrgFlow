from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Count
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.accounts.verification import verified_email_required
from apps.core.audit import audit
from apps.reports.csv_export import csv_response

from . import services
from .forms import PetitionForm, ReviewForm
from .models import Petition


@login_required
def petition_list_view(request):
    counted = Petition.objects.annotate(signature_count=Count("signatures")).order_by("-created_at")
    public = counted.filter(status__in=(Petition.OPEN, Petition.ANSWERED))
    reviewer = services.is_reviewer(request.user)
    return render(request, "petitions/list.html", {
        "page_obj": Paginator(public, 12).get_page(request.GET.get("page")),
        "mine": counted.filter(created_by=request.user).exclude(status__in=(Petition.OPEN, Petition.ANSWERED)),
        "pending": counted.filter(status=Petition.PENDING).order_by("created_at") if reviewer else [],
        "is_reviewer": reviewer,
    })


@login_required
@verified_email_required
def petition_create_view(request):
    if not services.can_create(request.user):
        messages.error(request, f"You can have at most {services.MAX_ACTIVE_PER_STUDENT} petitions pending or open at a time.")
        return redirect("petitions:list")
    form = PetitionForm(request.POST or None)
    if request.method == "POST":
        if form.is_valid():
            petition = form.save(commit=False)
            services.submit(petition, request.user)
            audit(request, "petition.submit", petition.title)
            messages.success(request, "Petition sent for review. It opens for signatures once approved.")
            return redirect("petitions:detail", petition_id=petition.pk)
        messages.error(request, form.first_error())
    return render(request, "petitions/form.html", {"form": form})


def _visible(request, petition_id):
    petition = get_object_or_404(Petition.objects.select_related("created_by__profile", "reviewed_by"), pk=petition_id)
    reviewer = services.is_reviewer(request.user)
    public = petition.status in (Petition.OPEN, Petition.ANSWERED)
    if not (public or reviewer or petition.created_by_id == request.user.pk):
        raise Http404("Petition not found")
    return petition, reviewer


@login_required
def petition_detail_view(request, petition_id):
    petition, reviewer = _visible(request, petition_id)
    count = petition.signatures.count()
    return render(request, "petitions/detail.html", {
        "petition": petition,
        "count": count,
        "percent": min(100, count * 100 // petition.goal),
        "signed": petition.signatures.filter(user=request.user).exists(),
        "is_reviewer": reviewer,
        "can_review": reviewer and petition.created_by_id != request.user.pk,
    })


@login_required
@require_POST
@verified_email_required
def petition_sign_view(request, petition_id):
    petition, _ = _visible(request, petition_id)
    if not petition.accepts_signatures:
        messages.error(request, "This petition is not open for signatures.")
    elif request.POST.get("action") == "withdraw":
        petition.signatures.filter(user=request.user).delete()
        messages.info(request, "Your signature was removed.")
    elif services.sign(petition, request.user):
        messages.success(request, "You signed this petition.")
    else:
        messages.info(request, "You already signed this petition.")
    return redirect("petitions:detail", petition_id=petition.pk)


@login_required
@require_POST
def petition_review_view(request, petition_id):
    petition, reviewer = _visible(request, petition_id)
    if not reviewer or petition.created_by_id == request.user.pk:
        raise PermissionDenied
    form = ReviewForm(request.POST)
    if not form.is_valid():
        messages.error(request, form.first_error())
    elif services.review(petition, request.user, form.cleaned_data["action"], form.cleaned_data["response"]):
        audit(request, f"petition.{form.cleaned_data['action']}", petition.title)
        messages.success(request, "Saved, and the author was notified.")
    else:
        messages.error(request, "That action is not available for this petition.")
    return redirect("petitions:detail", petition_id=petition.pk)


@login_required
def petition_csv_view(request, petition_id):
    """Signer names are for reviewers only; everyone else sees just the count."""
    petition, reviewer = _visible(request, petition_id)
    if not reviewer:
        raise PermissionDenied
    audit(request, "export.petition", petition.title)
    return csv_response(
        f"petition-{petition.pk}", ["Name", "Username", "Signed at"],
        ((s.user.get_full_name(), s.user.username, timezone.localtime(s.signed_at).strftime("%Y-%m-%d %H:%M"))
         for s in petition.signatures.select_related("user")),
    )
