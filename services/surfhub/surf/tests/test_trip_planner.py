"""Tests for the trip planner service and views."""

from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from surf.models import SurfSpot, UserSurfSpotPreferences
from surf.services.scoring import baseline_surfability, has_complete_preferences
from surf.services.trip_planner import (
    aggregate_day_scores,
    find_spots_in_radius,
    haversine_annotation,
    score_spots_for_trip,
)
from weather.models import Source, WeatherData

User = get_user_model()


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def user(db):
    return User.objects.create_user(email="trip@test.com", password="testpass")


@pytest.fixture
def source(db):
    return Source.objects.create(name="test-source")


@pytest.fixture
def paris_spot(user):
    """Spot near Paris (48.86, 2.35)."""
    return SurfSpot.objects.create(
        name="Paris Spot",
        latitude=48.8566,
        longitude=2.3522,
        country="FR",
        region="Ile-de-France",
        created_by=user,
    )


@pytest.fixture
def hossegor_spot(user):
    """Spot near Hossegor (43.66, -1.44), ~560 km from Paris."""
    return SurfSpot.objects.create(
        name="Hossegor",
        latitude=43.6644,
        longitude=-1.4414,
        country="FR",
        region="Landes",
        created_by=user,
    )


@pytest.fixture
def biarritz_spot(user):
    """Spot near Biarritz (43.48, -1.56), ~570 km from Paris, ~25 km from Hossegor."""
    return SurfSpot.objects.create(
        name="Biarritz",
        latitude=43.4832,
        longitude=-1.5586,
        country="FR",
        region="Pays Basque",
        created_by=user,
    )


# ---------------------------------------------------------------------------
# baseline_surfability tests
# ---------------------------------------------------------------------------


class TestBaselineSurfability:
    def test_good_conditions(self):
        """Reasonable swell + moderate wind → high score."""
        row = {"swell_height": 1.5, "swell_period": 10, "wind_speed": 10}
        score = baseline_surfability(row)
        assert score is not None
        assert score == 1.0  # all within gates

    def test_flat_conditions(self):
        """Below minimum swell → low score."""
        row = {"swell_height": 0.1, "swell_period": 10, "wind_speed": 5}
        score = baseline_surfability(row)
        assert score is not None
        assert score < 0.5

    def test_blown_out(self):
        """Extreme wind → penalized."""
        row = {"swell_height": 2.0, "swell_period": 12, "wind_speed": 55}
        score = baseline_surfability(row)
        assert score is not None
        assert score < 0.5

    def test_no_data(self):
        """All None → None."""
        row = {"swell_height": None, "swell_period": None, "wind_speed": None}
        assert baseline_surfability(row) is None

    def test_partial_data(self):
        """Some data, some None → still scores."""
        row = {"swell_height": 1.5, "swell_period": None, "wind_speed": None}
        score = baseline_surfability(row)
        assert score is not None
        assert score > 0


# ---------------------------------------------------------------------------
# Haversine / spatial tests
# ---------------------------------------------------------------------------


class TestHaversineAnnotation:
    def test_distance_paris_to_hossegor(self, user, paris_spot, hossegor_spot):
        """Paris to Hossegor is ~647 km."""
        qs = SurfSpot.objects.filter(id__in=[paris_spot.id, hossegor_spot.id]).annotate(
            distance_km=haversine_annotation(48.8566, 2.3522)
        )

        distances = {s.name: s.distance_km for s in qs}
        assert distances["Paris Spot"] < 1  # self-distance near 0
        assert 600 < distances["Hossegor"] < 700

    def test_find_spots_in_radius_100km(self, user, paris_spot, hossegor_spot):
        """100 km radius from Paris should only find Paris Spot."""
        spots = find_spots_in_radius(user, 48.8566, 2.3522, 100)
        names = [s.name for s in spots]
        assert "Paris Spot" in names
        assert "Hossegor" not in names

    def test_find_spots_in_radius_700km(self, user, paris_spot, hossegor_spot):
        """700 km radius from Paris should find both."""
        spots = find_spots_in_radius(user, 48.8566, 2.3522, 700)
        names = [s.name for s in spots]
        assert "Paris Spot" in names
        assert "Hossegor" in names

    def test_find_spots_excludes_private_other_user(self, paris_spot):
        """Spots created by other users and private should be excluded."""
        other_user = User.objects.create_user(
            email="other@test.com", password="testpass"
        )
        SurfSpot.objects.create(
            name="Private Spot",
            latitude=48.9,
            longitude=2.4,
            created_by=other_user,
            visibility="private",
        )
        spots = find_spots_in_radius(other_user, 48.8566, 2.3522, 100)
        names = [s.name for s in spots]
        assert "Private Spot" in names
        # Paris Spot is created_by=user (fixture user), private by default
        assert "Paris Spot" not in names


# ---------------------------------------------------------------------------
# Day aggregation tests
# ---------------------------------------------------------------------------


