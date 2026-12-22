from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import F
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from apps.notifications.services import notify
from apps.organizations.models import Organization, OrganizationMembership
from apps.organizations.permissions import org_access

from .forms import ActivityForm, ProjectForm
from .models import Project, ProjectActivity
from .services import my_tasks


@login_required
def project_list_view(request, org_slug):
    """Lists all projects for an organization filtered by status."""
    org = get_object_or_404(Organization, slug=org_slug)
    access = org_access(request.user, org)
    status_filter = request.GET.get("status", "").strip()
    projects = Project.objects.filter(organization=org)
    if status_filter:
        projects = projects.filter(status=status_filter)
    return render(request, "projects/list.html", {
        "org": org,
        "projects": projects.order_by("-created_at"),
        **access,
        "status_filter": status_filter,
        "statuses": Project.STATUS_CHOICES,
        "total_projects": projects.count(),
    })


@login_required
def project_detail_view(request, project_id):
    """Project with activities, progress and spending."""
    project = get_object_or_404(Project.objects.select_related("organization"), id=project_id)
    org = project.organization
    access = org_access(request.user, org)

    active_members = (
        OrganizationMembership.objects.filter(organization=org, status="Active").select_related("user", "user__profile")
        if access["is_officer"] else OrganizationMembership.objects.none()
    )
    activities = list(project.activities.all().select_related("assigned_to", "assigned_to__profile"))
    total_activities = len(activities)
    completed_activities = sum(1 for a in activities if a.status == "Done")
    progress_percentage = int(completed_activities / total_activities * 100) if total_activities else 0
    _, project_spent, _ = project.transactions.all().totals()

    return render(request, "projects/detail.html", {
        "project": project,
        "org": org,
        **access,
        "activities": activities,
        "active_members": active_members,
        "total_activities": total_activities,
        "completed_activities": completed_activities,
        "progress_percentage": progress_percentage,
        "statuses": Project.STATUS_CHOICES,
        "project_spent": project_spent,
        "project_remaining": project.budget_allocated - project_spent,
    })


@login_required
def project_create_view(request, org_slug):
    org = get_object_or_404(Organization, slug=org_slug)
    if not org_access(request.user, org)["is_officer"]:
        messages.error(request, "Only organization officers have permission to create projects.")
        return redirect("projects:list", org_slug=org.slug)

    if request.method == "POST":
        form = ProjectForm(request.POST)
        if not form.is_valid():
            messages.error(request, form.first_error())
            return redirect("projects:create", org_slug=org.slug)
        project = form.save(commit=False)
        project.organization = org
        project.created_by = request.user
        project.save()
        messages.success(request, f"Project '{project.title}' created successfully!")
        return redirect("projects:detail", project_id=project.id)

    return render(request, "projects/create.html", {"org": org, "statuses": Project.STATUS_CHOICES})


@login_required
@require_POST
def project_edit_view(request, project_id):
    project = get_object_or_404(Project, id=project_id)
    if not org_access(request.user, project.organization)["is_officer"]:
        messages.error(request, "You do not have permission to edit this project.")
        return redirect("projects:detail", project_id=project.id)
    form = ProjectForm(request.POST, instance=project)
    if not form.is_valid():
        messages.error(request, form.first_error())
        return redirect("projects:detail", project_id=project.id)
    form.save()
    messages.success(request, f"Project '{project.title}' updated successfully!")
    return redirect("projects:detail", project_id=project.id)


@login_required
@require_POST
def activity_add_view(request, project_id):
    project = get_object_or_404(Project.objects.select_related("organization"), id=project_id)
    org = project.organization
    if not org_access(request.user, org)["is_officer"]:
        messages.error(request, "Only officers can delegate project activities.")
        return redirect("projects:detail", project_id=project.id)

    form = ActivityForm(request.POST)
    if not form.is_valid():
        messages.error(request, form.first_error())
        return redirect("projects:detail", project_id=project.id)

    assigned_user = None
    assignee_id = form.cleaned_data.get("assigned_to")
    if assignee_id:
        member = OrganizationMembership.objects.filter(
            organization=org, status="Active", user_id=assignee_id
        ).select_related("user", "user__usersettings").first()
        if member is None:
            messages.error(request, "Tasks can only be assigned to active members of this organization.")
            return redirect("projects:detail", project_id=project.id)
        assigned_user = member.user

    title = form.cleaned_data["title"]
    ProjectActivity.objects.create(project=project, title=title, assigned_to=assigned_user, status="Pending",
                                   due_date=form.cleaned_data["due_date"])
    if assigned_user and assigned_user != request.user:
        prefs = getattr(assigned_user, "usersettings", None)
        if prefs is None or prefs.task_reminders:
            notify(assigned_user, f"You were assigned a new task '{title}' in project '{project.title}' ({org.name}).",
                   notification_type="Project Task", link=f"/projects/detail/{project.id}/")
    messages.success(request, f"Activity '{title}' added to project!")
    return redirect("projects:detail", project_id=project.id)


@login_required
@require_POST
def activity_toggle_view(request, activity_id):
    activity = get_object_or_404(ProjectActivity.objects.select_related("project__organization"), id=activity_id)
    project = activity.project
    access = org_access(request.user, project.organization)
    if not (access["is_officer"] or (access["is_member"] and activity.assigned_to_id == request.user.id)):
        messages.error(request, "You are not authorized to update this activity.")
        return redirect("projects:detail", project_id=project.id)
    activity.status = "Done" if activity.status == "Pending" else "Pending"
    activity.save(update_fields=["status"])
    messages.info(request, f"Task marked as {activity.status}.")
    target = request.POST.get("next") or ""
    if url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        return redirect(target)
    return redirect("projects:detail", project_id=project.id)


@login_required
def my_tasks_view(request):
    """Every task assigned to the viewer across the organizations they still belong to."""
    tasks = my_tasks(request.user)
    return render(request, "projects/my_tasks.html", {
        "open_tasks": tasks.filter(status="Pending").order_by(F("due_date").asc(nulls_last=True), "id"),
        "done_tasks": tasks.filter(status="Done").order_by("-id")[:20],
        "today": timezone.localdate(),
    })
