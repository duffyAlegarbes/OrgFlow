from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from apps.accreditation.models import AccreditationSubmission, SubmissionEvent
from apps.finance.models import FinancialTransaction
from apps.kpi.models import KPITarget, StudentAgenda
from apps.notifications.models import Notification
from apps.organizations.models import Organization, OrganizationMembership
from apps.posts.models import Post
from apps.projects.models import Project, ProjectActivity

from .base import PASSWORD, OrgFlowTestCase, pdf_upload, png_bytes


class AnonymousAccessTests(OrgFlowTestCase):
    def test_protected_pages_redirect_to_login(self):
        slug = self.org.slug
        for url in ["/", "/organizations/", f"/organizations/{slug}/", f"/documents/{slug}/", f"/finance/org/{slug}/",
                    f"/accreditation/org/{slug}/", "/accreditation/sso/", "/posts/", "/notifications/", "/profile/"]:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302, url)
            self.assertIn("/login/", response["Location"], url)

    def test_private_document_not_served_from_media(self):
        doc = self.make_doc(is_public=False)
        self.assertEqual(self.client.get(f"/media/{doc.file.name}").status_code, 404)

    def test_document_filenames_are_random(self):
        doc = self.make_doc()
        self.assertNotIn("report", doc.file.name)


class GetMustNotChangeStateTests(OrgFlowTestCase):
    def test_state_changing_endpoints_reject_get(self):
        self.login(self.president)
        doc = self.make_doc()
        project = Project.objects.create(organization=self.org, title="P", description="d")
        activity = ProjectActivity.objects.create(project=project, title="A")
        post = Post.objects.create(organization=self.org, author=self.president, title="t", content="c")
        notif = Notification.objects.create(recipient=self.president, message="m")
        urls = [
            reverse("documents:delete", args=[doc.id]),
            reverse("posts:delete", args=[post.id]),
            reverse("projects:activity_toggle", args=[activity.id]),
            reverse("organizations:join", args=[self.other_org.slug]),
            reverse("organizations:leave", args=[self.org.slug]),
            reverse("notifications:mark_read", args=[notif.id]),
            reverse("notifications:mark_all_read"),
            reverse("accreditation:submit", args=[self.org.slug]),
        ]
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 405, url)
        self.assertTrue(Post.objects.filter(id=post.id).exists())
        self.assertEqual(ProjectActivity.objects.get(id=activity.id).status, "Pending")


