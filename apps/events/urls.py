from django.urls import path

from . import attendance, views

app_name = "events"

urlpatterns = [
    path("", views.calendar_view, name="calendar"),
    path("calendar.ics", views.calendar_ics_view, name="calendar_ics"),
    path("sso/", views.sso_queue_view, name="sso_queue"),
    path("org/<slug:org_slug>/", views.org_events_view, name="org_events"),
    path("org/<slug:org_slug>/new/", views.event_create_view, name="create"),
    path("checkin/<str:code>/", attendance.checkin_view, name="checkin"),
    path("<int:event_id>/attendance/", attendance.attendance_view, name="attendance"),
    path("<int:event_id>/attendance.csv", attendance.attendance_csv_view, name="attendance_csv"),
    path("<int:event_id>/", views.event_detail_view, name="detail"),
    path("<int:event_id>/edit/", views.event_edit_view, name="edit"),
    path("<int:event_id>/submit/", views.event_submit_view, name="submit"),
    path("<int:event_id>/cancel/", views.event_cancel_view, name="cancel"),
    path("<int:event_id>/endorse/<str:role>/", views.event_endorse_view, name="endorse"),
    path("<int:event_id>/decide/", views.event_decide_view, name="decide"),
]
