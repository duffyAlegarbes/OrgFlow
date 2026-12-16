import io
import shutil
import tempfile
from datetime import date

from django.contrib.auth.models import Group, User
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from PIL import Image

from apps.accreditation.models import AccreditationCycle, AccreditationRequirement
from apps.documents.models import Document
from apps.organizations.models import Organization, OrganizationMembership
from apps.organizations.permissions import SSO_GROUP

PASSWORD = "Correct-Horse-42!"
TEMP_MEDIA = tempfile.mkdtemp(prefix="orgflow-test-media-")


def png_bytes():
    buf = io.BytesIO()
    Image.new("RGB", (4, 4), "#801D1D").save(buf, format="PNG")
    return buf.getvalue()


def pdf_upload(name="report.pdf"):
    return SimpleUploadedFile(name, b"%PDF-1.4\n%test\n", content_type="application/pdf")


@override_settings(MEDIA_ROOT=TEMP_MEDIA, USE_HTTPS=False, SECURE_SSL_REDIRECT=False)
class OrgFlowTestCase(TestCase):
    """Builds one org (ICpEP) + a second org, with every role represented."""

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)

    def setUp(self):
        cache.clear()

    @classmethod
    def setUpTestData(cls):
        def mk(name, **kw):
            return User.objects.create_user(name, f"{name}@cit.edu", PASSWORD, **kw)
        cls.president = mk("pres")
        cls.officer = mk("off")
        cls.member = mk("mem")
        cls.outsider = mk("outsider")
        cls.other_pres = mk("other_pres")
        cls.sso = mk("sso")
        cls.sso.groups.add(Group.objects.get_or_create(name=SSO_GROUP)[0])
        cls.staff_only = mk("staff_only", is_staff=True)

        cls.org = Organization.objects.create(name="Computer Engineers Society", acronym="CES", description="d", status="Active")
        cls.other_org = Organization.objects.create(name="Other Society", acronym="OS", description="d", status="Active")
        for user, role in [(cls.president, "President"), (cls.officer, "Officer"), (cls.member, "Member")]:
            OrganizationMembership.objects.create(user=user, organization=cls.org, role=role, status="Active")
        OrganizationMembership.objects.create(user=cls.other_pres, organization=cls.other_org, role="President", status="Active")

        cls.cycle = AccreditationCycle.objects.create(title="Cycle", academic_year="2026-2027", start_date=date(2026, 6, 1), is_active=True)
        cls.req = AccreditationRequirement.objects.create(cycle=cls.cycle, title="Constitution", is_mandatory=True)

    def login(self, user):
        self.client.force_login(user)

    def make_doc(self, is_public=False, uploader=None):
        return Document.objects.create(
            organization=self.org, uploaded_by=uploader or self.officer, title="Budget Plan",
            category="Financial", is_public=is_public, file=pdf_upload(),
        )
