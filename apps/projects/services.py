from .models import ProjectActivity


def my_tasks(user):
    """Tasks assigned to `user` in organizations where they are still active."""
    return ProjectActivity.objects.filter(
        assigned_to=user, project__organization__in=user.memberships.filter(status="Active").values("organization")
    ).exclude(project__status="Archived").select_related("project__organization")
