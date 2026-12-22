from collections import Counter

from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from apps.organizations.models import Organization

from .models import Participation, Question, Response, Survey


def can_answer(user, survey):
    """Whether `user` is in the survey's audience (not whether it is still open)."""
    if survey.audience == Survey.EVERYONE:
        return True
    return survey.organization.memberships.filter(user=user, status="Active").exists()


def open_surveys(user):
    """Surveys `user` can answer now and has not answered yet."""
    my_orgs = user.memberships.filter(status="Active").values("organization")
    return (
        Survey.objects.filter(status=Survey.OPEN, organization__in=Organization.objects.filter(status="Active"))
        .filter(Q(closes_on__isnull=True) | Q(closes_on__gte=timezone.localdate()))
        .filter(Q(audience=Survey.EVERYONE) | Q(organization__in=my_orgs))
        .exclude(pk__in=Participation.objects.filter(user=user).values("survey"))
        .select_related("organization")
    )


def record_response(survey, user, cleaned):
    """Save one answer sheet; returns False when the user already answered."""
    answers = {name[1:]: value for name, value in cleaned.items() if value}
    try:
        with transaction.atomic():
            Participation.objects.create(survey=survey, user=user)
            Response.objects.create(survey=survey, user=None if survey.is_anonymous else user, answers=answers)
    except IntegrityError:
        return False
    return True


def results(survey):
    sheets = list(survey.responses.values_list("answers", flat=True))
    summary = []
    for q in survey.questions.all():
        values = [s[str(q.pk)] for s in sheets if s.get(str(q.pk))]
        item = {"question": q, "count": len(values)}
        if q.kind == Question.TEXT:
            item["texts"] = values
        else:
            tally = Counter(values)
            item["bars"] = [
                {"label": c, "count": tally[c], "pct": round(tally[c] / len(values) * 100) if values else 0} for c in q.choices
            ]
            if q.kind == Question.RATING and values:
                item["average"] = round(sum(int(v) for v in values) / len(values), 1)
        summary.append(item)
    return summary
