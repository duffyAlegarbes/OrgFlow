from datetime import timedelta

from django.urls import reverse
from django.utils import timezone

from apps.surveys.models import Question, Survey

from .base import OrgFlowTestCase


class SurveyTests(OrgFlowTestCase):
    def make(self, status=Survey.OPEN, **kw):
        survey = Survey.objects.create(organization=self.org, title="Pulse", status=status, **kw)
        self.rating = Question.objects.create(survey=survey, text="=How was it?", kind="rating")
        self.choice = Question.objects.create(survey=survey, text="Day", kind="choice", options="Mon\nTue\nTue")
        self.text = Question.objects.create(survey=survey, text="Notes", kind="text", is_required=False)
        return survey

    def answer(self, survey, rating="4", choice="Mon", **kw):
        return self.client.post(reverse("surveys:answer", args=[survey.pk]),
                                {f"q{self.rating.pk}": rating, f"q{self.choice.pk}": choice, f"q{self.text.pk}": kw.get("text", "")})

    def test_officer_builds_and_publishes(self):
        self.login(self.officer)
        self.client.post(reverse("surveys:create", args=[self.org.slug]), {"title": "S", "audience": "members", "is_anonymous": "on"})
        survey = Survey.objects.get()
        status = reverse("surveys:status", args=[survey.pk])
        add = reverse("surveys:question_add", args=[survey.pk])
        self.client.post(status, {"action": "publish"})
        self.client.post(add, {"text": "Bad", "kind": "choice", "options": "one", "is_required": "on"})
        self.assertFalse(survey.questions.exists())
        self.client.post(add, {"text": "Rate us", "kind": "rating", "is_required": "on"})
        self.client.post(status, {"action": "publish"})
        survey.refresh_from_db()
        self.assertEqual(survey.status, Survey.OPEN)
        self.client.post(add, {"text": "Late", "kind": "rating"})
        self.assertEqual(survey.questions.count(), 1)
        self.assertTrue(self.member.notifications.filter(notification_type="Survey").exists())
        self.assertFalse(self.outsider.notifications.filter(notification_type="Survey").exists())

    def test_answer_once_validated_and_anonymous(self):
        survey = self.make()
        self.login(self.member)
        self.answer(survey, rating="9")
        self.answer(survey, choice="Sunday")
        self.assertEqual(survey.responses.count(), 0)
        self.answer(survey, text="Great")
        self.answer(survey, rating="1")
        response = survey.responses.get()
        self.assertIsNone(response.user)
        self.assertEqual(response.answers[str(self.rating.pk)], "4")
        self.login(self.officer)
        for name in ("manage", "csv"):
            page = self.client.get(reverse(f"surveys:{name}", args=[survey.pk])).content.decode()
            self.assertIn("Great", page)
            self.assertNotIn("mem", page.split("<main")[-1].split("</main")[0].replace("members", ""))
        self.assertIn("'=How was it?", self.client.get(reverse("surveys:csv", args=[survey.pk])).content.decode())

    def test_audience_and_closing(self):
        members_only, public = self.make(), self.make(audience="everyone")
        expired = self.make(closes_on=timezone.localdate() - timedelta(days=1))
        draft = self.make(status=Survey.DRAFT)
        self.login(self.outsider)
        for survey, code in [(members_only, 404), (public, 200), (draft, 404)]:
            self.assertEqual(self.client.get(reverse("surveys:answer", args=[survey.pk])).status_code, code)
        self.login(self.member)
        self.assertEqual(self.client.get(reverse("surveys:list")).content.decode().count("Pulse"), 2)
        self.rating, self.choice, self.text = expired.questions.all()
        self.answer(expired)
        self.assertFalse(expired.responses.exists())

    def test_results_hidden_from_members(self):
        survey = self.make()
        for user, code in [(self.member, 404), (self.other_pres, 404), (self.officer, 200), (self.sso, 200)]:
            self.login(user)
            self.assertEqual(self.client.get(reverse("surveys:manage", args=[survey.pk])).status_code, code)
