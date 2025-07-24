from django.contrib import messages
from django.contrib.auth import authenticate, login
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import redirect, render

from .forms import CustomUserChangeForm, CustomUserCreationForm


# Create your views here.
@transaction.atomic
def signup(request):
    """Page for user sign up.

    Args:
        request: django request

    Returns:
        Rendered signup template with CustomUserCreationForm attached to context.

    """
    template_name = "registration/signup.html"
    context_ = {}
    if request.method == "POST":
        form = CustomUserCreationForm(request.POST, prefix="signup")
        if form.is_valid():
            # create user and save on db
            user = form.save()
            user.save()

            # auto login after sign up
            raw_password = form.cleaned_data.get("password1")
            # we use email and not username but the importet lib django.contrib.auth still
            # needs the username parameter which will be in our cause user.email
            user = authenticate(username=user.email, password=raw_password)
            login(request, user)
            return redirect("surf:home")
        else:
            context_["signup_form"] = form
            messages.error(request, form.errors)
    else:
        context_["signup_form"] = CustomUserCreationForm(prefix="signup")
    return render(request, template_name, context_)


@login_required
def user_settings(request):
    """Page that displays and allows editing of user model data.

    Args:
        request: request with login required.

    Returns:
        Rendered user_settings template with UserSettingsForm attached to context.

    """
    context_ = {}
    if request.method == "POST":
        form = CustomUserChangeForm(request.POST, instance=request.user)
        if form.is_valid():
            form.save()  # This will save the form data to the user instance
            messages.success(request, "Settings updated successfully!")
            return redirect("surf:home")
        else:
            context_["form"] = form
            messages.error(request, form.errors)
    else:
        context_ = {
            "form": CustomUserChangeForm(instance=request.user),
        }

    return render(request, "user_settings.html", context_)
