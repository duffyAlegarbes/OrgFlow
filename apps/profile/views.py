from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .models import Profile
from orgflow_config.validators import validate_image_file

@login_required
def profile_view(request):
    profile, created = Profile.objects.get_or_create(user=request.user)

    if request.method == "POST":
        # 1. Handle Profile Image Upload
        if "profile_image" in request.FILES:
            img_file = request.FILES["profile_image"]
            is_valid, error_msg = validate_image_file(img_file)
            if not is_valid:
                messages.error(request, error_msg)
                return redirect("profile:profile")

            profile.profile_image = img_file
            profile.save()
            messages.success(request, "Profile photo updated successfully!")
            return redirect("profile:profile")

        # 2. Handle Academic Details Update
        elif "update_profile" in request.POST:
            full_name = request.POST.get("full_name", "").strip()
            email = request.POST.get("email", "").strip()
            bio = request.POST.get("bio", "").strip()

            # Update Profile Model
            profile.full_name = full_name
            profile.bio = bio
            profile.save()

            # Update User Institutional Email (validated + unique)
            if email:
                try:
                    validate_email(email)
                except ValidationError:
                    messages.error(request, "Please enter a valid email address.")
                    return redirect("profile:profile")
                if User.objects.filter(email__iexact=email).exclude(pk=request.user.pk).exists():
                    messages.error(request, "That email is already used by another account.")
                    return redirect("profile:profile")
            request.user.email = email.lower()
            request.user.save(update_fields=["email"])

            messages.success(request, "Academic profile details updated successfully!")
            return redirect("profile:profile")

    return render(request, "profile/profile.html", {"profile": profile})