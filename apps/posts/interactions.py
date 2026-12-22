"""Comments and "interested" marks on campus-feed posts."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from apps.core.audit import audit
from apps.notifications.services import notify
from apps.organizations.permissions import is_sso

from .forms import CommentForm
from .models import Comment, Post, PostInterest
from .views import _can_manage_post


@login_required
def post_detail_view(request, post_id):
    post = get_object_or_404(Post.objects.select_related("organization", "author", "author__profile"), pk=post_id)
    if request.method == "POST":
        form = CommentForm(request.POST)
        if form.is_valid():
            Comment.objects.create(post=post, author=request.user, text=form.cleaned_data["text"])
            if post.author and post.author != request.user:
                notify(post.author, f"New comment on '{post.title}'.", notification_type="Comment",
                       link=reverse("posts:detail", args=[post.pk]), email=False)
        else:
            messages.error(request, form.first_error())
        return redirect("posts:detail", post_id=post.pk)
    comments = post.comments.select_related("author", "author__profile").order_by("-created_at")
    page = Paginator(comments, 30).get_page(request.GET.get("page"))
    return render(request, "posts/detail.html", {
        "post": post, "comments": page, "page_obj": page,
        "can_moderate": is_sso(request.user) or _can_manage_post(request.user, post),
        "is_interested": post.interests.filter(user=request.user).exists(),
        "interest_count": post.interests.count(),
    })


@login_required
@require_POST
def post_interest_view(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    interest, created = PostInterest.objects.get_or_create(post=post, user=request.user)
    if not created:
        interest.delete()
    target = request.POST.get("next") or ""
    if url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        return redirect(target)
    return redirect("posts:detail", post_id=post.pk)


@login_required
@require_POST
def comment_delete_view(request, comment_id):
    comment = get_object_or_404(Comment.objects.select_related("post__organization"), pk=comment_id)
    own = comment.author_id == request.user.pk
    if not (own or is_sso(request.user) or _can_manage_post(request.user, comment.post)):
        messages.error(request, "You cannot remove this comment.")
    else:
        if not own:
            audit(request, "post.comment_removed", comment.post.title, organization=comment.post.organization, text=comment.text[:200])
        comment.delete()
        messages.info(request, "Comment removed.")
    return redirect("posts:detail", post_id=comment.post_id)
