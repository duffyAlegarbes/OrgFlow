from django.contrib.auth.models import User
from django.db import models

from apps.organizations.models import Organization


class Event(models.Model):
    """An activity proposal that becomes a campus calendar entry once SSO approves it."""

    DRAFT, SUBMITTED, REVISION, APPROVED, REJECTED, CANCELLED = (
        "Draft", "Submitted", "Requires Revision", "Approved", "Rejected", "Cancelled",
    )
    STATUS_CHOICES = [(s, s) for s in (DRAFT, SUBMITTED, REVISION, APPROVED, REJECTED, CANCELLED)]
    EDITABLE = (DRAFT, REVISION)

    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="events")
    title = models.CharField(max_length=200)
    description = models.TextField()
    venue = models.CharField(max_length=150)
    start = models.DateTimeField()
    end = models.DateTimeField()
    expected_attendees = models.PositiveIntegerField(default=0)
    estimated_budget = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    is_public = models.BooleanField(default=True, help_text="Show on the campus calendar once approved")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=DRAFT)

    adviser_endorsed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    adviser_endorsed_at = models.DateTimeField(null=True, blank=True)
    ssg_endorsed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    ssg_endorsed_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    remarks = models.TextField(blank=True)

    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="proposed_events")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["start"]
        indexes = [models.Index(fields=["status", "start"])]

    def __str__(self):
        return f"{self.title} ({self.organization})"

    @property
    def is_editable(self):
        return self.status in self.EDITABLE


class BlackoutDate(models.Model):
    """Dates when SSO does not approve student activities (exams, holidays)."""

    date = models.DateField(unique=True)
    reason = models.CharField(max_length=150)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="+")

    class Meta:
        ordering = ["date"]

    def __str__(self):
        return f"{self.date}: {self.reason}"
