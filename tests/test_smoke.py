"""Smoke test: seed the full demo dataset and load every page as every role."""

import io

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import override_settings

from apps.accreditation.models import AccreditationSubmission
from apps.organizations.models import Organization
from apps.projects.models import Project

from .base import TEMP_MEDIA, OrgFlowTestCase


@override_settings(DEBUG=True, MEDIA_ROOT=TEMP_MEDIA)
class SmokeTests(OrgFlowTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        call_command("seed_orgflow", password="Seed-Pass-2026!", verbosity=0, stdout=io.StringIO())

    def pages_for(self, org):
        project = Project.objects.filter(organization=org).first()
        pages = [
            "/", "/organizations/", f"/organizations/{org.slug}/", f"/organizations/{org.slug}/manage-members/",
            f"/documents/{org.slug}/", f"/projects/org/{org.slug}/", f"/finance/org/{org.slug}/",
            f"/accreditation/org/{org.slug}/", f"/kpi/org/{org.slug}/", f"/kpi/org/{org.slug}/create/",
            "/posts/", "/posts/create/", "/notifications/", "/profile/", "/settings/", "/organizations/create/",
            "/accreditation/sso/", "/accreditation/sso/cycles/", "/kpi/sso/agendas/",
        ]
        if project:
            pages.append(f"/projects/detail/{project.id}/")
        pages += [f"/accreditation/sso/review/{s.id}/" for s in AccreditationSubmission.objects.all()[:3]]
        return pages

    def test_every_page_every_role(self):
        org = Organization.objects.get(acronym="ICpEP")
        for username in ["icpep_pres", "icpep_off", "icpep_mem", "wildcat_applicant", "sso_admin", "pice_pres"]:
            self.client.force_login(User.objects.get(username=username))
            for url in self.pages_for(org):
                response = self.client.get(url)
                self.assertIn(response.status_code, (200, 302), f"{username} {url} -> {response.status_code}")
            self.client.logout()

    def test_public_pages(self):
        for url in ["/login/", "/register/", "/privacy/"]:
            self.assertEqual(self.client.get(url).status_code, 200, url)
