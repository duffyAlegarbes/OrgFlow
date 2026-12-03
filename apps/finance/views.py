from decimal import Decimal, InvalidOperation
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Sum
from apps.organizations.models import Organization, OrganizationMembership
from apps.projects.models import Project
from .models import FinancialTransaction

@login_required(login_url='login:login')
def finance_ledger_view(request, org_slug):
    """Displays the organization's financial summary (Income, Expenses, Balance) and ledger."""
    org = get_object_or_404(Organization, slug=org_slug)

    membership = OrganizationMembership.objects.filter(
        user=request.user, organization=org, status='Active'
    ).first()

    if not membership:
        messages.error(request, "Only active organization members can view financial records.")
        return redirect("organizations:detail", slug=org.slug)

    is_officer = membership.role in ['President', 'Officer']

    # Base queryset for aggregations (whole organization)
    all_tx = FinancialTransaction.objects.filter(organization=org)
    total_income = all_tx.filter(transaction_type='Income').aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
    total_expenses = all_tx.filter(transaction_type='Expense').aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
    remaining_balance = total_income - total_expenses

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


@login_required(login_url='login:login')
def transaction_add_view(request, org_slug):
    """Allows officers to record an Income or Expense entry."""
    org = get_object_or_404(Organization, slug=org_slug)

    membership = OrganizationMembership.objects.filter(
        user=request.user, organization=org, status='Active', role__in=['President', 'Officer']
    ).first()

    if not membership:
        messages.error(request, "Only organization officers can record financial transactions.")
        return redirect("finance:ledger", org_slug=org.slug)

    if request.method == "POST":
        title = request.POST.get("title", "").strip()
        transaction_type = request.POST.get("transaction_type", "Expense")
        category = request.POST.get("category", "Other")
        raw_amount = request.POST.get("amount", "0")
        transaction_date = request.POST.get("transaction_date")
        project_id = request.POST.get("project_id")
        notes = request.POST.get("notes", "").strip()

        try:
            amount = Decimal(raw_amount)
        except (InvalidOperation, TypeError):
            amount = Decimal('0')

        if not title or not transaction_date or amount <= 0:
            messages.error(request, "Title, Date, and an Amount greater than 0 are required.")
            return redirect("finance:ledger", org_slug=org.slug)

        project = None
        if project_id:
            project = Project.objects.filter(id=project_id, organization=org).first()

        FinancialTransaction.objects.create(
            organization=org,
            project=project,
            transaction_type=transaction_type,
            category=category,
            title=title,
            amount=amount,
            transaction_date=transaction_date,
            notes=notes,
            recorded_by=request.user,
        )

        messages.success(request, f"{transaction_type} '{title}' (₱{amount:,.2f}) recorded!")

    return redirect("finance:ledger", org_slug=org.slug)


@login_required(login_url='login:login')
def transaction_delete_view(request, tx_id):
    """Allows President or the recording officer to delete a financial record."""
    tx = get_object_or_404(FinancialTransaction, id=tx_id)
    org = tx.organization

    membership = OrganizationMembership.objects.filter(
        user=request.user, organization=org, status='Active'
    ).first()

    can_delete = membership and (
        membership.role == 'President' or
        (membership.role == 'Officer' and tx.recorded_by == request.user)
    )

    if not can_delete:
        messages.error(request, "You do not have permission to delete this record.")
        return redirect("finance:ledger", org_slug=org.slug)

    if request.method == "POST":
        tx_title = tx.title
        tx.delete()
        messages.info(request, f"Removed transaction '{tx_title}'.")

    return redirect("finance:ledger", org_slug=org.slug)