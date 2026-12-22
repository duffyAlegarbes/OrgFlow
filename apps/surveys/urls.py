from django.urls import path

from . import views

app_name = "surveys"

urlpatterns = [
    path("", views.survey_list_view, name="list"),
    path("org/<slug:org_slug>/", views.org_surveys_view, name="org_list"),
    path("org/<slug:org_slug>/new/", views.survey_create_view, name="create"),
    path("<int:survey_id>/", views.survey_answer_view, name="answer"),
    path("<int:survey_id>/manage/", views.survey_manage_view, name="manage"),
    path("<int:survey_id>/questions/add/", views.question_add_view, name="question_add"),
    path("<int:survey_id>/status/", views.survey_status_view, name="status"),
    path("<int:survey_id>/results.csv", views.survey_csv_view, name="csv"),
    path("questions/<int:question_id>/delete/", views.question_delete_view, name="question_delete"),
]
