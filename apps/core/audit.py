"""Helpers to write the audit trail."""

from .models import AuditLog


def audit(request, action, target="", organization=None, **details):
    user = getattr(request, "user", None)
    AuditLog.objects.create(
        actor=user if user is not None and user.is_authenticated else None,
        organization=organization,
        action=action,
        target=str(target)[:200],
        details={k: str(v) for k, v in details.items()},
        ip_address=request.META.get("REMOTE_ADDR") if request is not None else None,
    )
