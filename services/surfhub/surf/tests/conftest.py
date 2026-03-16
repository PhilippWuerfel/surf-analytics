"""Shared fixtures for surf service tests."""

from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from surf.models import SurfSession, SurfSpot, SurfSpotCheck
from weather.models import Source, WeatherData

User = get_user_model()


@pytest.fixture
def user(db):
    return User.objects.create_user(email="svc@test.com", password="testpass")


@pytest.fixture
def spot(user):
    return SurfSpot.objects.create(
        name="Test Spot",
        country="PT",
        latitude=39.4158,
        longitude=-9.4161,
        created_by=user,
    )


@pytest.fixture
def source(db):
    return Source.objects.create(name="test-source")


@pytest.fixture
def now():
    return timezone.now().replace(minute=0, second=0, microsecond=0)


@pytest.fixture
def make_session(user, spot):
    """Factory: create a session at an offset from a base time."""

    def _make(dt=None, days_ago=0, hours_offset=0, **kwargs):
        if dt is None:
            dt = (
                timezone.now()
                - timedelta(days=days_ago)
                + timedelta(hours=hours_offset)
            )
        defaults = {"user": user, "surfspot": spot, "datetime": dt}
        defaults.update(kwargs)
        return SurfSession.objects.create(**defaults)

    return _make


@pytest.fixture
def make_spot_check(user, spot):
    """Factory: create a spot check at a given datetime."""

    def _make(dt=None, days_ago=0, hours_offset=0, **kwargs):
        if dt is None:
            dt = (
                timezone.now()
                - timedelta(days=days_ago)
                + timedelta(hours=hours_offset)
            )
        defaults = {"user": user, "surfspot": spot, "datetime": dt}
        defaults.update(kwargs)
        return SurfSpotCheck.objects.create(**defaults)

    return _make


@pytest.fixture
def make_weather(spot, source):
    """Factory: create a WeatherData record at a given datetime."""

    def _make(dt, **kwargs):
        defaults = {
            "surfspot": spot,
            "source": source,
            "datetime": dt,
            "swell_wave_height": 1.5,
            "swell_wave_direction": 300,
            "swell_wave_period": 10,
            "wind_speed": 15,
            "wind_direction": 45,
            "gust": 20,
            "secondary_swell_wave_height": 0.5,
            "secondary_swell_wave_direction": 180,
            "secondary_swell_wave_period": 6,
            "sea_level_height_msl": 0.3,
            "air_temperature": 18,
        }
        defaults.update(kwargs)
        return WeatherData.objects.create(**defaults)

    return _make
