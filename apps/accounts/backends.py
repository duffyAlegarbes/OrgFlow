from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend


class OrgFlowBackend(ModelBackend):
    """ModelBackend that loads the profile and settings with the session user.

    Every page renders the avatar, name and dark-mode preference, so joining
    them here saves two queries per request.
    """

    def get_user(self, user_id):
        UserModel = get_user_model()
        try:
            user = UserModel._default_manager.select_related("profile", "usersettings").get(pk=user_id)
        except UserModel.DoesNotExist:
            return None
        return user if self.user_can_authenticate(user) else None
