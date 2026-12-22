import uuid

from django.contrib.auth.models import User
from django.db import models
from django.utils import timezone

from apps.organizations.models import Organization


class Survey(models.Model):
    DRAFT, OPEN, CLOSED = "Draft", "Open", "Closed"
    STATUS_CHOICES = [(s, s) for s in (DRAFT, OPEN, CLOSED)]
    MEMBERS, EVERYONE = "members", "everyone"
    AUDIENCE_CHOICES = [(MEMBERS, "Our members only"), (EVERYONE, "All students")]

    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="surveys")
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    audience = models.CharField(max_length=10, choices=AUDIENCE_CHOICES, default=MEMBERS)
    is_anonymous = models.BooleanField(default=True)
    closes_on = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=DRAFT)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.title} ({self.organization})"

    @property
    def accepts_answers(self):
        return self.status == self.OPEN and (self.closes_on is None or timezone.localdate() <= self.closes_on)


class Question(models.Model):
    RATING, CHOICE, TEXT = "rating", "choice", "text"
    KIND_CHOICES = [(RATING, "Rating 1 to 5"), (CHOICE, "Pick one"), (TEXT, "Written answer")]

    survey = models.ForeignKey(Survey, on_delete=models.CASCADE, related_name="questions")
    text = models.CharField(max_length=300)
    kind = models.CharField(max_length=10, choices=KIND_CHOICES, default=RATING)
    options = models.TextField(blank=True, help_text="One option per line")
    is_required = models.BooleanField(default=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.text

    @property
    def choices(self):
        if self.kind == self.RATING:
            return ["1", "2", "3", "4", "5"]
        return list(dict.fromkeys(line.strip() for line in self.options.splitlines() if line.strip()))


class Participation(models.Model):
    """Who has answered. Kept apart from the answers so anonymous surveys hold no name next to them."""

    survey = models.ForeignKey(Survey, on_delete=models.CASCADE, related_name="participants")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="+")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["survey", "user"], name="unique_survey_participation")]

    def __str__(self):
        return f"{self.user} answered {self.survey}"


class Response(models.Model):
    """One answer sheet. `user` is empty for anonymous surveys; random ids and no timestamp avoid matching by order."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    survey = models.ForeignKey(Survey, on_delete=models.CASCADE, related_name="responses")
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    answers = models.JSONField(default=dict)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"Response to {self.survey}"
