"""Partnership offers: officers reply for their org, the posting org accepts or declines."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from apps.core.audit import audit
from apps.notifications.services import notify_org_officers
from apps.organizations.models import OrganizationMembership
from apps.organizations.permissions import OFFICER_ROLES, get_membership, is_officer, is_sso

from .forms import PartnershipOfferForm
from .models import PartnershipOffer, PartnershipRequest


def _request(post_id):
    return get_object_or_404(PartnershipRequest.objects.select_related("post__organization"), post_id=post_id)


def _my_orgs(user, owner):
    """Other active organizations `user` can speak for."""
    memberships = OrganizationMembership.objects.filter(
        user=user, status="Active", role__in=OFFICER_ROLES, organization__status="Active"
    ).exclude(organization=owner).select_related("organization")
    return [m.organization for m in memberships]


@login_required
def partnership_view(request, post_id):
    partnership = _request(post_id)
    owner = partnership.post.organization
    can_respond = is_officer(get_membership(request.user, owner))
    my_orgs = _my_orgs(request.user, owner)

    if request.method == "POST":
        form = PartnershipOfferForm(request.POST)
        org = None
        if form.is_valid():
            org = next((o for o in my_orgs if o.pk == form.cleaned_data["organization_id"]), None)
        if not form.is_valid():
            messages.error(request, form.first_error())
        elif org is None:
            messages.error(request, "You can only send offers for an organization you are an officer of.")
        elif partnership.status != "Open":
            messages.error(request, "This partnership request is closed.")
        else:
            _, created = PartnershipOffer.objects.get_or_create(
                request=partnership, organization=org,
                defaults={"message": form.cleaned_data["message"], "created_by": request.user},
            )
            if created:
                notify_org_officers(owner, f"{org.name} offered to partner on '{partnership.post.title}'.",
                                    notification_type="Partnership", link=reverse("posts:partnership", args=[post_id]))
                audit(request, "partnership.offer", partnership.post.title, organization=org)
                messages.success(request, "Offer sent. You will be notified when they respond.")
            else:
                messages.info(request, f"{org.name} already sent an offer.")
        return redirect("posts:partnership", post_id=post_id)

    offers = partnership.offers.select_related("organization", "created_by")
    if not (can_respond or is_sso(request.user)):
        offers = offers.filter(organization__in=my_orgs)
    offers = list(offers)
    offered = {o.organization_id for o in offers}
    return render(request, "posts/partnership.html", {
        "partnership": partnership, "post": partnership.post, "owner": owner, "offers": offers,
        "can_respond": can_respond, "available_orgs": [o for o in my_orgs if o.pk not in offered],
    })


@login_required
@require_POST
def partnership_respond_view(request, offer_id):
    offer = get_object_or_404(PartnershipOffer.objects.select_related("organization", "request__post__organization"), pk=offer_id)
    post = offer.request.post
    decision = {"accept": PartnershipOffer.ACCEPTED, "decline": PartnershipOffer.DECLINED}.get(request.POST.get("action"))
    if not is_officer(get_membership(request.user, post.organization)):
        messages.error(request, "Only officers of the requesting organization can respond.")
    elif decision is None or offer.status != PartnershipOffer.PENDING:
        messages.error(request, "This offer can no longer be changed.")
    else:
        offer.status, offer.responded_by = decision, request.user
        offer.save(update_fields=["status", "responded_by"])
        notify_org_officers(offer.organization, f"{post.organization.name} {decision.lower()} your partnership offer on '{post.title}'.",
                            notification_type="Partnership", link=reverse("posts:partnership", args=[post.pk]))
        audit(request, f"partnership.{decision.lower()}", post.title, organization=post.organization, partner=offer.organization.name)
        messages.success(request, f"Offer from {offer.organization.name} {decision.lower()}.")
    return redirect("posts:partnership", post_id=post.pk)
