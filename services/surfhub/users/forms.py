from django.contrib.auth.forms import UserChangeForm, UserCreationForm

from .models import CustomUser


class CustomUserCreationForm(UserCreationForm):
    """Form for creating new users with email authentication."""

    class Meta:
        model = CustomUser
        fields = (
            "first_name",
            "last_name",
            "email",
            "experience_level",
            "preferred_units",
        )


class CustomUserChangeForm(UserChangeForm):
    """Form for editing existing user profiles."""

    class Meta:
        model = CustomUser
        fields = (
            "first_name",
            "last_name",
            "experience_level",
            "preferred_units",
        )
