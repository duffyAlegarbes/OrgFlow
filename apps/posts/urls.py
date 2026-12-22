from django.urls import path

from . import partnerships, views

app_name = "posts"

urlpatterns = [
    path("", views.post_feed_view, name="feed"),
    path("create/", views.post_create_view, name="create"),
    path("edit/<int:post_id>/", views.post_edit_view, name="edit"),
    path("delete/<int:post_id>/", views.post_delete_view, name="delete"),
    path("pin/<int:post_id>/", views.post_pin_view, name="pin"),
    path("partnership/<int:post_id>/", partnerships.partnership_view, name="partnership"),
    path("partnership/offer/<int:offer_id>/respond/", partnerships.partnership_respond_view, name="partnership_respond"),
]
