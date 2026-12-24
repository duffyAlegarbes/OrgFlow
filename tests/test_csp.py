import re
from pathlib import Path

from django.conf import settings
from django.urls import reverse

from .base import OrgFlowTestCase


class ContentSecurityPolicyTests(OrgFlowTestCase):
    def test_pages_send_the_policy(self):
        policy = self.client.get(reverse("accounts:login"))["Content-Security-Policy"]
        self.assertIn("script-src 'self';", policy)

    def test_private_files_keep_their_stricter_policy(self):
        self.login(self.officer)
        response = self.client.get(reverse("documents:download", args=[self.make_doc().pk]))
        self.assertEqual(response["Content-Security-Policy"], "default-src 'none'; sandbox")

    def test_templates_have_no_inline_scripts(self):
        """The policy blocks these silently, so a button would just stop working."""
        inline = re.compile(r"""\son[a-z]+\s*=\s*["']|<script(?![^>]*\ssrc=)|javascript:""", re.IGNORECASE)
        found = [str(p) for p in Path(settings.BASE_DIR, "templates").rglob("*.html") if inline.search(p.read_text(encoding="utf-8"))]
        self.assertEqual(found, [])
