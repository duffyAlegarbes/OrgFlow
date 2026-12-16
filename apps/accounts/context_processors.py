from apps.organizations.permissions import is_sso

from .models import UserSettings


def user_preferences(request):
    """UI preferences (dark mode) and role flags for every template."""
    if request.user.is_authenticated:
        dark = UserSettings.objects.filter(user=request.user).values_list("dark_mode", flat=True).first()
        return {"is_dark_mode": bool(dark), "is_sso_user": is_sso(request.user)}
    return {"is_dark_mode": False, "is_sso_user": False}
