from django.conf import settings

from apps.organizations.permissions import is_admin_viewer, is_sso

from .models import UserSettings


def user_preferences(request):
    """UI preferences (dark mode), role flags and the help address for every template."""
    common = {"support_email": settings.SUPPORT_EMAIL}
    if request.user.is_authenticated:
        try:
            dark = request.user.usersettings.dark_mode
        except UserSettings.DoesNotExist:
            dark = False
        return {**common, "is_dark_mode": bool(dark), "is_sso_user": is_sso(request.user), "is_admin_viewer": is_admin_viewer(request.user)}
    return {**common, "is_dark_mode": False, "is_sso_user": False, "is_admin_viewer": False}