class TestAggregateDayScores:
    def test_basic_aggregation(self):
        """best_score uses best 2h surfable window avg, not single best hour."""
        # Scores ramp from 0.5 to 0.85 across hours 6-19
        hourly = [(h, 0.5 + (h - 6) * 0.025) for h in range(6, 20)]
        cell = aggregate_day_scores(hourly, 7.0, 19.0, date(2026, 4, 6))
        assert cell.best_score is not None
        assert cell.avg_score is not None
        assert cell.best_hour == 19  # last hour has highest individual score
        # best_score = avg of best 2h surfable window (hours 18+19)
        h18_score = 0.5 + (18 - 6) * 0.025  # 0.80
        h19_score = 0.5 + (19 - 6) * 0.025  # 0.825
        expected_window = round((h18_score + h19_score) / 2, 2)
        assert cell.best_score == expected_window
        # best_score < best single hour score
        assert cell.best_score < round(h19_score, 2)

    def test_daylight_filtering(self):
        """Night hours are excluded."""
        hourly = [(3, 0.9), (12, 0.5), (23, 0.95)]
        cell = aggregate_day_scores(hourly, 7.0, 19.0, date(2026, 4, 6))
        # hour 3 and 23 are outside daylight (6-20), only 12 counts
        # Single hour below threshold → no 2h window → falls back to avg
        assert cell.best_score == 0.5
        assert cell.best_hour == 12

    def test_best_hours_consecutive(self):
        """Consecutive good hours formatted as range."""
        hourly = [(7, 0.6), (8, 0.7), (9, 0.65), (10, 0.3), (14, 0.55)]
        cell = aggregate_day_scores(hourly, 6.0, 20.0, date(2026, 4, 6))
        assert cell.best_hours is not None
        assert "7:00" in cell.best_hours
        assert "10:00" in cell.best_hours  # range end = last hour + 1

    def test_no_scores(self):
        """Empty hourly scores → None fields."""
        cell = aggregate_day_scores([], 7.0, 19.0, date(2026, 4, 6))
        assert cell.best_score is None
        assert cell.avg_score is None
        assert cell.best_hours is None

    def test_all_none_scores(self):
        """All None scores → None fields."""
        hourly = [(h, None) for h in range(6, 20)]
        cell = aggregate_day_scores(hourly, 7.0, 19.0, date(2026, 4, 6))
        assert cell.best_score is None

    def test_spike_penalized(self):
        """A single high hour surrounded by low hours scores below sustained good hours."""
        # Spot A: spike — one great hour, rest poor
        spike_hourly = [(h, 0.2) for h in range(6, 20)]
        spike_hourly[5] = (11, 0.9)  # single spike
        spike_cell = aggregate_day_scores(spike_hourly, 6.0, 20.0, date(2026, 4, 6))

        # Spot B: sustained — two consecutive good hours
        sustained_hourly = [(h, 0.3) for h in range(6, 20)]
        sustained_hourly[2] = (8, 0.7)
        sustained_hourly[3] = (9, 0.7)
        sustained_cell = aggregate_day_scores(
            sustained_hourly, 6.0, 20.0, date(2026, 4, 6)
        )

        # Spike has no 2h surfable window (0.9 surrounded by 0.2 < threshold)
        # → falls back to daylight avg (~0.25)
        # Sustained has a 2h window of 0.7 avg
        assert sustained_cell.best_score > spike_cell.best_score

    def test_no_surfable_window_fallback(self):
        """When no 2h window above threshold exists, falls back to daylight avg."""
        # All hours below threshold (0.5), no surfable window
        hourly = [(h, 0.3) for h in range(6, 20)]
        cell = aggregate_day_scores(hourly, 6.0, 20.0, date(2026, 4, 6))
        # Falls back to daylight average
        assert cell.best_score == cell.avg_score


# ---------------------------------------------------------------------------
# View tests
# ---------------------------------------------------------------------------


