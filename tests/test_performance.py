"""Query-count regression tests: list pages must not issue a query per row."""
from django.contrib.auth.models import User
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.organizations.models import Organization, OrganizationMembership
from apps.posts.models import Post

from .base import OrgFlowTestCase


class QueryBudgetTests(OrgFlowTestCase):
    def queries(self, url):
        with CaptureQueriesContext(connection) as ctx:
            self.assertEqual(self.client.get(url).status_code, 200)
        return len(ctx.captured_queries)

    def assertFlat(self, url, grow):
        before = self.queries(url)
        grow()
        self.assertEqual(self.queries(url), before, f"{url} issues queries per row")

    def _users(self, n, prefix):
        return [User.objects.create_user(f"{prefix}{i}", f"{prefix}{i}@cit.edu", "x") for i in range(n)]

    def test_documents_list_flat(self):
        self.login(self.president)
        self.make_doc()

        def grow():
            for u in self._users(4, "up"):
                OrganizationMembership.objects.create(user=u, organization=self.org, role="Officer", status="Active")
                self.make_doc(uploader=u)
        self.assertFlat(reverse("documents:list", args=[self.org.slug]), grow)

    def test_org_detail_roster_flat(self):
        self.login(self.president)

        def grow():
            for u in self._users(5, "m"):
                OrganizationMembership.objects.create(user=u, organization=self.org, role="Member", status="Active")
        self.assertFlat(reverse("organizations:detail", args=[self.org.slug]), grow)

    def test_directory_flat(self):
        self.login(self.member)

        def grow():
            for i in range(5):
                Organization.objects.create(name=f"Club {i}", acronym=f"C{i}", description="d", status="Active")
        self.assertFlat(reverse("organizations:directory"), grow)

    def test_feed_flat(self):
        self.login(self.member)
        Post.objects.create(organization=self.org, author=self.president, title="t", content="c")

        def grow():
            for u in self._users(4, "au"):
                OrganizationMembership.objects.create(user=u, organization=self.other_org, role="Officer", status="Active")
                Post.objects.create(organization=self.other_org, author=u, title="t", content="c")
        self.assertFlat(reverse("posts:feed"), grow)

    def test_sso_desk_flat(self):
        self.login(self.sso)

        def grow():
            for i in range(5):
                Organization.objects.create(name=f"Club {i}", acronym=f"C{i}", description="d", status="Active")
        self.assertFlat(reverse("accreditation:sso_dashboard"), grow)

    def test_home_query_budget(self):
        self.login(self.president)
        self.assertLessEqual(self.queries(reverse("core:home")), 8)
