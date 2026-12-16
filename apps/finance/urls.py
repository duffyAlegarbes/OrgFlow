from django.urls import path

from . import views

app_name = "finance"

urlpatterns = [
    path("org/<slug:org_slug>/", views.finance_ledger_view, name="ledger"),
    path("org/<slug:org_slug>/add/", views.transaction_add_view, name="add"),
    path("delete/<int:tx_id>/", views.transaction_delete_view, name="delete"),
]
