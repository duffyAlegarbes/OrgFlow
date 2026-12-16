from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Profile, UserSettings


@receiver(post_save, sender=User)
def create_profile_and_settings(sender, instance, created, **kwargs):
    """Every new user gets a Profile and UserSettings row."""
    if created:
        Profile.objects.get_or_create(user=instance)
        UserSettings.objects.get_or_create(user=instance)
