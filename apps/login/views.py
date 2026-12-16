from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.forms import AuthenticationForm
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme

from . import throttle


def _safe_next(request):
    target = request.POST.get("next") or request.GET.get("next") or ""
    if target and url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        return target
    return None


def login_view(request):
    if request.user.is_authenticated:
        return redirect(_safe_next(request) or settings.LOGIN_REDIRECT_URL)

    form = AuthenticationForm(request)
    if request.method == "POST":
        username = request.POST.get("username", "")
        if throttle.is_locked(request, username):
            messages.error(request, "Too many failed sign-in attempts. Please wait 15 minutes and try again.")
            form = AuthenticationForm(request, initial={"username": username})
            return render(request, "login/login.html", {"form": form, "next": _safe_next(request) or ""}, status=429)
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            throttle.reset(request, username)
            login(request, form.get_user())
            return redirect(_safe_next(request) or settings.LOGIN_REDIRECT_URL)
        throttle.register_failure(request, username)

    return render(request, "login/login.html", {"form": form, "next": _safe_next(request) or ""})
