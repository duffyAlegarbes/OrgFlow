import re
from unittest import mock

from django.contrib.auth.models import User
from django.core import mail, signing
from django.core.cache import cache
from django.test import override_settings
from django.urls import reverse

from apps.accounts import verification
from apps.organizations.models import OrganizationMembership

from .base import PASSWORD, OrgFlowTestCase

PROFILE = "/profile/"


class EmailVerificationTests(OrgFlowTestCase):
    def verified(self, user):
        return verification.is_verified(User.objects.get(pk=user.pk))

    def link(self, user):
        return reverse("accounts:verify_email", args=[verification.make_token(user)])

    def test_registration_sends_a_working_link(self):
        self.client.post(reverse("accounts:register"), {
            "full_name": "New Student", "username": "newbie", "email": "Newbie@cit.edu",
            "password1": PASSWORD, "password2": PASSWORD, "privacy_consent": "on"})
        user = User.objects.get(username="newbie")
        path = re.search(r"https?://[^/]+(/\S+)", mail.outbox[-1].body).group(1)
        self.assertFalse(self.verified(user))
        self.assertRedirects(self.client.get(path), f"/login/?next={path}", fetch_redirect_response=False)
        self.login(user)
        self.client.get(path)  # opening alone must not confirm
        self.assertFalse(self.verified(user))
        self.client.post(path)
        self.assertTrue(self.verified(user))

    def test_link_rejected_for_other_account_changed_email_tampering_and_age(self):
        link = self.link(self.member)
        self.login(self.outsider)
        self.client.post(link)
        self.assertFalse(self.verified(self.member) or self.verified(self.outsider))
        self.login(self.member)
        self.client.post(link[:-3] + "xx/")
        with mock.patch.object(signing.time, "time", return_value=signing.time.time() + verification.MAX_AGE + 60):
            self.assertFalse(verification.token_matches(self.member, link.split("/")[-2]))
        User.objects.filter(pk=self.member.pk).update(email="new@cit.edu")
        self.client.post(link)
        self.assertFalse(self.verified(self.member))

    def test_changing_email_unverifies_and_sends_new_link(self):
        verification.mark_verified(self.member)
        self.assertTrue(self.verified(self.member))
        self.login(self.member)
        data = {"update_profile": "1", "full_name": "M", "bio": ""}
        self.client.post(PROFILE, {**data, "email": self.member.email})
        self.assertTrue(self.verified(self.member))
        self.assertEqual(len(mail.outbox), 0)
        self.client.post(PROFILE, {**data, "email": "other@cit.edu"})
        self.assertFalse(self.verified(self.member))
        self.assertEqual(mail.outbox[-1].to, ["other@cit.edu"])

    @override_settings(REGISTRATION_EMAIL_DOMAINS=["cit.edu"])
    def test_profile_enforces_school_domain(self):
        self.login(self.member)
        self.client.post(PROFILE, {"update_profile": "1", "full_name": "M", "bio": "", "email": "me@gmail.com"})
        self.member.refresh_from_db()
        self.assertEqual(self.member.email, "mem@cit.edu")

    def test_resend_is_throttled_and_survives_mail_outage(self):
        self.login(self.member)
        url = reverse("accounts:verify_email_send")
        self.assertEqual(self.client.get(url).status_code, 405)
        self.client.post(url)
        self.client.post(url)
        self.assertEqual(len(mail.outbox), 1)
        cache.clear()
        with mock.patch("apps.accounts.verification.send_mail", side_effect=OSError):
            self.assertEqual(self.client.post(url).status_code, 302)

    def test_requirement_is_optional(self):
        join = reverse("organizations:join", args=[self.org.slug])
        joined = OrganizationMembership.objects.filter(user=self.outsider, organization=self.org)
        self.login(self.outsider)
        with override_settings(REQUIRE_VERIFIED_EMAIL=True):
            self.assertRedirects(self.client.post(join), PROFILE)
            self.assertFalse(joined.exists())
            verification.mark_verified(self.outsider)
            self.client.post(join)
            self.assertTrue(joined.exists())
        joined.delete()
        verification.Profile.objects.update(verified_email="")
        self.client.post(join)
        self.assertTrue(joined.exists())
