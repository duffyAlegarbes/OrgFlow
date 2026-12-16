import io
from datetime import timedelta

from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone

from apps.core.models import AuditLog
from apps.documents.models import Document
from apps.finance.models import FinancialTransaction
from apps.notifications.models import Notification
from apps.organizations.models import OfficerTerm, Organization, OrganizationMembership
from apps.posts.models import Post

from .base import OrgFlowTestCase


class OrganizationLifecycleTests(OrgFlowTestCase):
    def register(self, name="Robotics Guild", **extra):
        self.login(self.outsider)
        data = {"name": name, "category": "Academic", "college": "CEA", "description": "We build robots.", **extra}
        self.client.post(reverse("organizations:create"), data)
        return Organization.objects.filter(name=name).first()

    def test_new_org_is_pending_and_hidden_until_sso_approves(self):
        org = self.register()
        self.assertEqual(org.status, "Pending")
        self.assertEqual(org.college, "CEA")
        self.assertTrue(Notification.objects.filter(recipient=self.sso, notification_type="Organization").exists())

        self.login(self.member)
        self.assertNotContains(self.client.get(reverse("organizations:directory")), "title=\"Robotics Guild\"")
        self.assertEqual(self.client.get(reverse("organizations:detail", args=[org.slug])).status_code, 404)
        self.assertEqual(self.client.post(reverse("organizations:join", args=[org.slug])).status_code, 404)

        self.login(self.outsider)  # creator can still see it
        self.assertContains(self.client.get(reverse("organizations:detail", args=[org.slug])), "awaiting Student Success Office approval")

        self.login(self.sso)
        self.client.post(reverse("organizations:sso_registrations"), {"org_id": org.id, "action": "approve"})
        org.refresh_from_db()
        self.assertEqual(org.status, "Active")
        self.assertTrue(Notification.objects.filter(recipient=self.outsider, message__contains="approved").exists())
        self.assertTrue(AuditLog.objects.filter(action="org.approved", organization=org).exists())

    def test_reject_requires_remarks(self):
        org = self.register()
        self.login(self.sso)
        self.client.post(reverse("organizations:sso_registrations"), {"org_id": org.id, "action": "reject"})
        org.refresh_from_db()
        self.assertEqual(org.status, "Pending")
        self.client.post(reverse("organizations:sso_registrations"), {"org_id": org.id, "action": "reject", "remarks": "Duplicate of CES"})
        org.refresh_from_db()
        self.assertEqual(org.status, "Rejected")

    def test_student_government_cannot_be_self_registered(self):
        self.assertIsNone(self.register(name="Supreme Student Government CIT-U"))
        self.assertIsNone(self.register(name="Totally Legit Council", acronym="SSG"))

    def test_only_one_verified_ssg(self):
        self.login(self.sso)
        url = reverse("organizations:sso_registrations")
        self.client.post(url, {"org_id": self.org.id, "action": "verify_ssg"})
        self.client.post(url, {"org_id": self.other_org.id, "action": "verify_ssg"})
        self.assertEqual(list(Organization.objects.filter(is_student_government=True)), [self.other_org])

    def test_non_sso_cannot_review(self):
        org = self.register()
        self.login(self.president)
        self.client.post(reverse("organizations:sso_registrations"), {"org_id": org.id, "action": "approve"})
        org.refresh_from_db()
        self.assertEqual(org.status, "Pending")


class OfficerTermTests(OrgFlowTestCase):
    def test_role_changes_are_recorded(self):
        self.login(self.president)
        membership = OrganizationMembership.objects.get(user=self.member, organization=self.org)
        url = reverse("organizations:manage_members", args=[self.org.slug])
        self.client.post(url, {"action": "update_role", "membership_id": membership.id, "new_role": "Officer"})
        self.client.post(url, {"action": "update_role", "membership_id": membership.id, "new_role": "Member"})
        terms = OfficerTerm.objects.filter(user=self.member, organization=self.org)
        self.assertEqual(terms.count(), 1)
        self.assertIsNotNone(terms.get().ended_at)
        self.assertEqual(AuditLog.objects.filter(action="member.role_changed").count(), 2)


class SoftDeleteTests(OrgFlowTestCase):
    def test_finance_delete_is_soft_and_audited(self):
        tx = FinancialTransaction.objects.create(organization=self.org, title="Dues", transaction_type="Income",
                                                 amount=100, transaction_date=timezone.localdate(), recorded_by=self.president)
        self.login(self.president)
        self.client.post(reverse("finance:delete", args=[tx.id]))
        self.assertFalse(FinancialTransaction.objects.filter(id=tx.id).exists())
        self.assertTrue(FinancialTransaction.all_objects.filter(id=tx.id, deleted_by=self.president).exists())
        self.assertEqual(FinancialTransaction.objects.filter(organization=self.org).totals()[0], 0)
        self.assertTrue(AuditLog.objects.filter(action="finance.deleted", organization=self.org).exists())

    def test_deleting_document_keeps_submitted_package_intact(self):
        doc = self.make_doc()
        self.login(self.officer)
        self.client.post(reverse("accreditation:attach_doc", args=[self.org.slug]),
                         {"requirement_id": self.req.id, "document_id": doc.id})
        self.client.post(reverse("accreditation:submit", args=[self.org.slug]))
        self.client.post(reverse("documents:delete", args=[doc.id]))
        self.assertFalse(Document.objects.filter(id=doc.id).exists())
        self.login(self.sso)
        self.assertEqual(self.client.get(reverse("documents:download", args=[doc.id])).status_code, 200)
        self.login(self.member)
        self.assertEqual(self.client.get(reverse("documents:download", args=[doc.id])).status_code, 404)


class AnnouncementTests(OrgFlowTestCase):
    def publish(self, user, org):
        self.login(user)
        self.client.post(reverse("posts:create"), {"organization_id": org.id, "title": "General Assembly",
                                                   "content": "Friday 3PM", "post_type": "Announcement"})

    def test_org_announcement_notifies_members_only(self):
        self.publish(self.president, self.org)
        self.assertTrue(Notification.objects.filter(recipient=self.member, notification_type="Announcement").exists())
        self.assertFalse(Notification.objects.filter(recipient=self.outsider, notification_type="Announcement").exists())

    def test_ssg_announcement_reaches_everyone_and_can_pin(self):
        Organization.objects.filter(pk=self.other_org.pk).update(is_student_government=True)
        self.publish(self.other_pres, self.other_org)
        self.assertTrue(Notification.objects.filter(recipient=self.outsider, notification_type="Announcement").exists())
        post = Post.objects.get(title="General Assembly")
        self.client.post(reverse("posts:pin", args=[post.id]))
        post.refresh_from_db()
        self.assertTrue(post.is_pinned)
        self.login(self.president)  # regular org president can't pin
        self.client.post(reverse("posts:pin", args=[post.id]))
        post.refresh_from_db()
        self.assertTrue(post.is_pinned)


class ReminderCommandTests(OrgFlowTestCase):
    def test_reminds_orgs_that_have_not_submitted(self):
        self.cycle.deadline = timezone.localdate() + timedelta(days=7)
        self.cycle.save()
        call_command("send_accreditation_reminders", stdout=io.StringIO())
        self.assertTrue(Notification.objects.filter(recipient=self.president, message__contains="Reminder").exists())
        self.assertTrue(Notification.objects.filter(recipient=self.other_pres, message__contains="Reminder").exists())
