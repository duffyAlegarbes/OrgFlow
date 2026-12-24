from django.contrib.auth.models import User
from django.db import models

from apps.core.models import AdviserEndorsable
from apps.documents.models import Document
from apps.organizations.models import Organization


class AccreditationCycle(models.Model):
    academic_year = models.CharField(max_length=20, help_text="e.g. 2024-2025")
    title = models.CharField(max_length=150)
    start_date = models.DateField()
    deadline = models.DateField(null=True, blank=True, help_text="Submission deadline for organizations")
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.title} ({self.academic_year})"

class AccreditationRequirement(models.Model):
    cycle = models.ForeignKey(AccreditationCycle, on_delete=models.CASCADE, related_name='requirements')
    title = models.CharField(max_length=150)
    is_mandatory = models.BooleanField(default=True)
    document_category = models.CharField(max_length=50, choices=Document.CATEGORY_CHOICES, blank=True,
                                         help_text="Only documents of this category can be attached. Empty accepts any.")

    def __str__(self):
        return f"{self.title} [{self.cycle.academic_year}]"

class AccreditationSubmission(AdviserEndorsable):
    STATUS_CHOICES = [
        ('Draft', 'Draft'),
        ('Submitted', 'Submitted'),
        ('Under Review', 'Under Review'),
        ('Requires Revision', 'Requires Revision'),
        ('Approved', 'Approved'),
        ('Rejected', 'Rejected'),
    ]

    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name='accreditation_submissions')
    cycle = models.ForeignKey(AccreditationCycle, on_delete=models.CASCADE, related_name='submissions')
    submitted_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='accreditation_submissions')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Draft')
    reviewed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='reviewed_submissions')
    remarks = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['organization', 'cycle'], name='unique_submission_per_org_cycle'),
        ]

    def __str__(self):
        return f"{self.organization.name} - {self.cycle.academic_year} ({self.status})"

class SubmittedDocument(models.Model):
    submission = models.ForeignKey(AccreditationSubmission, on_delete=models.CASCADE, related_name='submitted_documents')
    requirement = models.ForeignKey(AccreditationRequirement, on_delete=models.CASCADE)
    document = models.ForeignKey(Document, on_delete=models.PROTECT)
    review_comment = models.TextField(blank=True, max_length=1000)

    def __str__(self):
        return f"{self.submission.organization.name} - {self.requirement.title}"

class SubmissionEvent(models.Model):
    """Immutable timeline of every status change on a submission."""
    submission = models.ForeignKey(AccreditationSubmission, on_delete=models.CASCADE, related_name='events')
    actor = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='+')
    from_status = models.CharField(max_length=20, blank=True)
    to_status = models.CharField(max_length=20)
    remarks = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-id']

    def __str__(self):
        return f"{self.submission} {self.from_status} -> {self.to_status}"
