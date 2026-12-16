from .models import UserSettings


def user_preferences(request):
    """UI preferences (dark mode) for every template."""
    if request.user.is_authenticated:
        dark = UserSettings.objects.filter(user=request.user).values_list("dark_mode", flat=True).first()
        return {"is_dark_mode": bool(dark)}
    return {"is_dark_mode": False}
