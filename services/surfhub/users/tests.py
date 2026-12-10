"""Tests for users app."""

from datetime import timedelta
from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import FieldDoesNotExist
from django.db import IntegrityError
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from surf.models import SurfSession, SurfSpot

from .tasks import _calculate_session_frequency

User = get_user_model()


class CalculateSessionFrequencyTest(TestCase):
    """Test _calculate_session_frequency helper."""

    def setUp(self):
        self.user = User.objects.create_user(
            email="test@example.com", password="testpass123"
        )
        self.spot = SurfSpot.objects.create(
            name="Test Spot", country="PT", latitude=39.4158, longitude=-9.4161
        )

    def _create_session(self, days_ago=0):
        return SurfSession.objects.create(
            surfspot=self.spot,
            user=self.user,
            datetime=timezone.now() - timedelta(days=days_ago),
        )

    def test_empty_queryset_returns_zero(self):
        sessions = SurfSession.objects.filter(user=self.user)
        assert _calculate_session_frequency(sessions) == 0

    def test_single_session_returns_one(self):
        self._create_session(days_ago=0)
        sessions = SurfSession.objects.filter(user=self.user)
        assert _calculate_session_frequency(sessions) == 1

    def test_two_sessions_same_day_returns_one(self):
        # Use noon to avoid midnight crossing
        today_noon = timezone.now().replace(hour=12, minute=0, second=0, microsecond=0)
        SurfSession.objects.create(
            surfspot=self.spot, user=self.user, datetime=today_noon
        )
        SurfSession.objects.create(
            surfspot=self.spot, user=self.user, datetime=today_noon + timedelta(hours=3)
        )
        sessions = SurfSession.objects.filter(user=self.user)
        assert _calculate_session_frequency(sessions) == 1

    def test_frequency_calculated_as_sessions_per_month(self):
        # 3 sessions over 30 days = 3.0 sessions/month
        self._create_session(days_ago=0)
        self._create_session(days_ago=15)
        self._create_session(days_ago=30)
        sessions = SurfSession.objects.filter(user=self.user)
        assert _calculate_session_frequency(sessions) == 3.0

    def test_high_frequency(self):
        # 10 sessions over 10 days = 30.0 sessions/month
        for i in range(10):
            self._create_session(days_ago=i)
        sessions = SurfSession.objects.filter(user=self.user)
        freq = _calculate_session_frequency(sessions)
        # 10 sessions / 9 day span * 30 = 33.3
        assert freq == 33.3


class CustomUserModelTest(TestCase):
    """Test CustomUser model."""

    def test_create_user_with_email(self):
        user = User.objects.create_user(email="surf@example.com", password="pass123")
        assert user.email == "surf@example.com"
        assert user.check_password("pass123")
        assert not user.is_staff
        assert not user.is_superuser

    def test_create_user_without_email_raises(self):
        with pytest.raises(ValueError, match="Email must be set"):
            User.objects.create_user(email="", password="pass123")

    def test_create_superuser(self):
        user = User.objects.create_superuser(
            email="admin@example.com", password="admin123"
        )
        assert user.is_staff
        assert user.is_superuser
        assert user.is_active

    def test_email_is_unique(self):
        User.objects.create_user(email="surf@example.com", password="pass123")
        with pytest.raises(IntegrityError):
            User.objects.create_user(email="surf@example.com", password="other123")

    def test_has_no_username_field(self):
        with pytest.raises(FieldDoesNotExist):
            User._meta.get_field("username")

    def test_email_is_username_field(self):
        assert User.USERNAME_FIELD == "email"

    def test_default_preferred_units_is_metric(self):
        user = User.objects.create_user(email="surf@example.com", password="pass123")
        assert user.preferred_units == "metric"

    def test_generate_email_verification_token(self):
        user = User.objects.create_user(email="surf@example.com", password="pass123")
        token = user.generate_email_verification_token()
        assert token is not None
        assert len(token) > 0
        assert user.email_verification_token == token

    def test_new_user_email_not_verified(self):
        user = User.objects.create_user(email="surf@example.com", password="pass123")
        assert not user.email_verified
        assert not user.is_email_verified()

    def test_str_returns_email(self):
        user = User.objects.create_user(email="surf@example.com", password="pass123")
        assert str(user) == "surf@example.com"


