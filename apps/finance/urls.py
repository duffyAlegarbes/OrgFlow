from django.urls import path

from . import budgets, views

app_name = "finance"

urlpatterns = [
    path("org/<slug:org_slug>/", views.finance_ledger_view, name="ledger"),
    path("org/<slug:org_slug>/add/", views.transaction_add_view, name="add"),
    path("delete/<int:tx_id>/", views.transaction_delete_view, name="delete"),
    path("budgets/sso/", budgets.sso_budgets_view, name="sso_budgets"),
    path("budgets/org/<slug:org_slug>/", budgets.budget_list_view, name="budgets"),
    path("budgets/org/<slug:org_slug>/new/", budgets.budget_form_view, name="budget_create"),
    path("budgets/<int:budget_id>/", budgets.budget_detail_view, name="budget_detail"),
    path("budgets/<int:budget_id>/edit/", budgets.budget_edit_view, name="budget_edit"),
    path("budgets/<int:budget_id>/items/add/", budgets.item_add_view, name="item_add"),
    path("budgets/<int:budget_id>/liquidate/", budgets.liquidate_view, name="liquidate"),
    path("budgets/<int:budget_id>/endorse/", budgets.budget_endorse_view, name="budget_endorse"),
    path("budgets/<int:budget_id>/decide/", budgets.budget_decide_view, name="budget_decide"),
    path("budgets/items/<int:item_id>/delete/", budgets.item_delete_view, name="item_delete"),
    path("budgets/items/<int:item_id>/receipt/", budgets.receipt_view, name="receipt"),
]
