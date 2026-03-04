"""Tests for users app."""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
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
        self.spot = SurfSpot.objects.create(name="Test Spot", country="PT")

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
        now = timezone.now()
        SurfSession.objects.create(surfspot=self.spot, user=self.user, datetime=now)
        SurfSession.objects.create(
            surfspot=self.spot, user=self.user, datetime=now + timedelta(hours=3)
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
