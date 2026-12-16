from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve

urlpatterns = [
    path(settings.ADMIN_URL, admin.site.urls),
    path('login/', include('apps.login.urls')),
    path('register/', include('apps.register.urls')),
    path('profile/', include('apps.profile.urls')),
    path('settings/', include('apps.user_settings.urls')),
    path('organizations/', include('apps.organizations.urls')),
    path('documents/', include('apps.documents.urls')),
    path('projects/', include('apps.projects.urls')),
    path('accreditation/', include('apps.accreditation.urls')),
    path('kpi/', include('apps.kpi.urls')),
    path('posts/', include('apps.posts.urls')),
    path('notifications/', include('apps.notifications.urls')),
    path('finance/', include('apps.finance.urls')),
    path('', include('apps.home.urls')),
]

# Only non-sensitive media (logos, avatars) is publicly served.
# Organization documents are streamed exclusively through documents:download,
# which enforces membership / SSO / is_public checks.
urlpatterns += [
    re_path(
        r'^media/(?P<path>(?:org_logos|profile)/[^/]+)$',
        serve,
        {'document_root': settings.MEDIA_ROOT},
    ),
]
