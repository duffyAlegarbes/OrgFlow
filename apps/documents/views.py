import mimetypes
import os

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import ProtectedError, Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.organizations.models import Organization
from apps.organizations.permissions import get_membership, is_president, is_sso, org_access
from orgflow_config.validators import validate_document_file

from .forms import DocumentUploadForm
from .models import Document


def can_view_document(user, doc):
    """Public docs: any signed-in user. Private docs: active members of the org and SSO staff."""
    if doc.is_public:
        return True
    return is_sso(user) or get_membership(user, doc.organization) is not None


@login_required
def document_list_view(request, org_slug):
    """Displays the categorized document repository for an organization."""
    org = get_object_or_404(Organization, slug=org_slug)
    access = org_access(request.user, org)

    documents = Document.objects.filter(organization=org).select_related("uploaded_by")
    if not (access["is_member"] or access["is_sso"]):
        documents = documents.filter(is_public=True)

    category = request.GET.get("category", "").strip()
    search_query = request.GET.get("search", "").strip()
    if category:
        documents = documents.filter(category=category)
    if search_query:
        documents = documents.filter(Q(title__icontains=search_query) | Q(category__icontains=search_query))

    documents = documents.order_by("-uploaded_at")
    return render(request, "documents/list.html", {
        "org": org,
        "documents": documents,
        **access,
        "categories": Document.CATEGORY_CHOICES,
        "selected_category": category,
        "search_query": search_query,
        "total_count": documents.count(),
    })


@login_required
def document_download_view(request, doc_id):
    """Streams a document only to users allowed to see it (never via public /media/)."""
    doc = get_object_or_404(Document.objects.select_related("organization"), id=doc_id)
    if not can_view_document(request.user, doc):
        raise Http404("Document not found")
    try:
        handle = doc.file.open("rb")
    except (FileNotFoundError, ValueError):
        raise Http404("File missing from storage")
    ext = os.path.splitext(doc.file.name)[1].lower()
    filename = f"{doc.title}{ext}".replace('"', "")
    content_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
    inline = request.GET.get("inline") == "1" and ext in (".pdf", ".png", ".jpg", ".jpeg")
    response = FileResponse(handle, as_attachment=not inline, filename=filename, content_type=content_type)
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "default-src 'none'; sandbox"
    response["Cache-Control"] = "private, no-store"
    return response


@login_required
@require_POST
def document_upload_view(request, org_slug):
    """Handles secure file uploads by organization officers."""
    org = get_object_or_404(Organization, slug=org_slug)
    if not org_access(request.user, org)["is_officer"]:
        messages.error(request, "Only organization officers have permission to upload official documents.")
        return redirect("documents:list", org_slug=org.slug)

    form = DocumentUploadForm(request.POST, request.FILES)
    if not form.is_valid():
        messages.error(request, form.first_error())
        return redirect("documents:list", org_slug=org.slug)

    upload = form.cleaned_data["file"]
    is_valid, error_msg = validate_document_file(upload)
    if not is_valid:
        messages.error(request, error_msg)
        return redirect("documents:list", org_slug=org.slug)

    doc = form.save(commit=False)
    doc.organization = org
    doc.uploaded_by = request.user
    doc.save()
    messages.success(request, f"Document '{doc.title}' successfully uploaded to the repository!")
    return redirect("documents:list", org_slug=org.slug)


@login_required
@require_POST
def document_delete_view(request, doc_id):
    """Deletes a document: the President, or the Officer who uploaded it."""
    doc = get_object_or_404(Document, id=doc_id)
    org = doc.organization
    membership = get_membership(request.user, org)
    can_delete = is_president(membership) or (
        membership is not None and membership.role == "Officer" and doc.uploaded_by_id == request.user.id
    )
    if not can_delete:
        messages.error(request, "You do not have permission to delete this document.")
        return redirect("documents:list", org_slug=org.slug)

    title = doc.title
    try:
        stored = doc.file.name
        doc.delete()
    except ProtectedError:
        messages.error(request, f"'{title}' is attached to an accreditation submission and cannot be deleted.")
        return redirect("documents:list", org_slug=org.slug)
    if stored:
        doc.file.storage.delete(stored)
    messages.success(request, f"Document '{title}' was successfully removed.")
    return redirect("documents:list", org_slug=org.slug)
