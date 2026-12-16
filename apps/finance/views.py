from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.core.audit import audit
from apps.organizations.models import Organization
from apps.organizations.permissions import get_membership, is_president, org_access
from apps.projects.models import Project

from .forms import TransactionForm
from .models import FinancialTransaction


@login_required
def finance_ledger_view(request, org_slug):
    """Displays the organization's financial summary (Income, Expenses, Balance) and ledger."""
    org = get_object_or_404(Organization, slug=org_slug)

    access = org_access(request.user, org)
    if not (access["is_member"] or access["is_sso"]):
        # Transparency: any signed-in student sees totals, never line items.
        income, expenses, balance = FinancialTransaction.objects.filter(organization=org).totals()
        return render(request, "finance/summary.html", {
            "org": org, "total_income": income, "total_expenses": expenses, "remaining_balance": balance,
        })
    membership = access["membership"]
    is_officer = access["is_officer"]

    # Base queryset for aggregations (whole organization) - single query
    all_tx = FinancialTransaction.objects.filter(organization=org)
    total_income, total_expenses, remaining_balance = all_tx.totals()

    # Filtered queryset for table display
    transactions = all_tx.select_related('project', 'recorded_by', 'recorded_by__profile')
    tx_type = request.GET.get('type', '').strip()
    category = request.GET.get('category', '').strip()

    if tx_type:
        transactions = transactions.filter(transaction_type=tx_type)
    if category:
        transactions = transactions.filter(category=category)

    org_projects = Project.objects.filter(organization=org).order_by('-created_at')

    return render(request, "finance/ledger.html", {
        "org": org,
        "membership": membership,
        "is_officer": is_officer,
        "transactions": transactions,
        "total_income": total_income,
        "total_expenses": total_expenses,
        "remaining_balance": remaining_balance,
        "org_projects": org_projects,
        "tx_types": FinancialTransaction.TYPE_CHOICES,
        "categories": FinancialTransaction.CATEGORY_CHOICES,
        "selected_type": tx_type,
        "selected_category": category,
    })


@login_required
def transaction_add_view(request, org_slug):
    """Allows officers to record an Income or Expense entry."""
    org = get_object_or_404(Organization, slug=org_slug)

    if not org_access(request.user, org)["is_officer"]:
        messages.error(request, "Only organization officers can record financial transactions.")
        return redirect("finance:ledger", org_slug=org.slug)

    if request.method == "POST":
        form = TransactionForm(request.POST)
        if not form.is_valid():
            messages.error(request, form.first_error())
            return redirect("finance:ledger", org_slug=org.slug)
        tx = form.save(commit=False)
        tx.organization = org
        tx.recorded_by = request.user
        project_id = form.cleaned_data.get("project_id")
        tx.project = Project.objects.filter(id=project_id, organization=org).first() if project_id else None
        tx.save()
        audit(request, "finance.recorded", tx.title, organization=org, type=tx.transaction_type, amount=tx.amount)
        messages.success(request, f"{tx.transaction_type} '{tx.title}' (₱{tx.amount:,.2f}) recorded!")

    return redirect("finance:ledger", org_slug=org.slug)


@login_required
@require_POST
def transaction_delete_view(request, tx_id):
    """Allows President or the recording officer to delete a financial record."""
    tx = get_object_or_404(FinancialTransaction, id=tx_id)
    org = tx.organization

    membership = get_membership(request.user, org)
    can_delete = is_president(membership) or (
        membership is not None and membership.role == 'Officer' and tx.recorded_by_id == request.user.id
    )

    if not can_delete:
        messages.error(request, "You do not have permission to delete this record.")
        return redirect("finance:ledger", org_slug=org.slug)

    tx_title = tx.title
    tx.soft_delete(request.user)
    audit(request, "finance.deleted", tx_title, organization=org, type=tx.transaction_type, amount=tx.amount)
    messages.info(request, f"Removed transaction '{tx_title}'.")

    return redirect("finance:ledger", org_slug=org.slug)
