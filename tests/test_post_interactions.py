from django.urls import reverse

from apps.accreditation.models import AccreditationSubmission
from apps.posts.models import Comment, Post, PostInterest

from .base import OrgFlowTestCase


class PostInteractionTests(OrgFlowTestCase):
    def setUp(self):
        super().setUp()
        self.post = Post.objects.create(organization=self.org, author=self.president, title="Fair", content="c")
        self.url = reverse("posts:detail", args=[self.post.pk])

    def test_comment_escaped_and_notifies_author(self):
        self.login(self.outsider)
        self.client.post(self.url, {"text": "<script>x</script>"})
        self.client.post(self.url, {"text": "   "})
        self.assertEqual(Comment.objects.count(), 1)
        self.assertNotContains(self.client.get(self.url), "<script>x")
        self.assertTrue(self.president.notifications.filter(link=self.url).exists())

    def test_comment_removal_rights(self):
        for user, removed in [(self.member, False), (self.other_pres, False), (self.outsider, True), (self.president, True), (self.sso, True)]:
            comment = Comment.objects.create(post=self.post, author=self.outsider, text="hi")
            self.login(user)
            self.client.post(reverse("posts:comment_delete", args=[comment.pk]))
            self.assertEqual(not Comment.objects.filter(pk=comment.pk).exists(), removed, user.username)

    def test_interest_toggles_and_feed_counts(self):
        self.login(self.outsider)
        url = reverse("posts:interest", args=[self.post.pk])
        self.client.post(url)
        for _ in range(3):
            Comment.objects.create(post=self.post, author=self.member, text="hi")
        PostInterest.objects.create(post=self.post, user=self.member)
        feed = self.client.get(reverse("posts:feed"))
        self.assertContains(feed, "Interested (2)")
        self.assertContains(feed, "Comments (3)")
        self.client.post(url)
        self.assertEqual(PostInterest.objects.count(), 1)


class CertificateTests(OrgFlowTestCase):
    def test_only_approved_and_only_members_or_sso(self):
        sub = AccreditationSubmission.objects.create(organization=self.org, cycle=self.cycle, status="Submitted")
        url = reverse("accreditation:certificate", args=[sub.pk])
        self.login(self.member)
        self.assertEqual(self.client.get(url).status_code, 404)
        sub.status = "Approved"
        sub.save()
        for user, code in [(self.member, 200), (self.sso, 200), (self.outsider, 404)]:
            self.login(user)
            self.assertEqual(self.client.get(url).status_code, code)
        self.login(self.member)
        self.assertContains(self.client.get(reverse("accreditation:org_status", args=[self.org.slug])), url)
