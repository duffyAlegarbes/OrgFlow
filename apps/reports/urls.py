from django.urls import path

from . import views

app_name = "reports"

urlpatterns = [
    path("sso/", views.sso_analytics_view, name="sso_analytics"),
    path("sso/organizations.csv", views.export_orgs_csv, name="export_orgs"),
    path("org/<slug:org_slug>/ledger.csv", views.export_ledger_csv, name="export_ledger"),
    path("org/<slug:org_slug>/roster.csv", views.export_roster_csv, name="export_roster"),
    path("org/<slug:org_slug>/kpi.csv", views.export_kpi_csv, name="export_kpi"),
]
