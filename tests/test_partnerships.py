from django.urls import reverse

from apps.posts.models import PartnershipOffer, PartnershipRequest, Post

from .base import OrgFlowTestCase


class PartnershipTests(OrgFlowTestCase):
    def setUp(self):
        super().setUp()
        self.post = Post.objects.create(organization=self.org, author=self.president, title="Joint fair", content="c", post_type="Partnership")
        self.partnership = PartnershipRequest.objects.create(post=self.post, target_category="Any Organization")
        self.url = reverse("posts:partnership", args=[self.post.pk])

    def offer(self, org=None):
        return self.client.post(self.url, {"organization_id": (org or self.other_org).pk, "message": "Count us in"})

    def test_offer_and_accept(self):
        self.login(self.other_pres)
        self.offer()
        self.offer()
        offer = PartnershipOffer.objects.get()
        self.assertTrue(self.president.notifications.filter(link=self.url).exists())
        respond = reverse("posts:partnership_respond", args=[offer.pk])
        self.client.post(respond, {"action": "accept"})
        offer.refresh_from_db()
        self.assertEqual(offer.status, "Pending", "the offering org cannot accept its own offer")
        self.login(self.officer)
        self.client.post(respond, {"action": "accept"})
        self.client.post(respond, {"action": "decline"})
        offer.refresh_from_db()
        self.assertEqual(offer.status, "Accepted")
        self.assertTrue(self.other_pres.notifications.filter(message__contains="accepted").exists())

    def test_cannot_offer_for_unrelated_or_own_org_or_when_closed(self):
        for user, org in [(self.outsider, self.other_org), (self.member, self.org), (self.president, self.org)]:
            self.login(user)
            self.offer(org)
        self.partnership.status = "Closed"
        self.partnership.save()
        self.login(self.other_pres)
        self.offer()
        self.assertFalse(PartnershipOffer.objects.exists())

    def test_offers_are_private_to_both_sides(self):
        PartnershipOffer.objects.create(request=self.partnership, organization=self.other_org, message="Secret terms")
        for user, visible in [(self.outsider, False), (self.member, False), (self.officer, True), (self.other_pres, True), (self.sso, True)]:
            self.login(user)
            self.assertEqual("Secret terms" in self.client.get(self.url).content.decode(), visible, user.username)
        self.assertContains(self.client.get(reverse("posts:feed")), self.url)
