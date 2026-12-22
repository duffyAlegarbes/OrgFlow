from datetime import timedelta

from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone

from apps.documents.models import Document
from apps.kpi.models import KPITarget, StudentAgenda
from apps.projects.models import Project, ProjectActivity

from .base import OrgFlowTestCase, pdf_upload


class KPIEvidenceTests(OrgFlowTestCase):
    def setUp(self):
        super().setUp()
        agenda = StudentAgenda.objects.create(title="A", academic_year="2026-2027", description="d")
        self.target = KPITarget.objects.create(organization=self.org, agenda=agenda, metric_name="Seminars", target_value=4)
        self.doc = self.make_doc()

    def post(self, name, user, value=2, evidence=None):
        self.login(user)
        data = {"achieved_value": value, "evidence": evidence.pk if evidence else ""}
        response = self.client.post(reverse(f"kpi:{name}", args=[self.target.pk]), data)
        self.target.refresh_from_db()
        return response

    def test_confirm_needs_evidence_and_current_value(self):
        self.post("update", self.officer)
        self.post("confirm", self.sso)
        self.assertIsNone(self.target.confirmed_at)
        self.post("update", self.officer, evidence=self.doc)
        self.post("confirm", self.sso, value=3, evidence=self.doc)
        self.assertIsNone(self.target.confirmed_at)
        self.post("confirm", self.sso, evidence=self.doc)
        self.assertEqual(self.target.confirmed_by, self.sso)
        self.post("update", self.officer, value=3, evidence=self.doc)
        self.assertIsNone(self.target.confirmed_at)

    def test_only_sso_outside_the_org_confirms(self):
        self.post("update", self.officer, evidence=self.doc)
        self.post("confirm", self.officer, evidence=self.doc)
        self.assertIsNone(self.target.confirmed_at)
        self.org.memberships.create(user=self.sso, role="Officer", status="Active")
        self.assertEqual(self.post("confirm", self.sso, evidence=self.doc).status_code, 403)

    def test_other_orgs_documents_rejected_and_title_hidden_from_outsiders(self):
        foreign = Document.objects.create(organization=self.other_org, title="X", file=pdf_upload())
        self.post("update", self.officer, evidence=foreign)
        self.assertIsNone(self.target.evidence)
        self.post("update", self.officer, evidence=self.doc)
        url = reverse("kpi:dashboard", args=[self.org.slug])
        self.assertContains(self.client.get(url), self.doc.title)
        self.login(self.outsider)
        page = self.client.get(url)
        self.assertContains(page, "Evidence attached")
        self.assertNotContains(page, self.doc.title)


class TaskReminderTests(OrgFlowTestCase):
    def test_one_message_per_person_for_relevant_open_tasks(self):
        project = Project.objects.create(organization=self.org, title="P", description="d", status="Ongoing")

        def task(title, days, user=self.member, **kw):
            ProjectActivity.objects.create(project=project, title=title, assigned_to=user,
                                           due_date=timezone.localdate() + timedelta(days=days), **kw)
        task("Soon", 1)
        task("Late", -1)
        task("Later", 2)
        task("Finished", 0, status="Done")
        task("Gone", 0, user=self.outsider)
        task("Muted", 0, user=self.officer)
        self.officer.usersettings.task_reminders = False
        self.officer.usersettings.save()
        call_command("send_task_reminders", verbosity=0)
        message = self.member.notifications.get().message
        self.assertIn("'Soon' is due tomorrow", message)
        self.assertIn("'Late' is overdue", message)
        self.assertNotIn("Later", message)
        self.assertNotIn("Finished", message)
        self.assertFalse(self.outsider.notifications.exists() or self.officer.notifications.exists())
