from django.test import override_settings
from django.urls import reverse

from .base import OrgFlowTestCase


class PrivacyNoticeTests(OrgFlowTestCase):
    def test_public_and_linked_from_registration(self):
        url = reverse("core:privacy")
        self.assertContains(self.client.get(url), "RA 10173")
        # Once beside the consent checkbox, once in the footer.
        self.assertContains(self.client.get(reverse("accounts:register")), f'href="{url}"', count=2)

    def test_contact_address_is_configurable(self):
        url = reverse("core:privacy")
        with override_settings(PRIVACY_CONTACT_EMAIL=""):
            self.assertContains(self.client.get(url), "visit the Student Success Office")
        with override_settings(PRIVACY_CONTACT_EMAIL="dpo@example.edu"):
            self.assertContains(self.client.get(url), "mailto:dpo@example.edu")
