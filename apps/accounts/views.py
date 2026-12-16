from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme

from apps.core.validators import validate_image_file

from . import throttle
from .forms import RegistrationForm
from .models import Profile, UserSettings


def _safe_next(request):
    target = request.POST.get("next") or request.GET.get("next") or ""
    if target and url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        return target
    return None


def login_view(request):
    if request.user.is_authenticated:
        return redirect(_safe_next(request) or settings.LOGIN_REDIRECT_URL)

    form = AuthenticationForm(request)
    context = {"next": _safe_next(request) or ""}
    if request.method == "POST":
        username = request.POST.get("username", "")
        if throttle.is_locked(request, username):
            messages.error(request, "Too many failed sign-in attempts. Please wait 15 minutes and try again.")
            context["form"] = AuthenticationForm(request, initial={"username": username})
            return render(request, "accounts/login.html", context, status=429)
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            throttle.reset(request, username)
            login(request, form.get_user())
            return redirect(_safe_next(request) or settings.LOGIN_REDIRECT_URL)
        throttle.register_failure(request, username)

    context["form"] = form
    return render(request, "accounts/login.html", context)


def register_view(request):
    if request.user.is_authenticated:
        return redirect("core:home")

    form = RegistrationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Account created successfully! Please log in with your credentials.")
        return redirect("accounts:login")
    return render(request, "accounts/register.html", {"form": form})


@login_required
def profile_view(request):
    profile, _ = Profile.objects.get_or_create(user=request.user)

    if request.method == "POST":
        if "profile_image" in request.FILES:
            img_file = request.FILES["profile_image"]
            is_valid, error_msg = validate_image_file(img_file)
            if not is_valid:
                messages.error(request, error_msg)
                return redirect("accounts:profile")
            old = profile.profile_image.name if profile.profile_image else None
            profile.profile_image = img_file
            profile.save()
            if old:
                profile.profile_image.storage.delete(old)
            messages.success(request, "Profile photo updated successfully!")
            return redirect("accounts:profile")

        if "update_profile" in request.POST:
            email = request.POST.get("email", "").strip()
            if email:
                try:
                    validate_email(email)
                except ValidationError:
                    messages.error(request, "Please enter a valid email address.")
                    return redirect("accounts:profile")
                if User.objects.filter(email__iexact=email).exclude(pk=request.user.pk).exists():
                    messages.error(request, "That email is already used by another account.")
                    return redirect("accounts:profile")
            profile.full_name = request.POST.get("full_name", "").strip()[:150]
            profile.bio = request.POST.get("bio", "").strip()[:2000]
            profile.save()
            request.user.email = email.lower()
            request.user.save(update_fields=["email"])
            messages.success(request, "Profile details updated successfully!")
            return redirect("accounts:profile")

    memberships = request.user.memberships.filter(status="Active").select_related("organization")
    return render(request, "accounts/profile.html", {"profile": profile, "memberships": memberships})


@login_required
def settings_view(request):
    settings_obj, _ = UserSettings.objects.get_or_create(user=request.user)
    password_form = PasswordChangeForm(user=request.user)

    if request.method == "POST":
        if "save_preferences" in request.POST:
            settings_obj.dark_mode = request.POST.get("dark_mode") == "on"
            settings_obj.email_notifications = request.POST.get("email_notifications") == "on"
            settings_obj.task_reminders = request.POST.get("task_reminders") == "on"
            settings_obj.save()
            messages.success(request, "Preferences have been saved successfully!")
            return redirect("accounts:settings")

        if "change_password" in request.POST:
            password_form = PasswordChangeForm(user=request.user, data=request.POST)
            if password_form.is_valid():
                user = password_form.save()
                update_session_auth_hash(request, user)
                messages.success(request, "Your password was successfully updated!")
                return redirect("accounts:settings")
            messages.error(request, "Please correct the errors in the password form below.")

    return render(request, "accounts/settings.html", {"settings": settings_obj, "password_form": password_form})
