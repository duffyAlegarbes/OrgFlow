from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Exists, OuterRef, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.notifications.services import broadcast
from apps.organizations.models import Organization, OrganizationMembership
from apps.organizations.permissions import OFFICER_ROLES, get_membership, is_officer, is_president, is_sso
from apps.organizations.services import audience

from .forms import PostEditForm, PostForm
from .models import PartnershipRequest, Post, PostInterest


def _can_manage_post(user, post):
    """Org President, or the author while they are still an officer of that org."""
    membership = get_membership(user, post.organization)
    return is_president(membership) or (post.author_id == user.id and is_officer(membership))


def _announce(post):
    """Org announcements reach the org's members and followers; verified SSG announcements reach everyone."""
    from django.contrib.auth.models import User

    org = post.organization
    if org.is_student_government:
        recipients = User.objects.filter(is_active=True).exclude(id=post.author_id)
    else:
        recipients = audience(org).exclude(id=post.author_id)
    broadcast(recipients, f"{org.acronym or org.name} announcement: {post.title}", link=f"/posts/?org={org.slug}")


def can_pin(user):
    """SSO staff, or the President of the verified student government."""
    return is_sso(user) or OrganizationMembership.objects.filter(
        user=user, status="Active", role="President", organization__is_student_government=True,
        organization__status="Active",
    ).exists()


@login_required
@require_POST
def post_pin_view(request, post_id):
    post = get_object_or_404(Post, id=post_id)
    if not can_pin(request.user):
        messages.error(request, "Only the SSO or the student government can pin posts.")
        return redirect("posts:feed")
    post.is_pinned = not post.is_pinned
    post.save(update_fields=["is_pinned"])
    messages.success(request, f"Post {'pinned' if post.is_pinned else 'unpinned'}.")
    return redirect("posts:feed")


@login_required
def post_feed_view(request):
    """Campus-wide feed displaying announcements, events, and partnership requests."""
    posts = Post.objects.select_related(
        "organization", "author", "author__profile", "partnership_details"
    ).annotate(
        comment_count=Count("comments", distinct=True), interest_count=Count("interests", distinct=True),
        is_interested=Exists(PostInterest.objects.filter(post=OuterRef("pk"), user=request.user)),
    ).order_by("-is_pinned", "-created_at")

    post_type = request.GET.get("type", "").strip()
    org_slug = request.GET.get("org", "").strip()
    search_query = request.GET.get("search", "").strip()
    if post_type:
        posts = posts.filter(post_type=post_type)
    if org_slug:
        posts = posts.filter(organization__slug=org_slug)
    if search_query:
        posts = posts.filter(
            Q(title__icontains=search_query) | Q(content__icontains=search_query) | Q(organization__name__icontains=search_query)
        )

    officer_memberships = list(
        OrganizationMembership.objects.filter(
            user=request.user, status="Active", role__in=OFFICER_ROLES
        ).select_related("organization")
    )
    president_org_ids = [m.organization_id for m in officer_memberships if m.role == "President"]
    officer_org_ids = [m.organization_id for m in officer_memberships]

    page = Paginator(posts, 15).get_page(request.GET.get("page"))
    return render(request, "posts/feed.html", {
        "posts": page,
        "page_obj": page,
        "post_types": Post.POST_TYPE_CHOICES,
        "selected_type": post_type,
        "selected_org_slug": org_slug,
        "search_query": search_query,
        "can_publish": any(m.organization.status == "Active" for m in officer_memberships),
        "president_org_ids": president_org_ids,
        "officer_org_ids": officer_org_ids,
        "all_orgs": Organization.objects.filter(status="Active").only("name", "slug", "acronym"),
        "can_pin": can_pin(request.user),
    })


@login_required
def post_create_view(request):
    officer_memberships = OrganizationMembership.objects.filter(
        user=request.user, status="Active", role__in=OFFICER_ROLES, organization__status="Active"
    ).select_related("organization")
    if not officer_memberships.exists():
        messages.error(request, "Only officers of active organizations can publish official posts or partnership requests.")
        return redirect("posts:feed")

    if request.method == "POST":
        form = PostForm(request.POST)
        if not form.is_valid():
            messages.error(request, form.first_error())
            return redirect("posts:create")
        data = form.cleaned_data
        membership = officer_memberships.filter(organization_id=data["organization_id"]).first()
        if not membership:
            messages.error(request, "Unauthorized organization selection. You cannot post on behalf of this organization.")
            return redirect("posts:create")

        post = Post.objects.create(
            organization=membership.organization, author=request.user,
            title=data["title"], content=data["content"], post_type=data["post_type"],
        )
        if post.post_type == "Partnership":
            PartnershipRequest.objects.create(
                post=post, target_category=(data.get("target_category") or "Any Organization").strip(), status="Open"
            )
        if post.post_type == "Announcement":
            _announce(post)
        messages.success(request, f"Post '{post.title}' published to the Campus Feed!")
        return redirect("posts:feed")

    return render(request, "posts/create.html", {
        "officer_memberships": officer_memberships,
        "post_types": Post.POST_TYPE_CHOICES,
        "target_categories": Organization.CATEGORY_CHOICES,
        "preselect_slug": request.GET.get("org", ""),
    })


@login_required
def post_edit_view(request, post_id):
    post = get_object_or_404(Post.objects.select_related("organization"), id=post_id)
    if not _can_manage_post(request.user, post):
        messages.error(request, "You do not have permission to edit this post.")
        return redirect("posts:feed")

    if request.method == "POST":
        form = PostEditForm(request.POST)
        if not form.is_valid():
            messages.error(request, form.first_error())
            return redirect("posts:edit", post_id=post.id)
        data = form.cleaned_data
        post.title, post.content = data["title"], data["content"]
        post.save(update_fields=["title", "content"])
        if post.post_type == "Partnership" and hasattr(post, "partnership_details"):
            partnership = post.partnership_details
            if data.get("target_category"):
                partnership.target_category = data["target_category"].strip()
            if data.get("partnership_status"):
                partnership.status = data["partnership_status"]
            partnership.save()
        messages.success(request, "Post updated successfully!")
        return redirect("posts:feed")

    return render(request, "posts/edit.html", {
        "post": post,
        "target_categories": Organization.CATEGORY_CHOICES,
        "partnership_statuses": PartnershipRequest.STATUS_CHOICES,
    })


@login_required
@require_POST
def post_delete_view(request, post_id):
    post = get_object_or_404(Post.objects.select_related("organization"), id=post_id)
    if not _can_manage_post(request.user, post):
        messages.error(request, "You do not have permission to delete this post.")
        return redirect("posts:feed")
    title = post.title
    post.delete()
    messages.success(request, f"Post '{title}' deleted.")
    return redirect("posts:feed")
