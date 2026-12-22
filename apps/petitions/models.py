from django.contrib.auth.models import User
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone


class Petition(models.Model):
    """A student request to the student government and SSO, reviewed before it goes public."""

    PENDING, OPEN, DECLINED, ANSWERED = "Pending", "Open", "Declined", "Answered"
    STATUS_CHOICES = [(s, s) for s in (PENDING, OPEN, DECLINED, ANSWERED)]

    title = models.CharField(max_length=200)
    body = models.TextField(max_length=5000)
    goal = models.PositiveIntegerField(default=50, validators=[MinValueValidator(5), MaxValueValidator(20000)])
    closes_on = models.DateField()
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=PENDING)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="petitions")
    created_at = models.DateTimeField(auto_now_add=True)
    reviewed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    response = models.TextField(blank=True, max_length=5000, help_text="Reason if declined, official answer once answered.")
    responded_at = models.DateTimeField(null=True, blank=True)
    goal_reached_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title

    @property
    def accepts_signatures(self):
        return self.status == self.OPEN and timezone.localdate() <= self.closes_on


class Signature(models.Model):
    petition = models.ForeignKey(Petition, on_delete=models.CASCADE, related_name="signatures")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="+")
    signed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["signed_at"]
        constraints = [models.UniqueConstraint(fields=["petition", "user"], name="unique_petition_signature")]

    def __str__(self):
        return f"{self.user} signed {self.petition}"
