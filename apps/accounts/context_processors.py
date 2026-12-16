from .models import UserSettings

def user_preferences(request):
    """Provides user UI preferences (like dark mode) safely across all templates."""
    if request.user.is_authenticated:
        settings_obj = UserSettings.objects.filter(user=request.user).first()
        if settings_obj:
            return {'is_dark_mode': settings_obj.dark_mode}
    return {'is_dark_mode': False}