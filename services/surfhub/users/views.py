from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.sites.shortcuts import get_current_site
from django.core.mail import send_mail
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.html import strip_tags

from .forms import CustomUserChangeForm, CustomUserCreationForm
from .models import CustomUser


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
            # create user but don't activate yet
            user = form.save(commit=False)
            user.is_active = False  # User inactive until email verification
            user.save()

            # Generate verification token
            user.generate_email_verification_token()
            user.save()

            # Send verification email
            send_verification_email(request, user)

            messages.success(
                request,
                "Account created! Please check your email to verify your account before logging in.",
            )
            return redirect("users:login")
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


def send_verification_email(request, user):
    """Send email verification email to user."""
    current_site = get_current_site(request)
    verification_url = request.build_absolute_uri(
        reverse("users:verify_email", kwargs={"token": user.email_verification_token})
    )

    subject = "Verify your Surfpulse account"
    html_message = render_to_string(
        "registration/email_verification.html",
        {
            "user": user,
            "verification_url": verification_url,
            "site_name": current_site.name,
        },
    )
    plain_message = strip_tags(html_message)

    send_mail(
        subject=subject,
        message=plain_message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
        html_message=html_message,
        fail_silently=False,
    )


def verify_email(request, token):
    """Verify user email with token."""
    try:
        user = get_object_or_404(CustomUser, email_verification_token=token)
    except Http404:
        messages.error(request, "Invalid or expired verification link.")
        return redirect("users:login")

    if user.email_verified:
        messages.info(request, "Your email is already verified. You can log in.")
        return redirect("users:login")

    # Verify the user
    user.email_verified = True
    user.is_active = True
    user.email_verification_token = None  # Clear the token
    user.save()

    messages.success(
        request, "Email verified successfully! You can now log in to your account."
    )
    return redirect("users:login")


def resend_verification_email(request):
    """Resend verification email for unverified users."""
    if request.method == "POST":
        email = request.POST.get("email")
        if not email:
            messages.error(request, "Please provide an email address.")
            return redirect("users:resend_verification")

        try:
            user = CustomUser.objects.get(email=email, email_verified=False)
            if user.is_active:
                messages.error(request, "This email is already verified.")
                return redirect("users:login")

            # Generate new token and send email
            user.generate_email_verification_token()
            user.save()
            send_verification_email(request, user)

            messages.success(
                request, "Verification email sent! Please check your inbox."
            )
            return redirect("users:login")
        except CustomUser.DoesNotExist:
            messages.error(
                request,
                "No account found with this email address or email already verified.",
            )

    return render(request, "registration/resend_verification.html")
