from django.contrib.auth.models import User
from django.db import models
from orgflow_config.validators import profile_image_upload_to

class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    full_name = models.CharField(max_length=150, blank=True)
    bio = models.TextField(blank=True)
    profile_image = models.ImageField(
        upload_to=profile_image_upload_to,
        blank=True,
        null=True
    )

    def __str__(self):
        return self.user.username