from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.db.models import Count
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from apps.core.audit import audit
from apps.notifications.services import broadcast
from apps.organizations.models import Organization
from apps.organizations.permissions import org_access
from apps.reports.csv_export import csv_response

from . import services
from .forms import AnswerForm, QuestionForm, SurveyForm
from .models import Question, Survey

MAX_QUESTIONS = 20


@login_required
def survey_list_view(request):
    return render(request, "surveys/list.html", {"surveys": services.open_surveys(request.user)})


def _officer_only(request, org):
    if not org_access(request.user, org)["is_officer"]:
        raise PermissionDenied


@login_required
def org_surveys_view(request, org_slug):
    org = get_object_or_404(Organization, slug=org_slug)
    access = org_access(request.user, org)
    if not (access["is_officer"] or access["is_sso"]):
        return redirect("surveys:list")
    return render(request, "surveys/org_list.html", {
        "org": org, "surveys": org.surveys.annotate(response_count=Count("participants")).order_by("-created_at"), **access,
    })


@login_required
def survey_create_view(request, org_slug):
    org = get_object_or_404(Organization, slug=org_slug, status="Active")
    _officer_only(request, org)
    form = SurveyForm(request.POST or None)
    if request.method == "POST":
        if form.is_valid():
            survey = form.save(commit=False)
            survey.organization, survey.created_by = org, request.user
            survey.save()
            audit(request, "survey.create", survey.title, organization=org)
            messages.success(request, "Draft created. Add your questions, then publish.")
            return redirect("surveys:manage", survey_id=survey.pk)
        messages.error(request, form.first_error())
    return render(request, "surveys/form.html", {"org": org, "form": form})


def _managed(request, survey_id, *, officer=False):
    survey = get_object_or_404(Survey.objects.select_related("organization"), pk=survey_id)
    access = org_access(request.user, survey.organization)
    if not (access["is_officer"] or access["is_sso"]):
        raise Http404("Survey not found")
    if officer and not access["is_officer"]:
        raise PermissionDenied
    return survey, access


@login_required
def survey_manage_view(request, survey_id):
    """Question editor while a draft; results once published."""
    survey, access = _managed(request, survey_id)
    if survey.status == Survey.DRAFT:
        return render(request, "surveys/edit.html", {
            "survey": survey, "questions": survey.questions.all(), "form": QuestionForm(), "is_officer": access["is_officer"],
        })
    return render(request, "surveys/results.html", {
        "survey": survey, "results": services.results(survey), "total": survey.responses.count(), "is_officer": access["is_officer"],
    })


@login_required
@require_POST
def question_add_view(request, survey_id):
    survey, _ = _managed(request, survey_id, officer=True)
    form = QuestionForm(request.POST)
    if survey.status != Survey.DRAFT:
        messages.error(request, "Questions are locked once a survey is published.")
    elif survey.questions.count() >= MAX_QUESTIONS:
        messages.error(request, f"A survey can have at most {MAX_QUESTIONS} questions.")
    elif form.is_valid():
        question = form.save(commit=False)
        question.survey = survey
        question.save()
    else:
        messages.error(request, form.first_error())
    return redirect("surveys:manage", survey_id=survey.pk)


@login_required
@require_POST
def question_delete_view(request, question_id):
    question = get_object_or_404(Question, pk=question_id)
    survey, _ = _managed(request, question.survey_id, officer=True)
    if survey.status == Survey.DRAFT:
        question.delete()
    else:
        messages.error(request, "Questions are locked once a survey is published.")
    return redirect("surveys:manage", survey_id=survey.pk)


@login_required
@require_POST
def survey_status_view(request, survey_id):
    survey, _ = _managed(request, survey_id, officer=True)
    action = request.POST.get("action")
    if action == "publish" and survey.status == Survey.DRAFT:
        if not survey.questions.exists():
            messages.error(request, "Add at least one question first.")
            return redirect("surveys:manage", survey_id=survey.pk)
        survey.status = Survey.OPEN
        survey.save(update_fields=["status"])
        org = survey.organization
        # Only the student government may notify the whole campus; other orgs notify their members.
        if survey.audience == Survey.EVERYONE and org.is_student_government:
            recipients = User.objects.filter(is_active=True)
        else:
            recipients = User.objects.filter(is_active=True, pk__in=org.memberships.filter(status="Active").values("user"))
        broadcast(recipients.exclude(pk=request.user.pk), f"{org.acronym or org.name} survey: {survey.title}", notification_type="Survey",
                  link=reverse("surveys:answer", args=[survey.pk]))
        messages.success(request, "Survey published.")
    elif action == "close" and survey.status == Survey.OPEN:
        survey.status = Survey.CLOSED
        survey.save(update_fields=["status"])
        messages.success(request, "Survey closed.")
    else:
        messages.error(request, "That action is not available.")
        return redirect("surveys:manage", survey_id=survey.pk)
    audit(request, f"survey.{action}", survey.title, organization=survey.organization)
    return redirect("surveys:manage", survey_id=survey.pk)


@login_required
def survey_answer_view(request, survey_id):
    survey = get_object_or_404(Survey.objects.select_related("organization").exclude(status=Survey.DRAFT), pk=survey_id)
    if not services.can_answer(request.user, survey):
        raise Http404("Survey not found")
    answered = survey.participants.filter(user=request.user).exists()
    form = None
    if not answered and survey.accepts_answers:
        form = AnswerForm(request.POST or None, questions=survey.questions.all())
        if request.method == "POST":
            if form.is_valid():
                if services.record_response(survey, request.user, form.cleaned_data):
                    messages.success(request, "Thank you. Your answers were sent.")
                return redirect("surveys:answer", survey_id=survey.pk)
            messages.error(request, "Please answer the required questions.")
    return render(request, "surveys/answer.html", {"survey": survey, "form": form, "answered": answered})


@login_required
def survey_csv_view(request, survey_id):
    survey, _ = _managed(request, survey_id)
    questions = list(survey.questions.all())
    audit(request, "export.survey", survey.title, organization=survey.organization)
    names = [] if survey.is_anonymous else ["Username"]
    return csv_response(
        f"survey-{survey.pk}", names + [q.text for q in questions],
        ((([r.user.username if r.user else ""] if names else []) + [r.answers.get(str(q.pk), "") for q in questions])
         for r in survey.responses.select_related("user")),
    )