class TestPlanViews:
    @pytest.fixture(autouse=True)
    def setup(self, user):
        self.client = Client()
        self.client.login(email="trip@test.com", password="testpass")
        self.user = user

    def test_plan_page_loads(self):
        """GET /plan/ returns 200."""
        response = self.client.get(reverse("surf:plan"))
        assert response.status_code == 200
        assert b"Trip Planner" in response.content

    def test_plan_results_missing_lat(self):
        """POST without lat/lng returns error."""
        response = self.client.post(
            reverse("surf:plan_results"),
            {"radius": "100", "days": "3"},
            HTTP_HX_REQUEST="true",
        )
        assert response.status_code == 200
        assert b"set a location" in response.content

    def test_plan_results_no_spots(self):
        """POST with valid coords but no ranked spots in range."""
        response = self.client.post(
            reverse("surf:plan_results"),
            {"lat": "0", "lng": "0", "radius": "50", "days": "1"},
            HTTP_HX_REQUEST="true",
        )
        assert response.status_code == 200
        assert b"No matched spots found" in response.content

    def test_plan_results_with_spots(self, hossegor_spot, source):
        """POST returns matrix with ranked spots in range."""
        # Set up complete preferences so the spot lands in ranked
        prefs = UserSurfSpotPreferences.for_user_spot(self.user, hossegor_spot)
        prefs.best_swell_size_min = 1.0
        prefs.best_swell_size_max = 2.0
        prefs.best_swell_wave_period_min = 8
        prefs.best_swell_wave_period_max = 14
        prefs.best_swell_direction_min = 270
        prefs.best_swell_direction_max = 330
        prefs.best_wind_direction_min = 60
        prefs.best_wind_direction_max = 120
        prefs.best_wind_speed_min = 0
        prefs.best_wind_speed_max = 20
        prefs.save()

        # Create weather data for the spot
        now = timezone.now().replace(hour=12, minute=0, second=0, microsecond=0)
        for h in range(24):
            dt = now.replace(hour=h)
            WeatherData.objects.create(
                surfspot=hossegor_spot,
                source=source,
                datetime=dt,
                swell_wave_height=1.5,
                swell_wave_period=10,
                wind_speed=10,
            )

        response = self.client.post(
            reverse("surf:plan_results"),
            {
                "lat": str(hossegor_spot.latitude),
                "lng": str(hossegor_spot.longitude),
                "radius": "50",
                "days": "1",
            },
            HTTP_HX_REQUEST="true",
        )
        assert response.status_code == 200
        assert b"Hossegor" in response.content

    def test_spot_forecast_day_from_plan(self, hossegor_spot, source):
        """GET spot_forecast_day works for plan cell detail expansion."""
        now = timezone.now().replace(hour=12, minute=0, second=0, microsecond=0)
        for h in range(24):
            dt = now.replace(hour=h)
            WeatherData.objects.create(
                surfspot=hossegor_spot,
                source=source,
                datetime=dt,
                swell_wave_height=1.5,
                swell_wave_period=10,
                wind_speed=10,
            )

        today = date.today().isoformat()
        response = self.client.get(
            reverse(
                "surf:spot_forecast_day",
                kwargs={"spot_id": hossegor_spot.id, "day_date": today},
            ),
            HTTP_HX_REQUEST="true",
        )
        assert response.status_code == 200


# ---------------------------------------------------------------------------
# Incomplete preferences → discover
# ---------------------------------------------------------------------------


class TestIncompletePrefsDiscover:
    def test_direction_only_prefs_land_in_discover(self, user, hossegor_spot, source):
        """Spot with only direction windows should be in discover, not ranked."""
        prefs = UserSurfSpotPreferences.for_user_spot(user, hossegor_spot)
        prefs.best_swell_direction_min = 270
        prefs.best_swell_direction_max = 330
        prefs.best_wind_direction_min = 60
        prefs.best_wind_direction_max = 120
        prefs.save()

        assert has_complete_preferences(prefs) is False

        now = timezone.now().replace(hour=12, minute=0, second=0, microsecond=0)
        for h in range(24):
            WeatherData.objects.create(
                surfspot=hossegor_spot,
                source=source,
                datetime=now.replace(hour=h),
                swell_wave_height=1.5,
                swell_wave_period=10,
                wind_speed=10,
                swell_wave_direction=300,
                wind_direction=90,
            )

        spots = SurfSpot.objects.filter(id=hossegor_spot.id)
        ranked, discover = score_spots_for_trip(spots, now.date(), 1, user)
        assert len(ranked) == 0
        assert len(discover) == 1
        assert discover[0].spot_name == "Hossegor"

    def test_complete_prefs_land_in_ranked(self, user, hossegor_spot, source):
        """Spot with all 5 non-tide dimensions should be in ranked."""
        prefs = UserSurfSpotPreferences.for_user_spot(user, hossegor_spot)
        prefs.best_swell_direction_min = 270
        prefs.best_swell_direction_max = 330
        prefs.best_swell_size_min = 1.0
        prefs.best_swell_size_max = 2.0
        prefs.best_swell_wave_period_min = 8
        prefs.best_swell_wave_period_max = 14
        prefs.best_wind_direction_min = 60
        prefs.best_wind_direction_max = 120
        prefs.best_wind_speed_min = 0
        prefs.best_wind_speed_max = 15
        prefs.save()

        assert has_complete_preferences(prefs) is True

        now = timezone.now().replace(hour=12, minute=0, second=0, microsecond=0)
        for h in range(24):
            WeatherData.objects.create(
                surfspot=hossegor_spot,
                source=source,
                datetime=now.replace(hour=h),
                swell_wave_height=1.5,
                swell_wave_period=10,
                wind_speed=10,
                swell_wave_direction=300,
                wind_direction=90,
            )

        spots = SurfSpot.objects.filter(id=hossegor_spot.id)
        ranked, discover = score_spots_for_trip(spots, now.date(), 1, user)
        assert len(ranked) == 1
        assert len(discover) == 0
        assert ranked[0].spot_name == "Hossegor"