class PasswordChangeViewTest(TestCase):
    """Test password-change security guidance."""

    def test_password_help_matches_configured_minimum(self):
        user = User.objects.create_user(
            email="surfer@example.com", password="CurrentPass123!"
        )
        self.client.force_login(user)

        response = self.client.get(reverse("users:password_change"))

        assert response.status_code == 200
        self.assertContains(response, "at least 12 characters")


class SignupViewTest(TestCase):
    """Test signup view."""

    def setUp(self):
        self.client = Client()

    def test_signup_get_renders_form(self):
        response = self.client.get(reverse("users:signup"))
        assert response.status_code == 200

    @patch("users.views.send_verification_email")
    def test_signup_post_creates_inactive_user(self, mock_send):
        response = self.client.post(
            reverse("users:signup"),
            {
                "signup-email": "new@example.com",
                "signup-password1": "Str0ngP@ssw0rd!",
                "signup-password2": "Str0ngP@ssw0rd!",
                "signup-preferred_units": "metric",
            },
        )
        assert response.status_code == 302
        user = User.objects.get(email="new@example.com")
        assert not user.is_active
        assert user.email_verification_token is not None
        mock_send.assert_called_once()

    def test_signup_post_invalid_shows_errors(self):
        response = self.client.post(
            reverse("users:signup"),
            {
                "signup-email": "bad",
                "signup-password1": "short",
                "signup-password2": "mismatch",
            },
        )
        assert response.status_code == 200
        assert User.objects.filter(email="bad").count() == 0


class EmailVerificationTest(TestCase):
    """Test email verification flow."""

    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(
            email="verify@example.com", password="pass123"
        )
        self.user.is_active = False
        self.user.email_verified = False
        self.user.generate_email_verification_token()
        self.user.save()

    def test_valid_token_activates_user(self):
        response = self.client.get(
            reverse(
                "users:verify_email",
                kwargs={"token": self.user.email_verification_token},
            )
        )
        assert response.status_code == 302
        self.user.refresh_from_db()
        assert self.user.email_verified
        assert self.user.is_active
        assert self.user.email_verification_token is None

    def test_invalid_token_redirects_with_error(self):
        response = self.client.get(
            reverse("users:verify_email", kwargs={"token": "invalid-token"})
        )
        assert response.status_code == 302

    def test_already_verified_user(self):
        self.user.email_verified = True
        self.user.is_active = True
        self.user.save()
        response = self.client.get(
            reverse(
                "users:verify_email",
                kwargs={"token": self.user.email_verification_token},
            )
        )
        assert response.status_code == 302


class UserSettingsViewTest(TestCase):
    """Test user settings view."""

    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(
            email="settings@example.com", password="pass123"
        )
        self.client.login(email="settings@example.com", password="pass123")

    def test_settings_requires_login(self):
        self.client.logout()
        response = self.client.get(reverse("users:settings"))
        assert response.status_code == 302

    def test_settings_get_renders_form(self):
        response = self.client.get(reverse("users:settings"))
        assert response.status_code == 200

    def test_settings_post_updates_units(self):
        response = self.client.post(
            reverse("users:settings"),
            {"preferred_units": "imperial"},
        )
        assert response.status_code == 302
        self.user.refresh_from_db()
        assert self.user.preferred_units == "imperial"

    def test_wind_speed_unit_choice_reaches_display_units(self):
        self.client.post(
            reverse("users:settings"),
            {"preferred_units": "metric", "preferred_wind_speed_unit": "knots"},
        )

        units = self.client.get(reverse("users:settings")).context["weather_data_units"]
        assert units["wind_speed"] == "knots"
        assert units["gust"] == "knots"
        assert units["air_temperature"] == "°C"

    def test_unit_change_converts_display_not_stored_values(self):
        spot = SurfSpot.objects.create(
            name="Unit Spot", country="PT", latitude=39.4158, longitude=-9.4161
        )
        session = SurfSession.objects.create(
            surfspot=spot, user=self.user, datetime=timezone.now(), max_speed=36.0
        )
        url = reverse("surf:session_detail", args=[session.id])
        assert "36.0 km/h" in self.client.get(url).content.decode()

        self.client.post(reverse("users:settings"), {"preferred_units": "imperial"})

        assert "22.37 mph" in self.client.get(url).content.decode()
        session.refresh_from_db()
        assert session.max_speed == 36.0
