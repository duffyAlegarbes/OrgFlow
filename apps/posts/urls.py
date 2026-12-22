from django.urls import path

from . import interactions, partnerships, views

app_name = "posts"

urlpatterns = [
    path("", views.post_feed_view, name="feed"),
    path("<int:post_id>/", interactions.post_detail_view, name="detail"),
    path("<int:post_id>/interested/", interactions.post_interest_view, name="interest"),
    path("comments/<int:comment_id>/delete/", interactions.comment_delete_view, name="comment_delete"),
    path("create/", views.post_create_view, name="create"),
    path("edit/<int:post_id>/", views.post_edit_view, name="edit"),
    path("delete/<int:post_id>/", views.post_delete_view, name="delete"),
    path("pin/<int:post_id>/", views.post_pin_view, name="pin"),
    path("partnership/<int:post_id>/", partnerships.partnership_view, name="partnership"),
    path("partnership/offer/<int:offer_id>/respond/", partnerships.partnership_respond_view, name="partnership_respond"),
]
