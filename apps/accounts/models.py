from django.contrib.auth.models import User
from django.db import models

from apps.core.validators import profile_image_upload_to


class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    full_name = models.CharField(max_length=150, blank=True)
    bio = models.TextField(blank=True)
    profile_image = models.ImageField(upload_to=profile_image_upload_to, blank=True, null=True)

    # The address that was confirmed. Changing User.email anywhere un-verifies the account by itself.
    verified_email = models.EmailField(blank=True, editable=False)

    class Meta:
        db_table = "profile_profile"  # kept from the former `profile` app

    def __str__(self):
        return self.user.username

    @property
    def email_is_verified(self):
        return bool(self.user.email) and self.verified_email == self.user.email.lower()


class UserSettings(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    dark_mode = models.BooleanField(default=False)
    email_notifications = models.BooleanField(default=True)
    task_reminders = models.BooleanField(default=True)

    class Meta:
        db_table = "user_settings_usersettings"  # kept from the former `user_settings` app
        verbose_name_plural = "User settings"

    def __str__(self):
        return f"Settings for {self.user.username}"
