from django.contrib.auth.models import User
from django.urls import reverse

from apps.accreditation.models import AccreditationRequirement, AccreditationSubmission
from apps.finance.models import BudgetRequest
from apps.notifications.models import Notification
from apps.organizations.models import OrganizationMembership
from apps.posts.models import Post

from .base import PASSWORD, OrgFlowTestCase


class WithAdviser(OrgFlowTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.adviser = User.objects.create_user("adviser", "adviser@cit.edu", PASSWORD)
        OrganizationMembership.objects.create(user=cls.adviser, organization=cls.org, role="Adviser", status="Active")


class AccreditationReviewTests(WithAdviser):
    def url(self, name):
        return reverse(f"accreditation:{name}", args=[self.org.slug])

    def attach(self, document):
        self.client.post(self.url("attach_doc"), {"requirement_id": self.req.pk, "document_id": document.pk})

    def submitted(self):
        self.login(self.officer)
        self.attach(self.make_doc())
        self.client.post(self.url("submit"))
        return AccreditationSubmission.objects.get()

    def test_only_the_adviser_endorses_and_resubmitting_clears_it(self):
        submission = self.submitted()
        self.assertTrue(Notification.objects.filter(recipient=self.adviser, notification_type="Accreditation").exists())
        for user in (self.officer, self.member, self.sso, self.outsider):
            self.login(user)
            self.client.post(self.url("endorse"))
            submission.refresh_from_db()
            self.assertIsNone(submission.adviser_endorsed_at, user.username)
        self.login(self.adviser)
        self.assertContains(self.client.get(self.url("org_status")), "Endorse as adviser")
        self.client.post(self.url("endorse"))
        submission.refresh_from_db()
        self.assertEqual(submission.adviser_endorsed_by, self.adviser)

        review = reverse("accreditation:sso_review", args=[submission.pk])
        self.login(self.sso)
        self.client.post(review, {"action": "revision", "remarks": "Fix it"})
        self.login(self.officer)
        self.client.post(self.url("submit"))
        submission.refresh_from_db()
        self.assertEqual((submission.status, submission.adviser_endorsed_at), ("Submitted", None))

    def test_comments_reach_officers_and_clear_when_the_document_is_replaced(self):
        submission = self.submitted()
        attached = submission.submitted_documents.get()
        self.login(self.sso)
        review = reverse("accreditation:sso_review", args=[submission.pk])
        self.client.post(review, {"action": "revision", f"comment_{attached.pk}": "Page 2 is unsigned"})
        attached.refresh_from_db()
        self.assertEqual(attached.review_comment, "", "nothing is saved when the decision is refused")
        self.client.post(review, {"action": "revision", "remarks": "See comments", f"comment_{attached.pk}": "Page 2 is unsigned"})
        self.login(self.officer)
        self.assertContains(self.client.get(self.url("org_status")), "Page 2 is unsigned")
        self.attach(self.make_doc())
        self.assertNotContains(self.client.get(self.url("org_status")), "Page 2 is unsigned")

    def test_requirement_category_is_enforced(self):
        AccreditationRequirement.objects.filter(pk=self.req.pk).update(document_category="CBL")
        self.login(self.officer)
        document = self.make_doc()  # Financial
        self.assertNotContains(self.client.get(self.url("org_status")), document.title)
        self.attach(document)
        self.assertFalse(AccreditationSubmission.objects.exists())
        document.category = "CBL"
        document.save()
        self.attach(document)
        self.assertEqual(AccreditationSubmission.objects.get().submitted_documents.count(), 1)

    def test_sso_sets_the_category(self):
        self.login(self.sso)
        data = {"action": "add_requirement", "cycle_id": self.cycle.pk, "req_title": "Plan", "document_category": "Proposal"}
        self.client.post(reverse("accreditation:sso_cycles"), data)
        self.client.post(reverse("accreditation:sso_cycles"), {**data, "req_title": "Bad", "document_category": "Nope"})
        self.assertEqual(AccreditationRequirement.objects.get(title="Plan").document_category, "Proposal")
        self.assertFalse(AccreditationRequirement.objects.filter(title="Bad").exists())


class BudgetEndorsementTests(WithAdviser):
    def test_only_the_adviser_endorses_a_waiting_request(self):
        budget = BudgetRequest.objects.create(organization=self.org, title="Expo", purpose="p", amount_requested=100, created_by=self.officer)
        url = reverse("finance:budget_endorse", args=[budget.pk])
        for user in (self.officer, self.sso, self.other_pres):
            self.login(user)
            self.client.post(url)
            budget.refresh_from_db()
            self.assertIsNone(budget.adviser_endorsed_at, user.username)
        self.login(self.adviser)
        self.client.post(url)
        budget.refresh_from_db()
        self.assertEqual(budget.adviser_endorsed_by, self.adviser)

        budget.status = BudgetRequest.REVISION
        budget.save()
        self.login(self.officer)
        self.client.post(reverse("finance:budget_edit", args=[budget.pk]), {"title": "Expo", "purpose": "p", "amount_requested": "90"})
        budget.refresh_from_db()
        self.assertEqual((budget.status, budget.adviser_endorsed_at), (BudgetRequest.SUBMITTED, None))


class StandingTests(OrgFlowTestCase):
    def act(self, action, remarks=""):
        self.login(self.sso)
        self.client.post(reverse("organizations:sso_registrations"), {"org_id": self.org.pk, "action": action, "remarks": remarks})
        self.org.refresh_from_db()

    def test_probation_needs_a_reason_and_stays_private(self):
        self.act("probation")
        self.assertFalse(self.org.on_probation)
        self.act("probation", "Late reports")
        self.assertEqual((self.org.status, self.org.on_probation), ("Active", True))
        self.assertTrue(Notification.objects.filter(recipient=self.president, message__contains="Late reports").exists())
        detail = reverse("organizations:detail", args=[self.org.slug])
        for user, visible in [(self.member, True), (self.outsider, False)]:
            self.login(user)
            self.assertIs(b"Late reports" in self.client.get(detail).content, visible)
        self.act("end_probation")
        self.assertFalse(self.org.on_probation)

    def test_inactive_org_leaves_the_directory_and_cannot_post(self):
        self.org.is_student_government = True
        self.org.save()
        self.act("deactivate", "No officers")
        self.assertEqual((self.org.status, self.org.is_student_government), ("Inactive", False))
        self.act("verify_ssg")
        self.assertFalse(self.org.is_student_government)
        self.login(self.officer)
        listed = self.client.get(reverse("organizations:directory")).context["organizations"]
        self.assertNotIn(self.org, list(listed))
        self.client.post(reverse("posts:create"), {"organization_id": self.org.pk, "title": "t", "content": "c", "post_type": "General"})
        self.assertFalse(Post.objects.exists())
        self.act("reactivate")
        self.assertEqual(self.org.status, "Active")

    def test_only_sso_changes_standing(self):
        self.login(self.president)
        self.client.post(reverse("organizations:sso_registrations"), {"org_id": self.org.pk, "action": "deactivate", "remarks": "x"})
        self.org.refresh_from_db()
        self.assertEqual(self.org.status, "Active")
