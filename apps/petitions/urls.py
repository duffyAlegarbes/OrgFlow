from django.urls import path

from . import views

app_name = "petitions"

urlpatterns = [
    path("", views.petition_list_view, name="list"),
    path("new/", views.petition_create_view, name="create"),
    path("<int:petition_id>/", views.petition_detail_view, name="detail"),
    path("<int:petition_id>/sign/", views.petition_sign_view, name="sign"),
    path("<int:petition_id>/review/", views.petition_review_view, name="review"),
    path("<int:petition_id>/signatures.csv", views.petition_csv_view, name="csv"),
]
