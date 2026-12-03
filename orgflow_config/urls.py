from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/', admin.site.urls),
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

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)