class DocumentAccessTests(OrgFlowTestCase):
    def test_private_download_matrix(self):
        doc = self.make_doc(is_public=False)
        url = reverse("documents:download", args=[doc.id])
        for user, expected in [(self.member, 200), (self.sso, 200), (self.outsider, 404), (self.other_pres, 404)]:
            self.client.force_login(user)
            self.assertEqual(self.client.get(url).status_code, expected, user.username)

    def test_public_download_for_any_signed_in_user(self):
        doc = self.make_doc(is_public=True)
        self.login(self.outsider)
        response = self.client.get(reverse("documents:download", args=[doc.id]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")

    def test_disguised_html_upload_rejected(self):
        self.login(self.officer)
        fake = SimpleUploadedFile("evil.png", b"<html><script>alert(1)</script></html>", content_type="image/png")
        self.client.post(reverse("documents:upload", args=[self.org.slug]), {"title": "x", "category": "Other", "file": fake})
        self.assertFalse(self.org.documents.exists())

    def test_real_upload_accepted(self):
        self.login(self.officer)
        self.client.post(reverse("documents:upload", args=[self.org.slug]), {"title": "CBL", "category": "CBL", "file": pdf_upload()})
        self.assertEqual(self.org.documents.count(), 1)

    def test_member_cannot_delete(self):
        doc = self.make_doc()
        self.login(self.member)
        self.client.post(reverse("documents:delete", args=[doc.id]))
        self.assertTrue(type(doc).objects.filter(id=doc.id).exists())

    def test_fake_profile_image_rejected(self):
        self.login(self.member)
        fake = SimpleUploadedFile("me.jpg", b"not an image", content_type="image/jpeg")
        self.client.post(reverse("accounts:profile"), {"profile_image": fake})
        self.member.profile.refresh_from_db()
        self.assertFalse(self.member.profile.profile_image)

    def test_real_profile_image_accepted(self):
        self.login(self.member)
        self.client.post(reverse("accounts:profile"), {"profile_image": SimpleUploadedFile("me.png", png_bytes(), "image/png")})
        self.member.profile.refresh_from_db()
        self.assertTrue(self.member.profile.profile_image)


class AccreditationWorkflowTests(OrgFlowTestCase):
    def attach(self):
        doc = self.make_doc()
        self.client.post(reverse("accreditation:attach_doc", args=[self.org.slug]),
                         {"requirement_id": self.req.id, "document_id": doc.id})
        return AccreditationSubmission.objects.get(organization=self.org, cycle=self.cycle)

    def test_viewing_never_creates_submission(self):
        for user in (self.member, self.sso, self.president):
            self.login(user)
            self.assertEqual(self.client.get(reverse("accreditation:org_status", args=[self.org.slug])).status_code, 200)
        self.assertFalse(AccreditationSubmission.objects.exists())

    def test_non_member_cannot_view(self):
        self.login(self.outsider)
        response = self.client.get(reverse("accreditation:org_status", args=[self.org.slug]))
        self.assertEqual(response.status_code, 302)

    def test_full_workflow_rules(self):
        self.login(self.officer)
        sub = self.attach()
        self.assertEqual(sub.status, "Draft")

        self.login(self.sso)
        self.client.post(reverse("accreditation:sso_review", args=[sub.id]), {"action": "approve"})
        sub.refresh_from_db()
        self.assertEqual(sub.status, "Draft", "SSO must not approve a draft")

        self.login(self.officer)
        self.client.post(reverse("accreditation:submit", args=[self.org.slug]))
        sub.refresh_from_db()
        self.assertEqual(sub.status, "Submitted")
        self.assertTrue(Notification.objects.filter(recipient=self.sso, notification_type="Accreditation").exists())

        self.login(self.sso)
        self.client.post(reverse("accreditation:sso_review", args=[sub.id]), {"action": "revision", "remarks": ""})
        sub.refresh_from_db()
        self.assertEqual(sub.status, "Submitted", "revision requires remarks")
        self.client.post(reverse("accreditation:sso_review", args=[sub.id]), {"action": "bogus"})
        sub.refresh_from_db()
        self.assertEqual(sub.status, "Submitted")
        self.client.post(reverse("accreditation:sso_review", args=[sub.id]), {"action": "approve", "remarks": "Well done"})
        sub.refresh_from_db()
        self.assertEqual(sub.status, "Approved")
        # all officers informed, not just the submitter
        for officer in (self.president, self.officer):
            self.assertTrue(Notification.objects.filter(recipient=officer, message__contains="Approved").exists())

        self.login(self.officer)
        self.client.post(reverse("accreditation:submit", args=[self.org.slug]))
        sub.refresh_from_db()
        self.assertEqual(sub.status, "Approved", "approved packages cannot be reopened")
        self.assertEqual(SubmissionEvent.objects.filter(submission=sub).count(), 2)

    def test_staff_flag_alone_is_not_sso(self):
        self.login(self.staff_only)
        self.assertEqual(self.client.get(reverse("accreditation:sso_dashboard")).status_code, 302)
        self.login(self.sso)
        self.assertEqual(self.client.get(reverse("accreditation:sso_dashboard")).status_code, 200)


class OrganizationTests(OrgFlowTestCase):
    def test_punctuation_name_does_not_break_directory(self):
        self.login(self.outsider)
        self.client.post(reverse("organizations:create"), {"name": "Tech Club!", "category": "Academic", "description": "d"})
        self.client.post(reverse("organizations:create"), {"name": "Tech Club?", "category": "Academic", "description": "d"})
        self.client.post(reverse("organizations:create"), {"name": "!!!", "category": "Academic", "description": "d"})
        slugs = set(Organization.objects.values_list("slug", flat=True))
        self.assertIn("tech-club", slugs)
        self.assertIn("tech-club-2", slugs)
        self.assertNotIn("", slugs)
        self.assertEqual(self.client.get(reverse("organizations:directory")).status_code, 200)

    def test_last_president_cannot_be_demoted(self):
        self.login(self.president)
        membership = OrganizationMembership.objects.get(user=self.president, organization=self.org)
        self.client.post(reverse("organizations:manage_members", args=[self.org.slug]),
                         {"action": "update_role", "membership_id": membership.id, "new_role": "Member"})
        membership.refresh_from_db()
        self.assertEqual(membership.role, "President")

    def test_join_request_notifies_officers(self):
        self.login(self.outsider)
        self.client.post(reverse("organizations:join", args=[self.org.slug]))
        self.assertTrue(Notification.objects.filter(recipient=self.president, notification_type="Membership").exists())


class InputValidationTests(OrgFlowTestCase):
    def test_bad_finance_input_never_500s(self):
        self.login(self.officer)
        url = reverse("finance:add", args=[self.org.slug])
        for payload in [
            {"title": "x", "transaction_type": "Refund", "category": "Other", "amount": "10", "transaction_date": "2026-01-01"},
            {"title": "x", "transaction_type": "Income", "category": "Other", "amount": "NaN", "transaction_date": "2026-01-01"},
            {"title": "x", "transaction_type": "Income", "category": "Other", "amount": "1e20", "transaction_date": "2026-01-01"},
            {"title": "x", "transaction_type": "Income", "category": "Other", "amount": "5", "transaction_date": "not-a-date"},
        ]:
            self.assertEqual(self.client.post(url, payload).status_code, 302, payload)
        self.assertFalse(FinancialTransaction.objects.exists())

    def test_valid_finance_entry_and_totals(self):
        self.login(self.officer)
        url = reverse("finance:add", args=[self.org.slug])
        self.client.post(url, {"title": "Dues", "transaction_type": "Income", "category": "Dues", "amount": "100.50", "transaction_date": "2026-01-01"})
        self.client.post(url, {"title": "Food", "transaction_type": "Expense", "category": "Food", "amount": "40", "transaction_date": "2026-01-02"})
        self.assertEqual(FinancialTransaction.objects.filter(organization=self.org).totals(),
                         (Decimal("100.50"), Decimal("40.00"), Decimal("60.50")))

    def test_bad_project_and_kpi_input_never_500s(self):
        self.login(self.officer)
        r = self.client.post(reverse("projects:create", args=[self.org.slug]), {"title": "P", "description": "d", "status": "Draft", "budget_allocated": "abc"})
        self.assertEqual(r.status_code, 302)
        agenda = StudentAgenda.objects.create(title="A", academic_year="2026-2027", description="d")
        r = self.client.post(reverse("kpi:create", args=[self.org.slug]), {"agenda_id": agenda.id, "metric_name": "m", "target_value": "lots"})
        self.assertEqual(r.status_code, 302)
        self.assertFalse(Project.objects.exists())
        self.assertFalse(KPITarget.objects.exists())

    def test_cannot_assign_task_outside_org(self):
        self.login(self.officer)
        project = Project.objects.create(organization=self.org, title="P", description="d")
        self.client.post(reverse("projects:activity_add", args=[project.id]), {"title": "Spam", "assigned_to": self.outsider.id})
        self.assertFalse(ProjectActivity.objects.exists())
        self.assertFalse(Notification.objects.filter(recipient=self.outsider).exists())

    def test_former_officer_cannot_delete_own_post(self):
        post = Post.objects.create(organization=self.org, author=self.officer, title="t", content="c")
        OrganizationMembership.objects.filter(user=self.officer).update(role="Member")
        self.login(self.officer)
        self.client.post(reverse("posts:delete", args=[post.id]))
        self.assertTrue(Post.objects.filter(id=post.id).exists())


class LoginTests(OrgFlowTestCase):
    def test_lockout_after_repeated_failures(self):
        for _ in range(5):
            self.client.post(reverse("accounts:login"), {"username": "mem", "password": "wrong"})
        response = self.client.post(reverse("accounts:login"), {"username": "mem", "password": PASSWORD})
        self.assertEqual(response.status_code, 429)

    def test_next_is_honoured_but_not_offsite(self):
        r = self.client.post(reverse("accounts:login") + "?next=/posts/", {"username": "mem", "password": PASSWORD, "next": "/posts/"})
        self.assertEqual(r["Location"], "/posts/")
        self.client.logout()
        r = self.client.post(reverse("accounts:login"), {"username": "mem", "password": PASSWORD, "next": "https://evil.example/"})
        self.assertNotIn("evil", r["Location"])

    def test_registration_requires_email_and_consent(self):
        url = reverse("accounts:register")
        base = {"full_name": "New Student", "username": "newbie", "password1": "Sturdy-Pass-2026", "password2": "Sturdy-Pass-2026"}
        self.client.post(url, {**base, "email": "n@cit.edu"})
        self.assertFalse(Organization.objects.none().exists())
        from django.contrib.auth.models import User
        self.assertFalse(User.objects.filter(username="newbie").exists())
        self.client.post(url, {**base, "email": "n@cit.edu", "privacy_consent": "on"})
        user = User.objects.get(username="newbie")
        self.assertEqual(user.profile.full_name, "New Student")


class ImageFormatTests(OrgFlowTestCase):
    def test_tiff_is_rejected_without_being_parsed(self):
        import io

        from PIL import Image

        from apps.core.validators import _is_real_image

        for fmt, expected in [("PNG", True), ("TIFF", False)]:
            buffer = io.BytesIO()
            Image.new("L", (2, 2)).save(buffer, fmt)
            self.assertIs(_is_real_image(buffer), expected)
