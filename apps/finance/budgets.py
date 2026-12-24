"""Budget requests and liquidation: officers request and account for funds, SSO decides."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Sum
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from apps.core.audit import audit
from apps.core.files import private_file_response
from apps.notifications.services import notify_advisers, notify_org_officers, notify_sso
from apps.organizations.models import Organization
from apps.organizations.permissions import org_access, sso_required

from .forms import BudgetDecisionForm, BudgetRequestForm, LiquidationItemForm
from .models import BudgetRequest, LiquidationItem

# action -> (status it applies to, resulting status, remarks required)
DECISIONS = {
    "approve": (BudgetRequest.SUBMITTED, BudgetRequest.APPROVED, False),
    "revision": (BudgetRequest.SUBMITTED, BudgetRequest.REVISION, True),
    "reject": (BudgetRequest.SUBMITTED, BudgetRequest.REJECTED, True),
    "close": (BudgetRequest.LIQUIDATING, BudgetRequest.CLOSED, False),
    "return": (BudgetRequest.LIQUIDATING, BudgetRequest.APPROVED, True),
}


def _access(user, org):
    access = org_access(user, org)
    access["can_view"] = access["is_sso"] or access["is_officer"] or access["is_adviser"]
    return access


def _budget(request, budget_id, *, officer=False):
    related = ("organization", "event", "created_by", "reviewed_by", "adviser_endorsed_by")
    budget = get_object_or_404(BudgetRequest.objects.select_related(*related), pk=budget_id)
    access = _access(request.user, budget.organization)
    if not access["can_view"]:
        raise Http404("Budget request not found")
    if officer and not access["is_officer"]:
        raise PermissionDenied
    return budget, access


def _url(budget):
    return reverse("finance:budget_detail", args=[budget.pk])


@login_required
def budget_list_view(request, org_slug):
    org = get_object_or_404(Organization, slug=org_slug)
    access = _access(request.user, org)
    if not access["can_view"]:
        messages.error(request, "Budget requests are visible to officers, the adviser and SSO.")
        return redirect("finance:ledger", org_slug=org.slug)
    budgets = org.budget_requests.annotate(total=Sum("items__amount")).order_by("-created_at")
    return render(request, "finance/budgets.html", {"org": org, "budgets": budgets, **access})


@login_required
def budget_form_view(request, org_slug, budget=None):
    org = get_object_or_404(Organization, slug=org_slug, status="Active")
    if not org_access(request.user, org)["is_officer"]:
        raise PermissionDenied
    form = BudgetRequestForm(request.POST or None, instance=budget, organization=org)
    if request.method == "POST":
        if form.is_valid():
            obj = form.save(commit=False)
            obj.organization = org
            obj.created_by = obj.created_by or request.user
            obj.status = BudgetRequest.SUBMITTED
            obj.clear_endorsement()
            obj.save()
            notify_sso(f"{org.name} requested ₱{obj.amount_requested:,.2f}: {obj.title}.", notification_type="Budget", link=_url(obj))
            notify_advisers(org, f"Please review {org.name}'s budget request: {obj.title}.", notification_type="Budget", link=_url(obj))
            audit(request, "budget.submit", obj.title, organization=org, amount=obj.amount_requested)
            messages.success(request, "Budget request sent to SSO.")
            return redirect("finance:budget_detail", budget_id=obj.pk)
        messages.error(request, form.first_error())
    return render(request, "finance/budget_form.html", {"org": org, "form": form, "budget": budget})


@login_required
def budget_edit_view(request, budget_id):
    budget, _ = _budget(request, budget_id, officer=True)
    if budget.status != BudgetRequest.REVISION:
        messages.error(request, "Only requests returned for revision can be edited.")
        return redirect("finance:budget_detail", budget_id=budget.pk)
    return budget_form_view(request, budget.organization.slug, budget=budget)


@login_required
def budget_detail_view(request, budget_id):
    budget, access = _budget(request, budget_id)
    items = list(budget.items.all())
    spent = sum(i.amount for i in items)
    can_decide = access["is_sso"] and not access["is_officer"]
    return render(request, "finance/budget_detail.html", {
        "budget": budget, "org": budget.organization, "items": items, "spent": spent,
        "remaining": (budget.amount_approved or 0) - spent,
        "can_liquidate": access["is_officer"] and budget.status == BudgetRequest.APPROVED,
        "can_edit": access["is_officer"] and budget.status == BudgetRequest.REVISION,
        "can_endorse": access["is_adviser"] and budget.status == BudgetRequest.SUBMITTED,
        "review_request": can_decide and budget.status == BudgetRequest.SUBMITTED,
        "review_liquidation": can_decide and budget.status == BudgetRequest.LIQUIDATING,
        "item_form": LiquidationItemForm(),
    })


def _require_open_liquidation(request, budget):
    if budget.status == BudgetRequest.APPROVED:
        return True
    messages.error(request, "Receipts can only be changed while the budget is approved and not yet submitted for liquidation.")
    return False


@login_required
@require_POST
def item_add_view(request, budget_id):
    budget, _ = _budget(request, budget_id, officer=True)
    if _require_open_liquidation(request, budget):
        form = LiquidationItemForm(request.POST, request.FILES)
        if form.is_valid():
            item = form.save(commit=False)
            item.budget, item.added_by = budget, request.user
            item.save()
            audit(request, "budget.item_add", item.description, organization=budget.organization, amount=item.amount)
            messages.success(request, "Expense added.")
        else:
            messages.error(request, form.first_error())
    return redirect("finance:budget_detail", budget_id=budget.pk)


@login_required
@require_POST
def item_delete_view(request, item_id):
    item = get_object_or_404(LiquidationItem, pk=item_id)
    budget, _ = _budget(request, item.budget_id, officer=True)
    if _require_open_liquidation(request, budget):
        audit(request, "budget.item_delete", item.description, organization=budget.organization, amount=item.amount)
        item.receipt.delete(save=False)
        item.delete()
        messages.info(request, "Expense removed.")
    return redirect("finance:budget_detail", budget_id=budget.pk)


@login_required
def receipt_view(request, item_id):
    item = get_object_or_404(LiquidationItem, pk=item_id)
    _budget(request, item.budget_id)
    return private_file_response(item.receipt, f"Receipt - {item.description}", inline=True)


@login_required
@require_POST
def liquidate_view(request, budget_id):
    budget, _ = _budget(request, budget_id, officer=True)
    if _require_open_liquidation(request, budget):
        if not budget.items.exists():
            messages.error(request, "Add at least one expense with a receipt first.")
        else:
            budget.status = BudgetRequest.LIQUIDATING
            budget.save()
            notify_sso(f"{budget.organization.name} submitted liquidation for '{budget.title}'.",
                       notification_type="Budget", link=_url(budget))
            audit(request, "budget.liquidate", budget.title, organization=budget.organization, spent=budget.spent())
            messages.success(request, "Liquidation sent to SSO.")
    return redirect("finance:budget_detail", budget_id=budget.pk)


@login_required
@require_POST
def budget_endorse_view(request, budget_id):
    budget, access = _budget(request, budget_id)
    if not access["is_adviser"]:
        messages.error(request, "Only the organization's adviser can endorse its budget requests.")
    elif budget.status != BudgetRequest.SUBMITTED:
        messages.error(request, "Only requests waiting for the SSO's decision can be endorsed.")
    else:
        budget.endorse(request.user)
        notify_sso(f"'{budget.title}' ({budget.organization.name}) was endorsed by the adviser.",
                   notification_type="Budget", link=_url(budget), email=False)
        audit(request, "budget.endorse", budget.title, organization=budget.organization)
        messages.success(request, "Endorsement recorded.")
    return redirect("finance:budget_detail", budget_id=budget.pk)


@sso_required
@require_POST
def budget_decide_view(request, budget_id):
    budget, access = _budget(request, budget_id)
    if access["is_officer"]:
        messages.error(request, "You are an officer of this organization, so another SSO reviewer must decide.")
        return redirect("finance:budget_detail", budget_id=budget.pk)
    form = BudgetDecisionForm(request.POST)
    if not form.is_valid():
        messages.error(request, form.first_error())
        return redirect("finance:budget_detail", budget_id=budget.pk)
    action, remarks = form.cleaned_data["action"], form.cleaned_data["remarks"].strip()
    applies_to, result, needs_remarks = DECISIONS[action]
    if budget.status != applies_to:
        messages.error(request, "That action no longer applies to this request.")
    elif needs_remarks and not remarks:
        messages.error(request, "Remarks are required when returning or rejecting.")
    else:
        if action == "approve":
            budget.amount_approved = form.cleaned_data["amount_approved"] or budget.amount_requested
        budget.status, budget.remarks, budget.reviewed_by = result, remarks, request.user
        budget.save()
        label = "returned your liquidation of" if action == "return" else f"set to '{result}' your budget request"
        notify_org_officers(budget.organization, f"SSO {label} '{budget.title}'." + (f" Remarks: {remarks}" if remarks else ""),
                            notification_type="Budget", link=_url(budget))
        audit(request, f"budget.{action}", budget.title, organization=budget.organization, status=result, approved=budget.amount_approved)
        messages.success(request, f"{budget.title}: {result}.")
        return redirect("finance:sso_budgets")
    return redirect("finance:budget_detail", budget_id=budget.pk)


@sso_required
def sso_budgets_view(request):
    budgets = BudgetRequest.objects.select_related("organization").annotate(total=Sum("items__amount"))
    return render(request, "finance/sso_budgets.html", {
        "to_review": budgets.filter(status__in=[BudgetRequest.SUBMITTED, BudgetRequest.LIQUIDATING]).order_by("created_at"),
        "unliquidated": budgets.filter(status=BudgetRequest.APPROVED).order_by("created_at"),
        "closed": budgets.filter(status=BudgetRequest.CLOSED).order_by("-created_at")[:15],
    })
