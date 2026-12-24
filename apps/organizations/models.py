from django.contrib.auth.models import User
from django.db import models
from django.utils.text import slugify

from apps.core.validators import org_logo_upload_to


class Organization(models.Model):
    CATEGORY_CHOICES = [
        ('Academic', 'Academic & Professional'),
        ('Leadership', 'Student Council & Leadership'),
        ('Cultural', 'Cultural & Arts'),
        ('Sports', 'Sports & Recreation'),
        ('Special Interest', 'Special Interest & Advocacy'),
    ]

    STATUS_CHOICES = [
        ('Active', 'Active'),
        ('Pending', 'Pending Review'),
        ('Inactive', 'Inactive'),
        ('Rejected', 'Registration Rejected'),
    ]

    COLLEGE_CHOICES = [
        ('CEA', 'College of Engineering and Architecture'),
        ('CCS', 'College of Computer Studies'),
        ('CMBA', 'College of Management, Business and Accountancy'),
        ('CASE', 'College of Arts, Sciences and Education'),
        ('CNAHS', 'College of Nursing and Allied Health Sciences'),
        ('CCJ', 'College of Criminal Justice'),
        ('UNIV', 'University-wide'),
    ]

    name = models.CharField(max_length=200, unique=True, help_text="Official name of the organization")
    acronym = models.CharField(max_length=20, blank=True, help_text="e.g. SSG, CSS, HASBO")
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    category = models.CharField(max_length=50, choices=CATEGORY_CHOICES, default='Academic')
    description = models.TextField(help_text="Overview of the organization's mission and goals")
    logo = models.ImageField(upload_to=org_logo_upload_to, blank=True, null=True)
    contact_email = models.EmailField(blank=True, help_text="Official organization email for inquiries")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Pending')
    on_probation = models.BooleanField(default=False, help_text="Still active, but under SSO watch. Reason in review_remarks.")
    college = models.CharField(max_length=10, choices=COLLEGE_CHOICES, blank=True)
    is_student_government = models.BooleanField(
        default=False, help_text="Verified Supreme Student Government. Only SSO staff can set this."
    )
    review_remarks = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")

    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="created_organizations")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']
        verbose_name = "Organization"
        verbose_name_plural = "Organizations"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = self._unique_slug()
        super().save(*args, **kwargs)

    def _unique_slug(self):
        """Slug from name (or acronym); never empty, never colliding."""
        base = (slugify(self.name) or slugify(self.acronym) or "organization")[:200]
        candidate, n = base, 2
        while Organization.objects.filter(slug=candidate).exclude(pk=self.pk).exists():
            candidate = f"{base}-{n}"
            n += 1
        return candidate

    def __str__(self):
        if self.acronym:
            return f"{self.name} ({self.acronym})"
        return self.name


class OrganizationMembership(models.Model):
    ROLE_CHOICES = [
        ('President', 'President'),
        ('Officer', 'Executive Officer'),
        ('Member', 'General Member'),
        ('Adviser', 'Faculty Adviser'),
    ]

    STATUS_CHOICES = [
        ('Active', 'Active Member'),
        ('Pending', 'Pending Approval'),
        ('Rejected', 'Request Rejected'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="memberships")
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="memberships")
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='Member')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Pending')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('user', 'organization')
        indexes = [models.Index(fields=['organization', 'status'], name='orgmember_org_status_idx')]
        ordering = ['-role', 'user__username']
        verbose_name = "Organization Membership"
        verbose_name_plural = "Organization Memberships"

    def __str__(self):
        return f"{self.user.username} - {self.organization.name} ({self.role})"


def current_academic_year(today=None):
    """CIT-U academic year runs June-May, e.g. '2026-2027'."""
    from django.utils import timezone

    today = today or timezone.localdate()
    start = today.year if today.month >= 6 else today.year - 1
    return f"{start}-{start + 1}"


class OfficerTerm(models.Model):
    """History of who held which role, per academic year (officer turnover record)."""
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="officer_terms")
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="officer_terms")
    role = models.CharField(max_length=20)
    academic_year = models.CharField(max_length=20)
    started_at = models.DateTimeField(auto_now_add=True)
    ended_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-started_at"]

    def __str__(self):
        return f"{self.organization} {self.role} {self.academic_year}"


class OrganizationFollow(models.Model):
    """Lets a student receive an organization's announcements and events without joining."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="followed_orgs")
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="followers")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "organization"], name="unique_org_follow")]

    def __str__(self):
        return f"{self.user} follows {self.organization}"
