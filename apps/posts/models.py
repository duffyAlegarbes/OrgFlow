from django.contrib.auth.models import User
from django.db import models

from apps.organizations.models import Organization


class Post(models.Model):
    POST_TYPE_CHOICES = [
        ('Announcement', 'Official Announcement'),
        ('Event', 'Event Update'),
        ('Partnership', 'Partnership Request'),
        ('General', 'General Post'),
    ]

    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name='posts')
    author = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='posts')
    title = models.CharField(max_length=200)
    content = models.TextField()
    post_type = models.CharField(max_length=30, choices=POST_TYPE_CHOICES, default='General')
    is_pinned = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-is_pinned', '-created_at']
        indexes = [models.Index(fields=['-created_at'])]

    def __str__(self):
        return f"{self.title} - {self.organization.name}"

class PartnershipRequest(models.Model):
    STATUS_CHOICES = [
        ('Open', 'Open for Collaboration'),
        ('Closed', 'Closed'),
    ]

    post = models.OneToOneField(Post, on_delete=models.CASCADE, related_name='partnership_details')
    target_category = models.CharField(max_length=50)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Open')

    def __str__(self):
        return f"Partnership: {self.post.title} ({self.status})"


class PartnershipOffer(models.Model):
    """An organization's reply to another organization's partnership request."""

    PENDING, ACCEPTED, DECLINED = "Pending", "Accepted", "Declined"
    STATUS_CHOICES = [(s, s) for s in (PENDING, ACCEPTED, DECLINED)]

    request = models.ForeignKey(PartnershipRequest, on_delete=models.CASCADE, related_name="offers")
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="partnership_offers")
    message = models.TextField()
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=PENDING)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="+")
    responded_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["request", "organization"], name="unique_partnership_offer")]

    def __str__(self):
        return f"{self.organization} -> {self.request.post.title} ({self.status})"


class PostInterest(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="interests")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="+")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["post", "user"], name="unique_post_interest")]

    def __str__(self):
        return f"{self.user} is interested in {self.post}"


class Comment(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name="+")
    text = models.TextField(max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.author} on {self.post}"
