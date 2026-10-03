"""Comprehensive test suite for surf app."""

from datetime import timedelta
from unittest.mock import MagicMock, patch

import pytest
from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.http import HttpResponse
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from surf.models import (
    SurfSession,
    SurfSpot,
    SurfSpotCheck,
    SurfSpotSessionStats,
    UserSurfSpotPreferences,
)
from surf.services import (
    can_edit_spot,
    can_view_spot,
    derive_spot_preferences,
    get_filtered_sessions,
    get_filtered_spots,
    get_insights_tab_context,
    get_session_condition_chart_data,
    get_session_detail_context,
    get_spot_check_detail_context,
    localize_to_utc,
    visible_spots,
)
from surf.services.analytics import (
    _bin_linear,
    _circular_percentile,
    _mean_angle,
    _percentile,
)
from surf.services.garmin import GarminCSVParser

User = get_user_model()


class SurfSpotModelTest(TestCase):
    """Test SurfSpot model functionality."""

    def setUp(self):
        self.user = User.objects.create_user(
            email="test@example.com", password="testpass123"
        )

    def test_surf_spot_creation(self):
        """Test creating a surf spot."""
        spot = SurfSpot.objects.create(
            name="Test Spot",
            country="PT",  # Test with 2-letter code
            region="Ericeira",
            latitude=39.4158,
            longitude=-9.4161,
            break_type="beach",
        )

        assert spot.name == "Test Spot"
        assert str(spot.country) == "PT"  # CountryField stores as 2-letter code
        assert spot.country.name == "Portugal"  # But .name gives full name
        assert spot.region == "Ericeira"
        assert float(spot.latitude) == 39.4158
        assert float(spot.longitude) == -9.4161
        assert spot.break_type == "beach"

    def test_surf_spot_optional_fields(self):
        """Test surf spot with minimal required fields."""
        spot = SurfSpot.objects.create(
            name="Minimal Spot",
            country="FR",
            latitude=1.0,
            longitude=1.0,
        )

        assert spot.region == ""  # CharField defaults to empty string
        assert spot.description == ""  # TextField defaults to empty string

    def test_is_swell_wave_period_in_range(self):
        spot = SurfSpot.objects.create(
            name="Period Spot",
            country="PT",
            latitude=39.4158,
            longitude=-9.4161,
            created_by=self.user,
        )
        prefs = UserSurfSpotPreferences.objects.create(
            user=self.user,
            spot=spot,
            best_swell_wave_period_min=8.0,
            best_swell_wave_period_max=16.0,
        )
        assert prefs.is_swell_wave_period_in_range(12.0) is True
        assert prefs.is_swell_wave_period_in_range(8.0) is True
        assert prefs.is_swell_wave_period_in_range(16.0) is True
        assert prefs.is_swell_wave_period_in_range(5.0) is False
        assert prefs.is_swell_wave_period_in_range(20.0) is False

    def test_is_swell_wave_period_in_range_not_configured(self):
        spot = SurfSpot.objects.create(
            name="No Period Spot",
            country="PT",
            latitude=40.0,
            longitude=-9.0,
            created_by=self.user,
        )
        prefs = UserSurfSpotPreferences.objects.create(user=self.user, spot=spot)
        assert prefs.is_swell_wave_period_in_range(10.0) is None


@pytest.mark.parametrize(
    ("country_input", "country_expected"),
    [
        ("FR", "France"),
        ("DE", "Germany"),
        ("ES", "Spain"),
        ("PT", "Portugal"),
    ],
)
@pytest.mark.django_db
def test_surf_spot_country_formats(country_input, country_expected):
    """Test surf spot creation with different country input formats."""
    # Each parametrize call gets unique coords via the country_input index mapping
    lat_map = {"FR": 1.0, "DE": 2.0, "ES": 3.0, "PT": 4.0}
    spot = SurfSpot.objects.create(
        name="Test Spot",
        country=country_input,
        latitude=lat_map[country_input],
        longitude=lat_map[country_input],
    )

    assert spot.country.name == country_expected
    assert str(spot.country) == country_input  # Stores the input ISO code


@pytest.mark.parametrize(
    ("spot_name", "country_input", "expected_str", "lat", "lon"),
    [
        ("Sagres", "PT", "Sagres (Portugal)", 37.0, -8.9),
        ("La Gravière", "FR", "La Gravière (France)", 44.0, -1.5),
        ("Mundaka", "ES", "Mundaka (Spain)", 43.4, -2.7),
    ],
)
@pytest.mark.django_db
def test_surf_spot_str_representation(spot_name, country_input, expected_str, lat, lon):
    """Test string representation of surf spot with different countries."""
    spot = SurfSpot.objects.create(
        name=spot_name, country=country_input, latitude=lat, longitude=lon
    )
    assert str(spot) == expected_str


class SurfSessionModelTest(TestCase):
    """Test SurfSession model functionality."""

    def setUp(self):
        self.user = User.objects.create_user(
            email="test@example.com", password="testpass123"
        )

        self.spot = SurfSpot.objects.create(
            name="Test Spot",
            country="PT",
            latitude=39.4158,
            longitude=-9.4161,
            created_by=self.user,
        )

    def test_surf_session_creation(self):
        """Test creating a surf session."""
        session_time = timezone.now()

        session = SurfSession.objects.create(
            user=self.user,
            surfspot=self.spot,
            datetime=session_time,
            title="Epic Session",
            distance=1500.5,
            session_time=timedelta(hours=2, minutes=30),
            total_waves=15,
            surf_condition_rating=4,
            personal_rating=5,
            crowd_rating=3,
        )

        assert session.user == self.user
        assert session.surfspot == self.spot
        assert session.title == "Epic Session"
        assert session.distance == 1500.5
        assert session.total_waves == 15
        assert session.surf_condition_rating == 4
        assert session.personal_rating == 5
        assert session.crowd_rating == 3

    def test_surf_session_str_representation(self):
        """Test string representation includes user, spot and date."""
        session_time = timezone.now()

        session = SurfSession.objects.create(
            user=self.user,
            surfspot=self.spot,
            datetime=session_time,
            title="Test Session",
        )

        expected = f"{self.user.email} - {self.spot.name} ({session_time.date()})"
        assert str(session) == expected

    def test_surf_session_without_title(self):
        """Test session string representation without title."""
        session_time = timezone.now()

        session = SurfSession.objects.create(
            user=self.user, surfspot=self.spot, datetime=session_time
        )

        expected = f"{self.user.email} - {self.spot.name} ({session_time.date()})"
        assert str(session) == expected

    def test_wave_size_field(self):
        """Test wave_size field with valid choices."""
        session = SurfSession.objects.create(
            user=self.user,
            surfspot=self.spot,
            datetime=timezone.now(),
            wave_size="chest-head",
        )
        assert session.wave_size == "chest-head"
        assert session.get_wave_size_display() == "Chest to Head"

    def test_wave_size_blank(self):
        """Test wave_size field is optional."""
        session = SurfSession.objects.create(
            user=self.user,
            surfspot=self.spot,
            datetime=timezone.now(),
        )
        assert session.wave_size == ""


class SurfViewsTest(TestCase):
    """Test surf app views."""

    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(
            email="test@example.com", password="testpass123"
        )

        self.spot = SurfSpot.objects.create(
            name="Test Spot",
            country="PT",
            latitude=39.4158,
            longitude=-9.4161,
            created_by=self.user,
        )

        self.session = SurfSession.objects.create(
            user=self.user,
            surfspot=self.spot,
            datetime=timezone.now(),
            title="Test Session",
        )

    def test_home_view_requires_login(self):
        """Test home view requires authentication."""
        response = self.client.get(reverse("surf:home"))
        assert response.status_code == 302  # Redirect to login

    def test_home_view_authenticated(self):
        """Test home view with authenticated user."""
        self.client.login(email="test@example.com", password="testpass123")
        response = self.client.get(reverse("surf:home"))
        assert response.status_code == 200
        self.assertContains(response, "Recent Activity")

    def test_spot_list_view(self):
        """Test spot list view."""
        self.client.login(email="test@example.com", password="testpass123")
        response = self.client.get(reverse("surf:spot_list"))
        assert response.status_code == 200
        self.assertContains(response, "Test Spot")

    @patch("surf.services.forecast.fetch_forecast_for_spot")
    def test_spot_detail_view(self, mock_fetch: MagicMock) -> None:
        """Test spot detail view."""
        self.client.login(email="test@example.com", password="testpass123")
        response = self.client.get(reverse("surf:spot_detail", args=[self.spot.id]))
        assert response.status_code == 200
        self.assertContains(response, "Test Spot")

    def test_session_list_view(self):
        """Test session list view."""
        self.client.login(email="test@example.com", password="testpass123")
        response = self.client.get(reverse("surf:session_list"))
        assert response.status_code == 200
        self.assertContains(response, "Test Session")
        # Check that bulk actions are included in template
        self.assertContains(
            response, 'x-data="{ selectedSessions: [], selectAll: false }"'
        )
        self.assertContains(response, 'x-show="selectedSessions.length > 0"')
        self.assertContains(response, "Delete Selected")
        self.assertContains(response, "session-checkbox")

    def test_session_detail_view(self):
        """Test session detail view."""
        self.client.login(email="test@example.com", password="testpass123")
        response = self.client.get(
            reverse("surf:session_detail", args=[self.session.id])
        )
        assert response.status_code == 200
        self.assertContains(response, "Test Session")

    def test_session_create_view_get(self):
        """Test session create form is accessible."""
        self.client.login(email="test@example.com", password="testpass123")
        response = self.client.get(reverse("surf:session_create", args=[self.spot.id]))
        assert response.status_code == 200
        self.assertContains(response, "Add Session")
        self.assertContains(response, "Wave size")

    def test_session_create_view_post(self):
        """Test creating a session with wave_size via form."""
        self.client.login(email="test@example.com", password="testpass123")
        response = self.client.post(
            reverse("surf:session_create", args=[self.spot.id]),
            {
                "datetime": "2025-06-15T10:00",
                "wave_size": "waist-chest",
                "surf_condition_rating": 4,
                "personal_rating": 3,
            },
        )
        assert response.status_code == 302  # redirect on success
        session = SurfSession.objects.get(wave_size="waist-chest")
        assert session.surfspot == self.spot
        assert session.user == self.user

    def test_session_edit_view(self):
        """Test session edit view."""
        self.client.login(email="test@example.com", password="testpass123")
        response = self.client.get(reverse("surf:session_edit", args=[self.session.id]))
        assert response.status_code == 200
        self.assertContains(response, "Edit")

    def test_session_delete_view(self):
        """Test session delete functionality."""
        self.client.login(email="test@example.com", password="testpass123")

        # Verify session exists
        assert SurfSession.objects.filter(id=self.session.id).exists()

        # Delete session
        response = self.client.post(
            reverse("surf:session_delete", args=[self.session.id])
        )

        # Should redirect to session list
        assert response.status_code == 302
        assert response.url == reverse("surf:session_list")

        # Verify session is deleted
        assert not SurfSession.objects.filter(id=self.session.id).exists()

    def test_session_delete_unauthorized(self):
        """Test session delete by wrong user."""
        # Create another user
        User.objects.create_user(email="other@example.com", password="testpass123")

        self.client.login(email="other@example.com", password="testpass123")

        # Try to delete session owned by different user
        response = self.client.post(
            reverse("surf:session_delete", args=[self.session.id])
        )

        # Should return 404 (get_object_or_404 filters by user)
        assert response.status_code == 404

        # Verify session still exists
        assert SurfSession.objects.filter(id=self.session.id).exists()

    def test_session_bulk_delete_view(self):
        """Test bulk deletion of multiple sessions."""
        # Create additional sessions
        session2 = SurfSession.objects.create(
            user=self.user,
            surfspot=self.spot,
            datetime=timezone.now(),
            title="Test Session 2",
        )
        session3 = SurfSession.objects.create(
            user=self.user,
            surfspot=self.spot,
            datetime=timezone.now(),
            title="Test Session 3",
        )

        self.client.login(email="test@example.com", password="testpass123")

        # Verify all sessions exist
        assert SurfSession.objects.filter(user=self.user).count() == 3

        # Bulk delete sessions
        response = self.client.post(
            reverse("surf:session_bulk_delete"),
            data={"session_ids": [self.session.id, session2.id]},
        )

        # Should redirect to session list
        assert response.status_code == 302
        assert response.url == reverse("surf:session_list")

        # Verify only selected sessions are deleted
        assert not SurfSession.objects.filter(id=self.session.id).exists()
        assert not SurfSession.objects.filter(id=session2.id).exists()
        assert SurfSession.objects.filter(id=session3.id).exists()

    def test_session_bulk_delete_no_selection(self):
        """Test bulk delete with no sessions selected."""
        self.client.login(email="test@example.com", password="testpass123")

        # Try bulk delete with no session_ids
        response = self.client.post(reverse("surf:session_bulk_delete"), data={})

        # Should redirect to session list
        assert response.status_code == 302
        assert response.url == reverse("surf:session_list")

        # Verify session still exists
        assert SurfSession.objects.filter(id=self.session.id).exists()

    def test_spot_create_view(self):
        """Test spot create view."""
        self.client.login(email="test@example.com", password="testpass123")
        response = self.client.get(reverse("surf:spot_create"))
        assert response.status_code == 200
        self.assertContains(response, "Add New Surf Spot")

    @patch("surf.views.fetch_forecast_for_spot")
    def test_spot_create_post(self, mock_fetch):
        """Test creating a new spot via POST."""
        self.client.login(email="test@example.com", password="testpass123")

        form_data = {
            "name": "New Spot",
            "country": "ES",
            "region": "Galicia",
            "latitude": 43.3623,
            "longitude": -8.4115,
            "break_type": "beach",
        }

        response = self.client.post(reverse("surf:spot_create"), data=form_data)

        # Should redirect to spot list
        assert response.status_code == 302

        # Verify spot was created
        new_spot = SurfSpot.objects.get(name="New Spot")
        assert str(new_spot.country) == "ES"
        assert new_spot.region == "Galicia"


@pytest.mark.parametrize(
    ("spot_name", "country_code", "region", "expected_country_name", "lat", "lon"),
    [
        ("Ericeira", "PT", "Lisboa", "Portugal", 39.0, -9.4),
        ("Hossegor", "FR", "Landes", "France", 43.7, -1.4),
        ("San Sebastian", "ES", "Basque Country", "Spain", 43.3, -2.0),
    ],
)
@pytest.mark.django_db
@patch("surf.views.fetch_forecast_for_spot")
def test_spot_creation_different_countries(
    mock_fetch: MagicMock,
    spot_name: str,
    country_code: str,
    region: str,
    expected_country_name: str,
    lat: float,
    lon: float,
) -> None:
    """Test creating surf spots from different countries via form submission."""
    from django.test import Client
    from django.urls import reverse

    from users.models import CustomUser

    client = Client()
    _ = CustomUser.objects.create_user(email="test@example.com", password="testpass123")
    client.login(email="test@example.com", password="testpass123")

    form_data = {
        "name": spot_name,
        "country": country_code,
        "region": region,
        "latitude": lat,
        "longitude": lon,
        "break_type": "beach",
    }

    response = client.post(reverse("surf:spot_create"), data=form_data)

    # Should redirect successfully
    assert response.status_code == 302

    # Verify spot was created with correct country
    new_spot = SurfSpot.objects.get(name=spot_name)
    assert str(new_spot.country) == country_code
    assert new_spot.country.name == expected_country_name
    assert new_spot.region == region


# Pytest fixtures for UniqueConstraint tests
@pytest.fixture
def user1():
    """Create and return first test user."""
    return User.objects.create_user(email="user1@example.com", password="testpass123")


@pytest.fixture
def user2():
    """Create and return second test user."""
    return User.objects.create_user(email="user2@example.com", password="testpass123")


@pytest.fixture
def base_spot_data():
    """Return base data for creating surf spots."""
    return {
        "name": "Test Beach",
        "country": "PT",
        "region": "Ericeira",
        "latitude": 39.4158,
        "longitude": -9.4161,
        "break_type": "beach",
    }


# UniqueConstraint tests using pytest parametrize
@pytest.mark.django_db
class TestSurfSpotUniqueConstraint:
    """Test UniqueConstraint: name+latitude+longitude must be globally unique."""

    def test_cannot_create_duplicate_name_and_coordinates(self, user1, base_spot_data):
        """Same name and coordinates cannot be created twice (globally)."""
        spot1 = SurfSpot.objects.create(**base_spot_data, created_by=user1)
        assert spot1.name == "Test Beach"

        with pytest.raises(IntegrityError):
            SurfSpot.objects.create(**base_spot_data, created_by=user1)

    def test_different_users_cannot_create_same_name_at_same_location(
        self, user1, user2, base_spot_data
    ):
        """Different users cannot create spots with same name at same coordinates."""
        SurfSpot.objects.create(**base_spot_data, created_by=user1)

        with pytest.raises(IntegrityError):
            SurfSpot.objects.create(**base_spot_data, created_by=user2)

    def test_same_name_different_coordinates_is_allowed(self, user1, base_spot_data):
        """Same name is allowed if coordinates differ."""
        spot1 = SurfSpot.objects.create(**base_spot_data, created_by=user1)

        different_coords_data = base_spot_data.copy()
        different_coords_data["latitude"] = 40.0000
        different_coords_data["longitude"] = -8.0000

        spot2 = SurfSpot.objects.create(**different_coords_data, created_by=user1)

        assert spot1.name == spot2.name == "Test Beach"
        assert spot1.id != spot2.id

    def test_same_coordinates_different_name_is_allowed(self, user1, base_spot_data):
        """Same coordinates are allowed if name differs."""
        spot1 = SurfSpot.objects.create(**base_spot_data, created_by=user1)

        different_name_data = base_spot_data.copy()
        different_name_data["name"] = "Different Beach"

        spot2 = SurfSpot.objects.create(**different_name_data, created_by=user1)

        assert spot1.id != spot2.id

    def test_user_can_create_different_spots(self, user1, base_spot_data):
        """The same user can create spots with different names at different locations."""
        spot1 = SurfSpot.objects.create(**base_spot_data, created_by=user1)

        different_spot_data = base_spot_data.copy()
        different_spot_data["name"] = "Different Beach"
        different_spot_data["latitude"] = 40.0000
        different_spot_data["longitude"] = -8.0000

        spot2 = SurfSpot.objects.create(**different_spot_data, created_by=user1)

        assert spot1.name == "Test Beach"
        assert spot2.name == "Different Beach"
        assert spot1.created_by == spot2.created_by == user1
        assert spot1.id != spot2.id

    @pytest.mark.parametrize(
        ("user1_spot_name", "user2_spot_name", "lat2", "lon2", "should_raise"),
        [
            # Same name, different users, different coords - OK
            ("Ericeira", "Ericeira", 40.0, -8.0, False),
            # Same name, different users, same coords - FAIL
            ("Sagres", "Sagres", 39.4158, -9.4161, True),
        ],
    )
    def test_multiple_spot_names_different_users(
        self,
        user1,
        user2,
        base_spot_data,
        user1_spot_name,
        user2_spot_name,
        lat2,
        lon2,
        should_raise,
    ):
        """Test various combinations of spot names for different users."""
        user1_data = base_spot_data.copy()
        user1_data["name"] = user1_spot_name
        SurfSpot.objects.create(**user1_data, created_by=user1)

        user2_data = base_spot_data.copy()
        user2_data["name"] = user2_spot_name
        user2_data["latitude"] = lat2
        user2_data["longitude"] = lon2

        if should_raise:
            with pytest.raises(IntegrityError):
                SurfSpot.objects.create(**user2_data, created_by=user2)
        else:
            spot2 = SurfSpot.objects.create(**user2_data, created_by=user2)
            assert spot2.name == user2_spot_name
            assert spot2.created_by == user2

    @pytest.mark.parametrize(
        ("first_name", "second_name", "lat2", "lon2", "should_fail"),
        [
            # Same name, same coords, same user - FAIL
            ("Ericeira", "Ericeira", 39.4158, -9.4161, True),
            # Same name, different coords - OK
            ("Sagres", "Sagres", 40.0, -8.0, False),
            # Different names, same coords - OK
            ("Nazaré", "Praia da Nazaré", 39.4158, -9.4161, False),
            # Different names, different coords - OK
            ("Hossegor", "La Gravière", 40.0, -8.0, False),
        ],
    )
    def test_multiple_spot_names_same_user(
        self, user1, base_spot_data, first_name, second_name, lat2, lon2, should_fail
    ):
        """Test various combinations of spot names for the same user."""
        first_data = base_spot_data.copy()
        first_data["name"] = first_name
        spot1 = SurfSpot.objects.create(**first_data, created_by=user1)

        second_data = base_spot_data.copy()
        second_data["name"] = second_name
        second_data["latitude"] = lat2
        second_data["longitude"] = lon2

        if should_fail:
            with pytest.raises(IntegrityError):
                SurfSpot.objects.create(**second_data, created_by=user1)
        else:
            spot2 = SurfSpot.objects.create(**second_data, created_by=user1)
            assert spot1.name == first_name
            assert spot2.name == second_name
            assert spot1.created_by == spot2.created_by == user1
            assert spot1.id != spot2.id

    def test_spot_without_created_by_field(self, base_spot_data):
        """Test creating spots without created_by (still subject to name+coords constraint)."""
        spot1 = SurfSpot.objects.create(**base_spot_data)
        assert spot1.created_by is None

        # Same name + same coords must fail even without created_by
        with pytest.raises(IntegrityError):
            SurfSpot.objects.create(**base_spot_data)

    def test_spot_without_created_by_different_coords(self, base_spot_data):
        """Spots without created_by can share name if coords differ."""
        spot1 = SurfSpot.objects.create(**base_spot_data)

        different_coords_data = base_spot_data.copy()
        different_coords_data["latitude"] = 40.0000
        different_coords_data["longitude"] = -8.0000

        spot2 = SurfSpot.objects.create(**different_coords_data)
        assert spot2.created_by is None
        assert spot1.name == spot2.name == "Test Beach"

    @pytest.mark.parametrize(
        ("lat1", "lng1", "lat2", "lng2", "name2", "should_fail"),
        [
            # Same name + same coords - FAIL
            (39.4158, -9.4161, 39.4158, -9.4161, "Test Beach", True),
            # Same name + different coords - OK
            (39.4158, -9.4161, 40.0000, -8.0000, "Test Beach", False),
            # Different name + same coords - OK
            (39.4158, -9.4161, 39.4158, -9.4161, "Second Spot", False),
            # Different name + different coords - OK
            (39.4158, -9.4161, 40.0000, -9.4161, "Second Spot", False),
        ],
    )
    def test_coordinate_constraint_variations(
        self, user1, base_spot_data, lat1, lng1, lat2, lng2, name2, should_fail
    ):
        """Test various coordinate/name combinations for the global constraint."""
        first_data = base_spot_data.copy()
        first_data["name"] = "Test Beach"
        first_data["latitude"] = lat1
        first_data["longitude"] = lng1
        spot1 = SurfSpot.objects.create(**first_data, created_by=user1)

        second_data = base_spot_data.copy()
        second_data["name"] = name2
        second_data["latitude"] = lat2
        second_data["longitude"] = lng2

        if should_fail:
            with pytest.raises(IntegrityError):
                SurfSpot.objects.create(**second_data, created_by=user1)
        else:
            spot2 = SurfSpot.objects.create(**second_data, created_by=user1)
            assert spot1.id != spot2.id


class SurfSpotVisibilityTest(TestCase):
    """Test SurfSpot visibility field and public spot access."""

    def setUp(self):
        self.user = User.objects.create_user(
            email="owner@example.com", password="testpass123"
        )
        self.other_user = User.objects.create_user(
            email="other@example.com", password="testpass123"
        )
        self.private_spot = SurfSpot.objects.create(
            name="Private Spot",
            country="PT",
            latitude=39.0,
            longitude=-9.0,
            created_by=self.user,
            visibility="private",
        )
        self.public_spot = SurfSpot.objects.create(
            name="Public Spot",
            country="PT",
            latitude=40.0,
            longitude=-9.0,
            created_by=self.user,
            visibility="public",
        )

    def test_default_visibility_is_private(self):
        spot = SurfSpot.objects.create(
            name="Default Spot",
            country="FR",
            latitude=44.0,
            longitude=-1.0,
            created_by=self.user,
        )
        assert spot.visibility == "private"

    def test_public_spot_visible_to_other_user(self):
        """Other user can see public spots via visible_spots."""
        from surf.services import visible_spots

        visible = visible_spots(self.other_user)
        assert self.public_spot in visible
        assert self.private_spot not in visible

    def test_owner_sees_own_private_spot(self):
        """Owner sees their own private spots."""
        from surf.services import visible_spots

        visible = visible_spots(self.user)
        assert self.private_spot in visible
        assert self.public_spot in visible


# CSV Parser Tests
@pytest.mark.parametrize(
    ("csv_content", "expected_count", "expected_session_time", "expected_title"),
    [
        # Valid CSV with correct HH:MM:SS format
        (
            '''Activity Type,Date,Favorite,Title,Distance,Calories,session_time_surf,Avg HR,Max HR,Aerobic TE,Avg Speed,Max Speed,Training Stress Score®,Body Battery Drain,Decompression,Best Lap Time,Number of Laps,Total Waves,Longest Wave,Max Speed,Surf Time,Total Surf Distance,Avg Surf Speed,Moving Time,Elapsed Time
Surfing,2025-10-11 17:26:25,true,"Praia do Campelo","6,70","715","1:35","117","171","2,3","4,2","23,1","0,0","-6","No","01:34:42","1","20","205","23,1","15:33","2,47","11,0","01:05:02","01:34:42"''',
            1,
            "1:34:42",
            "Praia do Campelo",
        ),
        # Valid CSV with 2+ hour session
        (
            '''Activity Type,Date,Favorite,Title,Distance,Calories,session_time_surf,Avg HR,Max HR,Aerobic TE,Avg Speed,Max Speed,Training Stress Score®,Body Battery Drain,Decompression,Best Lap Time,Number of Laps,Total Waves,Longest Wave,Max Speed,Surf Time,Total Surf Distance,Avg Surf Speed,Moving Time,Elapsed Time
Surfing,2025-10-11 17:26:25,true,"Long Session","8,30","1006","2:16","114","161","2,3","3,6","24,8","0,0","-6","No","02:16:57","1","16","167","23,9","10:49","1,48","10,7","01:10:41","02:16:57"''',
            1,
            "2:16:57",
            "Long Session",
        ),
        # Valid CSV with short session
        (
            '''Activity Type,Date,Favorite,Title,Distance,Calories,session_time_surf,Avg HR,Max HR,Aerobic TE,Avg Speed,Max Speed,Training Stress Score®,Body Battery Drain,Decompression,Best Lap Time,Number of Laps,Total Waves,Longest Wave,Max Speed,Surf Time,Total Surf Distance,Avg Surf Speed,Moving Time,Elapsed Time
Surfing,2025-10-11 17:26:25,false,"Quick Surf","2,24","302","00:58","96","145","1,1","2,3","13,5","0,0","-6","No","00:58:01","1","3","130","13,3","1:58","0,30","8,0","00:29:39","00:58:01"''',
            1,
            "0:58:01",
            "Quick Surf",
        ),
        # Multiple sessions in one CSV
        (
            '''Activity Type,Date,Favorite,Title,Distance,Calories,session_time_surf,Avg HR,Max HR,Aerobic TE,Avg Speed,Max Speed,Training Stress Score®,Body Battery Drain,Decompression,Best Lap Time,Number of Laps,Total Waves,Longest Wave,Max Speed,Surf Time,Total Surf Distance,Avg Surf Speed,Moving Time,Elapsed Time
Surfing,2025-10-11 17:26:25,true,"Session 1","6,70","715","1:35","117","171","2,3","4,2","23,1","0,0","-6","No","01:34:42","1","20","205","23,1","15:33","2,47","11,0","01:05:02","01:34:42"
Surfing,2025-10-12 08:30:00,false,"Session 2","4,50","600","1:15","120","165","2,0","3,5","20,0","0,0","-5","No","01:15:30","1","12","150","20,0","10:00","1,50","10,0","00:50:00","01:15:30"''',
            2,
            None,  # Skip time check for multi-session test
            None,
        ),
    ],
)
@pytest.mark.django_db
def test_csv_parser_valid_formats(
    csv_content, expected_count, expected_session_time, expected_title
):
    """Test CSV parser with various valid time formats."""
    parser = GarminCSVParser(csv_content)
    activities = parser.parse_activities_csv()

    assert len(activities) == expected_count

    if expected_count == 1 and expected_session_time:
        activity = activities[0]
        # Check that elapsed_time is always set correctly
        assert str(activity["elapsed_time"]) == expected_session_time
        assert activity["title"] == expected_title
        # session_time may be None if format is invalid (warnings in parser.errors)


@pytest.mark.parametrize(
    ("csv_content", "expected_error_substring"),
    [
        # Invalid format: MM:SS instead of HH:MM:SS
        (
            '''Activity Type,Date,Favorite,Title,Distance,Calories,session_time_surf,Avg HR,Max HR,Aerobic TE,Avg Speed,Max Speed,Training Stress Score®,Body Battery Drain,Decompression,Best Lap Time,Number of Laps,Total Waves,Longest Wave,Max Speed,Surf Time,Total Surf Distance,Avg Surf Speed,Moving Time,Elapsed Time
Surfing,2025-10-11 17:26:25,true,"Invalid Time","6,70","715","1:35","117","171","2,3","4,2","23,1","0,0","-6","No","01:34:42","1","20","205","23,1","15:33","2,47","11,0","01:05:02","34:42"''',
            "Invalid duration format (expected HH:MM:SS): 34:42",
        ),
        # Invalid format: single number
        (
            '''Activity Type,Date,Favorite,Title,Distance,Calories,session_time_surf,Avg HR,Max HR,Aerobic TE,Avg Speed,Max Speed,Training Stress Score®,Body Battery Drain,Decompression,Best Lap Time,Number of Laps,Total Waves,Longest Wave,Max Speed,Surf Time,Total Surf Distance,Avg Surf Speed,Moving Time,Elapsed Time
Surfing,2025-10-11 17:26:25,true,"Bad Format","6,70","715","1:35","117","171","2,3","4,2","23,1","0,0","-6","No","01:34:42","1","20","205","23,1","15:33","2,47","11,0","01:05:02","5642"''',
            "Invalid duration format (expected HH:MM:SS): 5642",
        ),
        # Empty Elapsed Time
        (
            '''Activity Type,Date,Favorite,Title,Distance,Calories,session_time_surf,Avg HR,Max HR,Aerobic TE,Avg Speed,Max Speed,Training Stress Score®,Body Battery Drain,Decompression,Best Lap Time,Number of Laps,Total Waves,Longest Wave,Max Speed,Surf Time,Total Surf Distance,Avg Surf Speed,Moving Time,Elapsed Time
Surfing,2025-10-11 17:26:25,true,"Empty Time","6,70","715","1:35","117","171","2,3","4,2","23,1","0,0","-6","No","01:34:42","1","20","205","23,1","15:33","2,47","11,0","01:05:02",""''',
            "Invalid duration format (expected HH:MM:SS): ",
        ),
    ],
)
@pytest.mark.django_db
def test_csv_parser_invalid_formats(csv_content, expected_error_substring):
    """Test CSV parser handles invalid time formats with proper warnings."""
    parser = GarminCSVParser(csv_content)
    activities = parser.parse_activities_csv()

    # Activity should still be imported (with warning about invalid elapsed_time)
    assert len(activities) == 1
    assert len(parser.errors) > 0

    # Check warning message contains expected information
    warning_found = False
    for error in parser.errors:
        if expected_error_substring in error and (
            "Invalid Time" in error or "Bad Format" in error or "Empty Time" in error
        ):
            warning_found = True
            break

    assert warning_found, (
        f"Expected warning with '{expected_error_substring}' not found. Warnings: {parser.errors}"
    )

    # Verify elapsed_time is None when invalid
    assert activities[0]["elapsed_time"] is None


@pytest.mark.parametrize(
    ("csv_content", "expected_distance", "expected_waves", "expected_favorite"),
    [
        # Test distance parsing with German decimal format
        (
            '''Activity Type,Date,Favorite,Title,Distance,Calories,session_time_surf,Avg HR,Max HR,Aerobic TE,Avg Speed,Max Speed,Training Stress Score®,Body Battery Drain,Decompression,Best Lap Time,Number of Laps,Total Waves,Longest Wave,Max Speed,Surf Time,Total Surf Distance,Avg Surf Speed,Moving Time,Elapsed Time
Surfing,2025-10-11 17:26:25,true,"Test","6,70","715","1:35","117","171","2,3","4,2","23,1","0,0","-6","No","01:34:42","1","20","205","23,1","15:33","2,47","11,0","01:05:02","01:34:42"''',
            6.70,
            20,
            True,
        ),
        # Test favorite=false
        (
            '''Activity Type,Date,Favorite,Title,Distance,Calories,session_time_surf,Avg HR,Max HR,Aerobic TE,Avg Speed,Max Speed,Training Stress Score®,Body Battery Drain,Decompression,Best Lap Time,Number of Laps,Total Waves,Longest Wave,Max Speed,Surf Time,Total Surf Distance,Avg Surf Speed,Moving Time,Elapsed Time
Surfing,2025-10-11 17:26:25,false,"Test","4,50","600","1:15","120","165","2,0","3,5","20,0","0,0","-5","No","01:15:30","1","12","150","20,0","10:00","1,50","10,0","00:50:00","01:15:30"''',
            4.50,
            12,
            False,
        ),
    ],
)
@pytest.mark.django_db
def test_csv_parser_field_parsing(
    csv_content, expected_distance, expected_waves, expected_favorite
):
    """Test CSV parser correctly parses various field types."""
    parser = GarminCSVParser(csv_content)
    activities = parser.parse_activities_csv()

    assert len(activities) == 1
    activity = activities[0]

    assert activity["distance"] == expected_distance
    assert activity["total_waves"] == expected_waves
    assert activity["favorite"] == expected_favorite


@pytest.mark.parametrize(
    ("csv_content", "expected_activities"),
    [
        # CSV with only non-surfing activities
        (
            '''Activity Type,Date,Favorite,Title,Distance,Calories,Session Time,Moving Time,Elapsed Time
Running,2025-10-11 17:26:25,true,"Morning Run","5,00","500","00:30:00","00:30:00","00:30:00"
Cycling,2025-10-11 18:00:00,false,"Evening Ride","15,00","400","01:00:00","01:00:00","01:00:00"''',
            0,
        ),
        # CSV with mixed activities (only surfing should be parsed)
        (
            '''Activity Type,Date,Favorite,Title,Distance,Calories,session_time_surf,Avg HR,Max HR,Aerobic TE,Avg Speed,Max Speed,Training Stress Score®,Body Battery Drain,Decompression,Best Lap Time,Number of Laps,Total Waves,Longest Wave,Max Speed,Surf Time,Total Surf Distance,Avg Surf Speed,Moving Time,Elapsed Time
Running,2025-10-11 08:00:00,true,"Morning Run","5,00","500","00:30:00","120","150","2,0","10,0","12,0","0,0","-5","No","00:30:00","1","0","0","12,0","0:00","0,00","0,0","00:30:00","00:30:00"
Surfing,2025-10-11 17:26:25,true,"Epic Surf","6,70","715","1:35","117","171","2,3","4,2","23,1","0,0","-6","No","01:34:42","1","20","205","23,1","15:33","2,47","11,0","01:05:02","01:34:42"
Cycling,2025-10-11 18:00:00,false,"Evening Ride","15,00","400","01:00:00","130","160","2,5","25,0","30,0","0,0","-4","No","01:00:00","1","0","0","30,0","0:00","0,00","0,0","01:00:00","01:00:00"''',
            1,
        ),
    ],
)
@pytest.mark.django_db
def test_csv_parser_activity_type_filtering(csv_content, expected_activities):
    """Test CSV parser only processes surfing activities."""
    parser = GarminCSVParser(csv_content)
    activities = parser.parse_activities_csv()

    assert len(activities) == expected_activities

    if expected_activities > 0:
        # Verify it's a surfing activity
        assert activities[0]["title"] == "Epic Surf"


# CSV Upload Update Mode Tests
@pytest.fixture
def user_for_update():
    """Create test user for update mode tests."""
    return User.objects.create_user(email="test@example.com", password="testpass123")


@pytest.fixture
def spot_for_update(user_for_update):
    """Create test surf spot for update mode tests."""
    return SurfSpot.objects.create(
        name="Test Spot",
        country="PT",
        latitude=39.0,
        longitude=-9.0,
        created_by=user_for_update,
    )


@pytest.mark.parametrize(
    (
        "csv_initial",
        "csv_updated",
        "update_mode",
        "expected_created",
        "expected_updated",
        "expected_skipped",
    ),
    [
        # Case 1: Update mode OFF - skip duplicates
        (
            '''Activity Type,Date,Favorite,Title,Distance,Calories,session_time_surf,Avg HR,Max HR,Aerobic TE,Avg Speed,Max Speed,Training Stress Score®,Body Battery Drain,Decompression,Best Lap Time,Number of Laps,Total Waves,Longest Wave,Max Speed,Surf Time,Total Surf Distance,Avg Surf Speed,Moving Time,Elapsed Time
Surfing,2025-10-11 17:26:25,true,"Test Session","6,70","715","1:35","117","171","2,3","4,2","23,1","0,0","-6","No","01:34:42","1","20","205","23,1","15:33","2,47","11,0","01:05:02","01:34:42"''',
            '''Activity Type,Date,Favorite,Title,Distance,Calories,session_time_surf,Avg HR,Max HR,Aerobic TE,Avg Speed,Max Speed,Training Stress Score®,Body Battery Drain,Decompression,Best Lap Time,Number of Laps,Total Waves,Longest Wave,Max Speed,Surf Time,Total Surf Distance,Avg Surf Speed,Moving Time,Elapsed Time
Surfing,2025-10-11 17:26:25,true,"Test Session","6,70","715","1:35","117","171","2,3","4,2","23,1","0,0","-6","No","01:34:42","1","20","205","23,1","15:33","2,47","11,0","01:05:02","01:34:42"''',
            False,  # update_mode OFF
            0,  # expected_created on second upload
            0,  # expected_updated
            1,  # expected_skipped
        ),
        # Case 2: Update mode ON - update changed sessions
        (
            '''Activity Type,Date,Favorite,Title,Distance,Calories,session_time_surf,Avg HR,Max HR,Aerobic TE,Avg Speed,Max Speed,Training Stress Score®,Body Battery Drain,Decompression,Best Lap Time,Number of Laps,Total Waves,Longest Wave,Max Speed,Surf Time,Total Surf Distance,Avg Surf Speed,Moving Time,Elapsed Time
Surfing,2025-10-11 17:26:25,true,"Test Session","5,00","600","1:00","110","160","2,0","3,0","20,0","0,0","-5","No","01:00:00","1","15","150","20,0","10:00","1,50","10,0","00:45:00","01:00:00"''',
            '''Activity Type,Date,Favorite,Title,Distance,Calories,session_time_surf,Avg HR,Max HR,Aerobic TE,Avg Speed,Max Speed,Training Stress Score®,Body Battery Drain,Decompression,Best Lap Time,Number of Laps,Total Waves,Longest Wave,Max Speed,Surf Time,Total Surf Distance,Avg Surf Speed,Moving Time,Elapsed Time
Surfing,2025-10-11 17:26:25,true,"Test Session","6,70","715","1:35","117","171","2,3","4,2","23,1","0,0","-6","No","01:34:42","1","20","205","23,1","15:33","2,47","11,0","01:05:02","01:34:42"''',
            True,  # update_mode ON
            0,  # expected_created on second upload
            1,  # expected_updated
            0,  # expected_skipped
        ),
        # Case 3: Update mode ON - skip identical sessions
        (
            '''Activity Type,Date,Favorite,Title,Distance,Calories,session_time_surf,Avg HR,Max HR,Aerobic TE,Avg Speed,Max Speed,Training Stress Score®,Body Battery Drain,Decompression,Best Lap Time,Number of Laps,Total Waves,Longest Wave,Max Speed,Surf Time,Total Surf Distance,Avg Surf Speed,Moving Time,Elapsed Time
Surfing,2025-10-11 17:26:25,true,"Test Session","6,70","715","1:35","117","171","2,3","4,2","23,1","0,0","-6","No","01:34:42","1","20","205","23,1","15:33","2,47","11,0","01:05:02","01:34:42"''',
            '''Activity Type,Date,Favorite,Title,Distance,Calories,session_time_surf,Avg HR,Max HR,Aerobic TE,Avg Speed,Max Speed,Training Stress Score®,Body Battery Drain,Decompression,Best Lap Time,Number of Laps,Total Waves,Longest Wave,Max Speed,Surf Time,Total Surf Distance,Avg Surf Speed,Moving Time,Elapsed Time
Surfing,2025-10-11 17:26:25,true,"Test Session","6,70","715","1:35","117","171","2,3","4,2","23,1","0,0","-6","No","01:34:42","1","20","205","23,1","15:33","2,47","11,0","01:05:02","01:34:42"''',
            True,  # update_mode ON
            0,  # expected_created on second upload
            0,  # expected_updated (no changes)
            1,  # expected_skipped (identical)
        ),
    ],
)
@pytest.mark.django_db
def test_csv_upload_update_mode(
    user_for_update,
    spot_for_update,
    csv_initial,
    csv_updated,
    update_mode,
    expected_created,
    expected_updated,
    expected_skipped,
):
    """Test CSV upload update mode with different scenarios."""
    from surf.services.garmin import process_garmin_csv_upload_for_spot

    # First upload - create initial session
    results1 = process_garmin_csv_upload_for_spot(
        user_for_update, csv_initial, spot_for_update, update_mode=False
    )
    assert results1["sessions_created"] == 1
    assert results1["sessions_updated"] == 0

    # Second upload - test update mode behavior
    results2 = process_garmin_csv_upload_for_spot(
        user_for_update, csv_updated, spot_for_update, update_mode=update_mode
    )
    assert results2["sessions_created"] == expected_created
    assert results2["sessions_updated"] == expected_updated
    assert results2["sessions_skipped"] == expected_skipped


@pytest.mark.parametrize(
    ("field_name", "initial_value", "updated_value"),
    [
        ("elapsed_time", "1:00:00", "1:34:42"),
        ("session_time", None, None),  # Invalid format (1:00, 1:35) → None
        ("distance", 5.0, 6.7),
        ("total_waves", 15, 20),
        ("longest_wave", 150, 205),
    ],
)
@pytest.mark.django_db
def test_update_mode_updates_specific_fields(
    user_for_update, spot_for_update, field_name, initial_value, updated_value
):
    """Test that update mode correctly updates specific Garmin fields."""
    from datetime import timedelta

    from surf.services.garmin import process_garmin_csv_upload_for_spot

    # Create initial session
    csv_initial = '''Activity Type,Date,Favorite,Title,Distance,Calories,session_time_surf,Avg HR,Max HR,Aerobic TE,Avg Speed,Max Speed,Training Stress Score®,Body Battery Drain,Decompression,Best Lap Time,Number of Laps,Total Waves,Longest Wave,Max Speed,Surf Time,Total Surf Distance,Avg Surf Speed,Moving Time,Elapsed Time
Surfing,2025-10-11 17:26:25,true,"Test Session","5,00","600","1:00","110","160","2,0","3,0","20,0","0,0","-5","No","01:00:00","1","15","150","20,0","10:00","1,50","10,0","00:45:00","01:00:00"'''

    process_garmin_csv_upload_for_spot(
        user_for_update, csv_initial, spot_for_update, update_mode=False
    )

    session = SurfSession.objects.get(user=user_for_update, surfspot=spot_for_update)
    old_value = getattr(session, field_name)

    # Convert timedelta to string for comparison
    if isinstance(old_value, timedelta):
        old_value = str(old_value)

    assert old_value == initial_value

    # Update with corrected data
    csv_updated = '''Activity Type,Date,Favorite,Title,Distance,Calories,session_time_surf,Avg HR,Max HR,Aerobic TE,Avg Speed,Max Speed,Training Stress Score®,Body Battery Drain,Decompression,Best Lap Time,Number of Laps,Total Waves,Longest Wave,Max Speed,Surf Time,Total Surf Distance,Avg Surf Speed,Moving Time,Elapsed Time
Surfing,2025-10-11 17:26:25,true,"Test Session","6,70","715","1:35","117","171","2,3","4,2","23,1","0,0","-6","No","01:34:42","1","20","205","23,1","15:33","2,47","11,0","01:05:02","01:34:42"'''

    process_garmin_csv_upload_for_spot(
        user_for_update, csv_updated, spot_for_update, update_mode=True
    )

    session.refresh_from_db()
    new_value = getattr(session, field_name)

    # Convert timedelta to string for comparison
    if isinstance(new_value, timedelta):
        new_value = str(new_value)

    assert new_value == updated_value


@pytest.mark.django_db
def test_update_mode_preserves_user_data(user_for_update, spot_for_update):
    """Test that update mode preserves user-entered ratings and comments."""
    from surf.services.garmin import process_garmin_csv_upload_for_spot

    # Create initial session
    csv_initial = '''Activity Type,Date,Favorite,Title,Distance,Calories,session_time_surf,Avg HR,Max HR,Aerobic TE,Avg Speed,Max Speed,Training Stress Score®,Body Battery Drain,Decompression,Best Lap Time,Number of Laps,Total Waves,Longest Wave,Max Speed,Surf Time,Total Surf Distance,Avg Surf Speed,Moving Time,Elapsed Time
Surfing,2025-10-11 17:26:25,true,"Test Session","5,00","600","1:00","110","160","2,0","3,0","20,0","0,0","-5","No","01:00:00","1","15","150","20,0","10:00","1,50","10,0","00:45:00","01:00:00"'''

    process_garmin_csv_upload_for_spot(
        user_for_update, csv_initial, spot_for_update, update_mode=False
    )

    # Add user ratings and comment
    session = SurfSession.objects.get(user=user_for_update, surfspot=spot_for_update)
    session.personal_rating = 5
    session.surf_condition_rating = 4
    session.crowd_rating = 3
    session.comment = "Epic session!"
    session.save()

    # Upload with corrected data
    csv_updated = '''Activity Type,Date,Favorite,Title,Distance,Calories,session_time_surf,Avg HR,Max HR,Aerobic TE,Avg Speed,Max Speed,Training Stress Score®,Body Battery Drain,Decompression,Best Lap Time,Number of Laps,Total Waves,Longest Wave,Max Speed,Surf Time,Total Surf Distance,Avg Surf Speed,Moving Time,Elapsed Time
Surfing,2025-10-11 17:26:25,true,"Test Session","6,70","715","1:35","117","171","2,3","4,2","23,1","0,0","-6","No","01:34:42","1","20","205","23,1","15:33","2,47","11,0","01:05:02","01:34:42"'''

    process_garmin_csv_upload_for_spot(
        user_for_update, csv_updated, spot_for_update, update_mode=True
    )

    # Verify Garmin data was updated but user data preserved
    session.refresh_from_db()
    assert str(session.elapsed_time) == "1:34:42"  # Updated (elapsed_time is reliable)
    assert session.session_time is None  # session_time_surf has invalid format
    assert session.total_waves == 20  # Updated
    assert session.personal_rating == 5  # Preserved
    assert session.surf_condition_rating == 4  # Preserved
    assert session.crowd_rating == 3  # Preserved
    assert session.comment == "Epic session!"  # Preserved


@pytest.mark.django_db
def test_csv_upload_near_duplicate_detection(user_for_update, spot_for_update):
    """Test that CSV import skips sessions within 5 min with matching Garmin data."""
    from surf.services.garmin import process_garmin_csv_upload_for_spot

    # First upload with timestamp ending in :25
    csv_first = '''Activity Type,Date,Favorite,Title,Distance,Calories,session_time_surf,Avg HR,Max HR,Aerobic TE,Avg Speed,Max Speed,Training Stress Score®,Body Battery Drain,Decompression,Best Lap Time,Number of Laps,Total Waves,Longest Wave,Max Speed,Surf Time,Total Surf Distance,Avg Surf Speed,Moving Time,Elapsed Time
Surfing,2025-10-11 17:26:25,true,"Test Session","6,70","715","1:35","117","171","2,3","4,2","23,1","0,0","-6","No","01:34:42","1","20","205","23,1","15:33","2,47","11,0","01:05:02","01:34:42"'''

    results1 = process_garmin_csv_upload_for_spot(
        user_for_update, csv_first, spot_for_update
    )
    assert results1["sessions_created"] == 1

    # Second upload with timestamp ending in :00 (12 seconds earlier)
    # Same distance (6.70) and waves (20) — should be detected as near-duplicate
    csv_second = '''Activity Type,Date,Favorite,Title,Distance,Calories,session_time_surf,Avg HR,Max HR,Aerobic TE,Avg Speed,Max Speed,Training Stress Score®,Body Battery Drain,Decompression,Best Lap Time,Number of Laps,Total Waves,Longest Wave,Max Speed,Surf Time,Total Surf Distance,Avg Surf Speed,Moving Time,Elapsed Time
Surfing,2025-10-11 17:26:00,true,"Test Session","6,70","715","1:35","117","171","2,3","4,2","23,1","0,0","-6","No","01:34:42","1","20","205","23,1","15:33","2,47","11,0","01:05:02","01:34:42"'''

    results2 = process_garmin_csv_upload_for_spot(
        user_for_update, csv_second, spot_for_update
    )
    assert results2["sessions_created"] == 0
    assert results2["sessions_skipped"] == 1
    assert (
        SurfSession.objects.filter(
            user=user_for_update, surfspot=spot_for_update
        ).count()
        == 1
    )


@pytest.mark.django_db
def test_csv_upload_outside_time_window_not_duplicate(user_for_update, spot_for_update):
    """Test that sessions outside the 5-min window are not treated as duplicates."""
    from surf.services.garmin import process_garmin_csv_upload_for_spot

    csv_first = '''Activity Type,Date,Favorite,Title,Distance,Calories,session_time_surf,Avg HR,Max HR,Aerobic TE,Avg Speed,Max Speed,Training Stress Score®,Body Battery Drain,Decompression,Best Lap Time,Number of Laps,Total Waves,Longest Wave,Max Speed,Surf Time,Total Surf Distance,Avg Surf Speed,Moving Time,Elapsed Time
Surfing,2025-10-11 17:26:25,true,"Morning Session","6,70","715","1:35","117","171","2,3","4,2","23,1","0,0","-6","No","01:34:42","1","20","205","23,1","15:33","2,47","11,0","01:05:02","01:34:42"'''

    results1 = process_garmin_csv_upload_for_spot(
        user_for_update, csv_first, spot_for_update
    )
    assert results1["sessions_created"] == 1

    # 6 minutes later — outside the window, should create a new session
    csv_second = '''Activity Type,Date,Favorite,Title,Distance,Calories,session_time_surf,Avg HR,Max HR,Aerobic TE,Avg Speed,Max Speed,Training Stress Score®,Body Battery Drain,Decompression,Best Lap Time,Number of Laps,Total Waves,Longest Wave,Max Speed,Surf Time,Total Surf Distance,Avg Surf Speed,Moving Time,Elapsed Time
Surfing,2025-10-11 17:32:26,true,"Evening Session","4,50","500","1:00","110","160","2,0","3,0","20,0","0,0","-5","No","01:00:00","1","10","150","20,0","10:00","1,50","10,0","00:45:00","01:00:00"'''

    results2 = process_garmin_csv_upload_for_spot(
        user_for_update, csv_second, spot_for_update
    )
    assert results2["sessions_created"] == 1
    assert (
        SurfSession.objects.filter(
            user=user_for_update, surfspot=spot_for_update
        ).count()
        == 2
    )


# ---- SurfSpotSessionStats + Units Tests ----


class SurfSpotSessionStatsTest(TestCase):
    """Test SurfSpotSessionStats model and task logic."""

    def setUp(self):
        from weather.models import Source

        self.user = User.objects.create_user(
            email="stats@example.com", password="testpass123"
        )
        self.spot = SurfSpot.objects.create(
            name="Stats Spot",
            country="PT",
            latitude=39.0,
            longitude=-9.0,
            created_by=self.user,
        )
        self.source, _ = Source.objects.get_or_create(name="open-meteo")

    def _create_session_with_weather(self, dt, weather_data_points):
        """Create a session and its associated weather data."""
        from weather.models import WeatherData

        session = SurfSession.objects.create(
            user=self.user,
            surfspot=self.spot,
            datetime=dt,
            elapsed_time=timedelta(hours=2),
        )
        for wd in weather_data_points:
            WeatherData.objects.create(
                surfspot=self.spot,
                source=self.source,
                datetime=wd["datetime"],
                swell_wave_height=wd.get("swell_wave_height"),
                swell_wave_direction=wd.get("swell_wave_direction"),
                swell_wave_period=wd.get("swell_wave_period"),
                wind_speed=wd.get("wind_speed"),
                wind_direction=wd.get("wind_direction"),
            )
        return session

    def test_stats_created_on_task_run(self):
        """Task creates a SurfSpotSessionStats for spot with session data."""
        from surf.tasks import update_spot_session_stats

        now = timezone.now()
        self._create_session_with_weather(
            now,
            [
                {
                    "datetime": now,
                    "swell_wave_height": 1.5,
                    "swell_wave_direction": 270,
                    "wind_speed": 15,
                    "wind_direction": 180,
                }
            ],
        )

        result = update_spot_session_stats()
        assert result["updated_count"] == 1

        stats = SurfSpotSessionStats.objects.get(spot=self.spot, user=self.user)
        assert stats.sessions_count == 1
        assert stats.swell_size_avg_min == 1.5
        assert stats.swell_size_true_min == 1.5

    def test_true_min_max_across_sessions(self):
        """True min/max captures the global range across all sessions."""
        from surf.tasks import update_spot_session_stats

        now = timezone.now()
        # Session 1: small swell, light wind
        self._create_session_with_weather(
            now - timedelta(days=2),
            [
                {
                    "datetime": now - timedelta(days=2),
                    "swell_wave_height": 0.5,
                    "swell_wave_direction": 260,
                    "wind_speed": 5,
                    "wind_direction": 170,
                },
                {
                    "datetime": now - timedelta(days=2, hours=-1),
                    "swell_wave_height": 1.0,
                    "swell_wave_direction": 270,
                    "wind_speed": 8,
                    "wind_direction": 180,
                },
            ],
        )
        # Session 2: big swell, strong wind
        self._create_session_with_weather(
            now,
            [
                {
                    "datetime": now,
                    "swell_wave_height": 2.0,
                    "swell_wave_direction": 280,
                    "wind_speed": 20,
                    "wind_direction": 200,
                },
                {
                    "datetime": now + timedelta(hours=1),
                    "swell_wave_height": 3.0,
                    "swell_wave_direction": 290,
                    "wind_speed": 25,
                    "wind_direction": 210,
                },
            ],
        )

        update_spot_session_stats()
        stats = SurfSpotSessionStats.objects.get(spot=self.spot, user=self.user)

        # True min = smallest min across sessions, true max = largest max
        assert stats.swell_size_true_min == 0.5
        assert stats.swell_size_true_max == 3.0
        assert stats.wind_speed_true_min == 5
        assert stats.wind_speed_true_max == 25

        # Avg min/max = mean of per-session min/max
        # Session 1: swell min=0.5, max=1.0 | Session 2: swell min=2.0, max=3.0
        assert stats.swell_size_avg_min == (0.5 + 2.0) / 2  # 1.25
        assert stats.swell_size_avg_max == (1.0 + 3.0) / 2  # 2.0

        assert stats.sessions_count == 2

    def test_idempotent_update_or_create(self):
        """Running task twice doesn't create duplicate stats."""
        from surf.tasks import update_spot_session_stats

        now = timezone.now()
        self._create_session_with_weather(
            now,
            [
                {
                    "datetime": now,
                    "swell_wave_height": 1.5,
                    "wind_speed": 10,
                }
            ],
        )

        update_spot_session_stats()
        update_spot_session_stats()

        assert (
            SurfSpotSessionStats.objects.filter(spot=self.spot, user=self.user).count()
            == 1
        )

    def test_cascade_delete(self):
        """Deleting spot deletes its stats."""
        SurfSpotSessionStats.objects.create(
            spot=self.spot,
            user=self.user,
            swell_size_avg_min=1.0,
            swell_size_avg_max=2.0,
            sessions_count=1,
        )
        spot_id = self.spot.id
        self.spot.delete()
        assert not SurfSpotSessionStats.objects.filter(spot_id=spot_id).exists()

    def test_no_sessions_no_stats(self):
        """Spot with no sessions gets no stats created."""
        from surf.tasks import update_spot_session_stats

        result = update_spot_session_stats()
        # No (spot, user) pairs exist, so no pairs are processed at all
        assert result["updated_count"] == 0
        assert not SurfSpotSessionStats.objects.filter(spot=self.spot).exists()

    def test_sessions_without_weather_data(self):
        """Sessions without weather data are skipped."""
        from surf.tasks import update_spot_session_stats

        SurfSession.objects.create(
            user=self.user,
            surfspot=self.spot,
            datetime=timezone.now(),
            elapsed_time=timedelta(hours=1),
        )

        result = update_spot_session_stats()
        assert result["skipped_count"] == 1
        assert not SurfSpotSessionStats.objects.filter(spot=self.spot).exists()

    def test_single_spot_task(self):
        """update_spot_session_stats_single creates stats for one spot."""
        from surf.tasks import update_spot_session_stats_single

        now = timezone.now()
        self._create_session_with_weather(
            now,
            [
                {
                    "datetime": now,
                    "swell_wave_height": 2.0,
                    "swell_wave_direction": 300,
                    "wind_speed": 12,
                    "wind_direction": 190,
                }
            ],
        )

        result = update_spot_session_stats_single(self.spot.id)
        assert result["status"] == "success"
        assert SurfSpotSessionStats.objects.filter(
            spot=self.spot, user=self.user
        ).exists()

    def test_single_spot_task_not_found(self):
        """update_spot_session_stats_single handles missing spot."""
        from surf.tasks import update_spot_session_stats_single

        result = update_spot_session_stats_single(99999)
        assert result["status"] == "error"
        assert result["message"] == "Spot not found"


class CentralizedUnitsTest(TestCase):
    """Test centralized unit conversion utility."""

    def test_get_unit_type_length(self):
        from surfhub.units import get_unit_type

        assert get_unit_type("swell_size_avg_min") == "length"
        assert get_unit_type("swell_wave_height") == "length"
        assert get_unit_type("best_sea_level_min") == "length"

    def test_get_unit_type_speed(self):
        from surfhub.units import get_unit_type

        assert get_unit_type("wind_speed_avg_min") == "speed"
        assert get_unit_type("best_wind_speed_max") == "speed"

    def test_get_unit_type_direction(self):
        from surfhub.units import get_unit_type

        assert get_unit_type("swell_direction_avg_min") == "direction"
        assert get_unit_type("wind_direction_true_max") == "direction"

    def test_get_unit_type_period(self):
        from surfhub.units import get_unit_type

        assert get_unit_type("swell_wave_period_avg_min") == "period"

    def test_get_unit_type_unknown(self):
        from surfhub.units import get_unit_type

        assert get_unit_type("latitude") is None
        assert get_unit_type("name") is None

    def test_convert_value_length(self):
        from surfhub.units import convert_value

        result = convert_value(1.0, "swell_size_avg_min")
        assert result == 3.28  # 1m = 3.28ft (rounded to 2 decimals)

    def test_convert_value_speed(self):
        from surfhub.units import convert_value

        result = convert_value(10.0, "wind_speed_avg_min")
        assert result == 6.21  # 10 km/h = 6.21 mph

    def test_convert_value_none(self):
        from surfhub.units import convert_value

        assert convert_value(None, "swell_size_avg_min") is None

    def test_convert_value_metric_noop(self):
        from surfhub.units import convert_value

        assert convert_value(1.5, "swell_size_avg_min", to_system="metric") == 1.5

    def test_get_unit_label_metric(self):
        from surfhub.units import get_unit_label

        assert get_unit_label("swell_size_avg_min", "metric") == "m"
        assert get_unit_label("wind_speed_avg_min", "metric") == "km/h"
        assert get_unit_label("swell_direction_avg_min", "metric") == "\u00b0"

    def test_get_unit_label_imperial(self):
        from surfhub.units import get_unit_label

        assert get_unit_label("swell_size_avg_min", "imperial") == "ft"
        assert get_unit_label("wind_speed_avg_min", "imperial") == "mph"

    def test_get_unit_type_period_preference(self):
        from surfhub.units import get_unit_type

        assert get_unit_type("best_swell_wave_period_min") == "period"
        assert get_unit_type("best_swell_wave_period_max") == "period"

    def test_user_surf_spot_prefs_get_units_includes_preferences(self):
        """UserSurfSpotPreferences.get_units() returns units for preference fields."""
        units = UserSurfSpotPreferences.get_units("metric")
        assert "best_swell_size_min" in units
        assert units["best_swell_size_min"] == "m"
        assert "best_wind_speed_max" in units
        assert units["best_wind_speed_max"] == "km/h"
        assert "best_swell_wave_period_min" in units
        assert units["best_swell_wave_period_min"] == "s"

    def test_user_surf_spot_prefs_get_units_imperial(self):
        """UserSurfSpotPreferences.get_units('imperial') returns imperial labels."""
        units = UserSurfSpotPreferences.get_units("imperial")
        assert units["best_swell_size_min"] == "ft"
        assert units["best_wind_speed_max"] == "mph"

    def test_convert_value_imperial(self):
        """convert_value() converts preference field values correctly."""
        from surfhub.units import convert_value

        assert convert_value(1.0, "best_swell_size_min", "imperial") == 3.28
        assert convert_value(2.0, "best_swell_size_max", "imperial") == 6.56
        assert convert_value(10.0, "best_wind_speed_min", "imperial") == 6.21
        assert convert_value(20.0, "best_wind_speed_max", "imperial") == 12.43

    # --- Wind speed unit override tests ---

    def test_convert_value_wind_speed_knots(self):
        """convert_value() with wind_speed_unit='knots' converts km/h to knots."""
        from surfhub.units import convert_value

        # 36 km/h ÷ 1.852 = 19.44 knots
        assert (
            convert_value(36.0, "wind_speed", "metric", wind_speed_unit="knots")
            == 19.44
        )
        assert convert_value(36.0, "gust", "imperial", wind_speed_unit="knots") == 19.44

    def test_convert_value_wind_speed_ms(self):
        """convert_value() with wind_speed_unit='ms' converts km/h to m/s."""
        from surfhub.units import convert_value

        # 36 km/h ÷ 3.6 = 10.0 m/s
        assert convert_value(36.0, "wind_speed", "metric", wind_speed_unit="ms") == 10.0

    def test_convert_value_wind_speed_kmh_identity(self):
        """convert_value() with wind_speed_unit='kmh' returns original value."""
        from surfhub.units import convert_value

        assert (
            convert_value(36.0, "wind_speed", "metric", wind_speed_unit="kmh") == 36.0
        )

    def test_convert_value_wind_speed_mph(self):
        """convert_value() with wind_speed_unit='mph' converts km/h to mph."""
        from surfhub.units import convert_value

        assert (
            convert_value(10.0, "wind_speed", "metric", wind_speed_unit="mph") == 6.21
        )

    def test_convert_value_wind_speed_unit_does_not_affect_non_speed(self):
        """wind_speed_unit param doesn't affect non-speed fields."""
        from surfhub.units import convert_value

        # Temperature should still use system conversion, not wind speed override
        assert (
            convert_value(20.0, "air_temperature", "imperial", wind_speed_unit="knots")
            == 68.0
        )
        # Length should still convert normally
        assert (
            convert_value(
                1.0, "swell_size_avg_min", "imperial", wind_speed_unit="knots"
            )
            == 3.28
        )

    def test_get_unit_label_wind_speed_override(self):
        """get_unit_label() returns wind-speed-specific label when override is set."""
        from surfhub.units import get_unit_label

        assert (
            get_unit_label("wind_speed", "metric", wind_speed_unit="knots") == "knots"
        )
        assert get_unit_label("gust", "imperial", wind_speed_unit="ms") == "m/s"
        # Non-speed field unaffected
        assert (
            get_unit_label("air_temperature", "imperial", wind_speed_unit="knots")
            == "°F"
        )

    def test_resolve_wind_speed_unit_explicit(self):
        """resolve_wind_speed_unit() returns explicit choice when set."""
        from surfhub.units import resolve_wind_speed_unit

        assert resolve_wind_speed_unit("metric", "knots") == "knots"
        assert resolve_wind_speed_unit("imperial", "ms") == "ms"

    def test_resolve_wind_speed_unit_defaults(self):
        """resolve_wind_speed_unit() falls back to system default when blank."""
        from surfhub.units import resolve_wind_speed_unit

        assert resolve_wind_speed_unit("metric", "") == "kmh"
        assert resolve_wind_speed_unit("imperial", "") == "mph"

    def test_get_units_for_fields_with_wind_speed_unit(self):
        """get_units_for_fields() applies wind speed override to speed fields."""
        from surfhub.units import get_units_for_fields

        fields = ["wind_speed", "gust", "air_temperature", "swell_size"]
        units = get_units_for_fields(fields, "metric", wind_speed_unit="knots")
        assert units["wind_speed"] == "knots"
        assert units["gust"] == "knots"
        assert units["air_temperature"] == "°C"
        assert units["swell_size"] == "m"

    def test_weather_data_get_units_with_wind_speed_unit(self):
        """WeatherData.get_units() applies wind speed override."""
        from weather.models import WeatherData

        units = WeatherData.get_units("metric", wind_speed_unit="knots")
        assert units["wind_speed"] == "knots"
        assert units["gust"] == "knots"
        assert units["air_temperature"] == "°C"

    def test_user_surf_spot_prefs_get_units_with_wind_speed_unit(self):
        """UserSurfSpotPreferences.get_units() applies wind speed override."""
        units = UserSurfSpotPreferences.get_units("metric", wind_speed_unit="ms")
        assert units["best_wind_speed_min"] == "m/s"
        assert units["best_wind_speed_max"] == "m/s"
        assert units["best_swell_size_min"] == "m"


class HomeViewTest(TestCase):
    """Test Home view."""

    def setUp(self):
        self.user = User.objects.create_user(
            email="home@example.com", password="testpass123"
        )
        self.spot = SurfSpot.objects.create(
            name="Home Spot",
            country="FR",
            latitude=44.0,
            longitude=-1.0,
            created_by=self.user,
        )

    def test_home_view_authenticated(self):
        self.client.login(email="home@example.com", password="testpass123")
        response = self.client.get(reverse("surf:home"))
        assert response.status_code == 200
        self.assertContains(response, "Recent Activity")
        assert response.context["nav_active"] == "home"

    def test_home_view_unauthenticated(self):
        response = self.client.get(reverse("surf:home"))
        assert response.status_code == 302  # redirect to login

    def test_home_recent_sessions(self):
        self.client.login(email="home@example.com", password="testpass123")
        SurfSession.objects.create(
            user=self.user,
            surfspot=self.spot,
            datetime=timezone.now(),
            title="Recent Session",
        )
        response = self.client.get(reverse("surf:home"))
        self.assertContains(response, "Recent Session")


class PlanViewTest(TestCase):
    """Test Plan placeholder view."""

    def setUp(self):
        self.user = User.objects.create_user(
            email="plan@example.com", password="testpass123"
        )

    def test_plan_view_authenticated(self):
        self.client.login(email="plan@example.com", password="testpass123")
        response = self.client.get(reverse("surf:plan"))
        assert response.status_code == 200
        self.assertContains(response, "Surf Trip Planner")
        self.assertContains(response, "Coming soon")
        assert response.context["nav_active"] == "plan"

    def test_plan_view_unauthenticated(self):
        response = self.client.get(reverse("surf:plan"))
        assert response.status_code == 302


class NavActiveTest(TestCase):
    """Test nav_active context variable across views."""

    def setUp(self):
        self.user = User.objects.create_user(
            email="nav@example.com", password="testpass123"
        )
        self.spot = SurfSpot.objects.create(
            name="Nav Spot",
            country="FR",
            latitude=44.0,
            longitude=-1.0,
            created_by=self.user,
        )
        self.client.login(email="nav@example.com", password="testpass123")

    def test_spot_list_nav_active(self):
        response = self.client.get(reverse("surf:spot_list"))
        assert response.context["nav_active"] == "spots"

    def test_session_list_nav_active(self):
        response = self.client.get(reverse("surf:session_list"))
        assert response.context["nav_active"] == "logbook"

    @patch("surf.services.forecast.fetch_forecast_for_spot")
    def test_spot_detail_nav_active(self, mock_fetch: MagicMock) -> None:
        response = self.client.get(reverse("surf:spot_detail", args=[self.spot.id]))
        assert response.context["nav_active"] == "spots"


class FetchForecastForSpotTaskTest(TestCase):
    """Test fetch_forecast_for_spot task sets last_forecast_update."""

    def setUp(self):
        self.user = User.objects.create_user(
            email="task@example.com", password="testpass123"
        )
        self.spot = SurfSpot.objects.create(
            name="Task Spot",
            country="PT",
            latitude=37.0,
            longitude=-8.9,
            created_by=self.user,
        )

    @patch("weather.tasks.WeatherServiceManager")
    def test_sets_last_forecast_update_on_success(self, mock_wsm_class):
        """After successful fetch, spot.last_forecast_update should be set.

        last_forecast_update is set inside fetch_and_save_forecast (service layer).
        """
        from weather.tasks import fetch_forecast_for_spot

        mock_wsm = mock_wsm_class.return_value

        def side_effect_set_timestamp(spot, hours=168):
            spot.last_forecast_update = timezone.now()
            spot.save(update_fields=["last_forecast_update"])
            return 168

        mock_wsm.fetch_and_save_forecast.side_effect = side_effect_set_timestamp

        assert self.spot.last_forecast_update is None

        before = timezone.now()
        result = fetch_forecast_for_spot(self.spot.id, hours=168)
        after = timezone.now()

        assert result["status"] == "success"
        assert result["forecast_hours"] == 168
        self.spot.refresh_from_db()
        assert self.spot.last_forecast_update is not None
        assert before <= self.spot.last_forecast_update <= after

    @patch("weather.tasks.WeatherServiceManager")
    def test_error_when_no_forecast_data_triggers_retry(self, mock_wsm_class):
        """When fetch_and_save_forecast raises, task retries via Celery.

        self.retry(exc=e) re-raises the original exception when called
        outside a Celery worker, so we catch ValueError here.
        """
        from weather.tasks import fetch_forecast_for_spot

        mock_wsm = mock_wsm_class.return_value
        mock_wsm.fetch_and_save_forecast.side_effect = ValueError("No forecast data")

        with pytest.raises(ValueError, match="No forecast data"):
            fetch_forecast_for_spot(self.spot.id, hours=168)

        self.spot.refresh_from_db()
        assert self.spot.last_forecast_update is None


class SpotDetailStalenessTest(TestCase):
    """Test spot_detail view staleness logic for last_forecast_update."""

    def setUp(self):
        self.user = User.objects.create_user(
            email="stale@example.com", password="testpass123"
        )
        self.client = Client()
        self.client.login(email="stale@example.com", password="testpass123")
        self.spot = SurfSpot.objects.create(
            name="Stale Spot",
            country="PT",
            latitude=37.0,
            longitude=-8.9,
            created_by=self.user,
        )

    def _make_mock_hours(self, count=24):
        """Create mock WeatherData objects with proper datetime attributes."""
        now = timezone.now()
        mocks = []
        for i in range(count):
            m = MagicMock()
            m.datetime = now.replace(hour=i % 24, minute=0, second=0, microsecond=0)
            mocks.append(m)
        return mocks

    @patch(
        "surf.services.forecast.serialize_forecast_day",
        return_value=MagicMock(model_dump=lambda: {}),
    )
    @patch("surf.views.render")
    @patch("surf.services.forecast.fetch_forecast_for_spot")
    @patch("surf.services.forecast.weather_service_manager")
    def test_triggers_fetch_when_never_updated(
        self, mock_wsm, mock_task, mock_render, mock_serialize
    ):
        """Spot with last_forecast_update=None triggers background fetch."""
        mock_wsm.get_forecast_from_db.return_value = self._make_mock_hours(24)
        mock_render.return_value = HttpResponse()

        self.client.get(reverse("surf:spot_detail", args=[self.spot.id]))

        mock_task.delay.assert_called_once_with(self.spot.id, hours=168)

    @patch(
        "surf.services.forecast.serialize_forecast_day",
        return_value=MagicMock(model_dump=lambda: {}),
    )
    @patch("surf.views.render")
    @patch("surf.services.forecast.fetch_forecast_for_spot")
    @patch("surf.services.forecast.weather_service_manager")
    def test_triggers_fetch_when_stale(
        self, mock_wsm, mock_task, mock_render, mock_serialize
    ):
        """Spot updated >4h ago triggers background fetch."""
        mock_wsm.get_forecast_from_db.return_value = self._make_mock_hours(24)
        mock_render.return_value = HttpResponse()
        self.spot.last_forecast_update = timezone.now() - timedelta(hours=5)
        self.spot.save(update_fields=["last_forecast_update"])

        self.client.get(reverse("surf:spot_detail", args=[self.spot.id]))

        mock_task.delay.assert_called_once_with(self.spot.id, hours=168)

    @patch(
        "surf.services.forecast.serialize_forecast_day",
        return_value=MagicMock(model_dump=lambda: {}),
    )
    @patch("surf.views.render")
    @patch("surf.services.forecast.fetch_forecast_for_spot")
    @patch("surf.services.forecast.weather_service_manager")
    def test_no_fetch_when_recently_updated(
        self, mock_wsm, mock_task, mock_render, mock_serialize
    ):
        """Spot updated <4h ago with full forecast does NOT trigger fetch."""
        mock_wsm.get_forecast_from_db.return_value = self._make_mock_hours(24)
        mock_render.return_value = HttpResponse()
        self.spot.last_forecast_update = timezone.now() - timedelta(minutes=30)
        self.spot.save(update_fields=["last_forecast_update"])

        self.client.get(reverse("surf:spot_detail", args=[self.spot.id]))

        mock_task.delay.assert_not_called()


class SpotDetailTabsTest(TestCase):
    """Test PR 3 spot detail tab labels and current_conditions context."""

    def setUp(self):
        self.user = User.objects.create_user(
            email="tabs@example.com", password="testpass123"
        )
        self.client = Client()
        self.client.login(email="tabs@example.com", password="testpass123")
        self.spot = SurfSpot.objects.create(
            name="Tab Spot",
            country="FR",
            latitude=43.5,
            longitude=-1.5,
            created_by=self.user,
        )

    @patch("surf.services.forecast.fetch_forecast_for_spot")
    def test_tab_labels_renamed(self, mock_fetch: MagicMock) -> None:
        """Insights and Log tabs replace History and Personal."""
        response = self.client.get(reverse("surf:spot_detail", args=[self.spot.id]))
        assert response.status_code == 200
        self.assertContains(response, "Insights")
        self.assertContains(response, ">Log<")
        self.assertNotContains(response, ">History<")
        self.assertNotContains(response, ">Personal<")

    def test_insights_tab_lazy_loads(self):
        """Insights tab content is loaded via separate HTMX endpoint."""
        response = self.client.get(
            reverse("surf:spot_tab_insights", args=[self.spot.id])
        )
        assert response.status_code == 200

    def test_log_tab_lazy_loads(self):
        """Log tab content is loaded via separate HTMX endpoint."""
        response = self.client.get(reverse("surf:spot_tab_log", args=[self.spot.id]))
        assert response.status_code == 200


class SpotMapFilterTest(TestCase):
    """Test PR 3 spot_map view filtering."""

    def setUp(self):
        self.user = User.objects.create_user(
            email="map@example.com", password="testpass123"
        )
        self.client = Client()
        self.client.login(email="map@example.com", password="testpass123")
        SurfSpot.objects.create(
            name="Nazaré",
            country="PT",
            region="Leiria",
            latitude=39.6,
            longitude=-9.1,
            created_by=self.user,
        )
        SurfSpot.objects.create(
            name="Hossegor",
            country="FR",
            region="Landes",
            latitude=43.7,
            longitude=-1.4,
            created_by=self.user,
        )

    def test_map_view_shows_all_spots(self):
        response = self.client.get(reverse("surf:spot_map"))
        assert response.status_code == 200
        assert response.context["total_spots"] == 2

    def test_map_filter_by_name(self):
        response = self.client.get(reverse("surf:spot_map"), {"name": "Naz"})
        assert response.status_code == 200
        assert response.context["filtered_count"] == 1

    def test_map_filter_by_country(self):
        response = self.client.get(reverse("surf:spot_map"), {"country": "FR"})
        assert response.status_code == 200
        assert response.context["filtered_count"] == 1

    def test_map_filter_by_region(self):
        response = self.client.get(reverse("surf:spot_map"), {"region": "Landes"})
        assert response.status_code == 200
        assert response.context["filtered_count"] == 1

    def test_map_current_filters_in_context(self):
        response = self.client.get(reverse("surf:spot_map"), {"name": "Hossegor"})
        assert response.context["current_filters"]["name"] == "Hossegor"


# --- Chart Data Service Tests ---


class TestMeanAngle:
    """Tests for circular mean angle computation."""

    def test_simple_north(self):
        result = _mean_angle([350, 10])
        assert 355 <= result <= 5 or result >= 355 or result <= 5

    def test_simple_east(self):
        result = _mean_angle([80, 100])
        assert 85 <= result <= 95

    def test_single_value(self):
        assert _mean_angle([180]) == pytest.approx(180, abs=0.1)

    def test_uniform_distribution(self):
        # Mean of all directions should be near 0 (undefined, but atan2 returns ~0)
        result = _mean_angle([0, 90, 180, 270])
        # With uniform, result is near 0 but implementation-dependent
        assert 0 <= result < 360


class TestBinLinear:
    """Tests for linear histogram binning."""

    def test_basic_binning(self):
        values = [0.5, 1.5, 2.5, 3.5, 4.5]
        centers, counts, v_min, v_max = _bin_linear(values, num_bins=5)
        assert len(centers) == 5
        assert sum(counts) == 5
        assert v_min == 0.5
        assert v_max == 4.5

    def test_empty_input(self):
        centers, counts, v_min, v_max = _bin_linear([])
        assert centers == []
        assert counts == []

    def test_single_value(self):
        centers, counts, v_min, v_max = _bin_linear([3.0])
        assert len(centers) == 1
        assert counts == [1]

    def test_aligned_bins(self):
        # Fav bins should align with all bins
        all_vals = [1, 2, 3, 4, 5]
        centers1, counts1, v_min, v_max = _bin_linear(all_vals, num_bins=5)
        fav_vals = [2, 4]
        centers2, counts2, _, _ = _bin_linear(
            fav_vals, num_bins=5, bin_min=v_min, bin_max=v_max
        )
        assert len(centers1) == len(centers2)
        assert sum(counts2) == 2


class TestGetSessionConditionChartData(TestCase):
    """Tests for session condition chart data service."""

    def setUp(self):
        from weather.models import Source, WeatherData

        self.user = User.objects.create_user(
            email="charttest@example.com", password="test123"
        )
        self.spot = SurfSpot.objects.create(
            name="Test Spot",
            latitude=37.0,
            longitude=-8.9,
            created_by=self.user,
        )
        self.prefs = UserSurfSpotPreferences.objects.create(
            user=self.user,
            spot=self.spot,
            best_swell_size_min=1.0,
            best_swell_size_max=2.5,
            best_swell_wave_period_min=8,
            best_swell_wave_period_max=14,
            best_swell_direction_min=270,
            best_swell_direction_max=330,
            best_wind_speed_min=5,
            best_wind_speed_max=20,
            best_wind_direction_min=0,
            best_wind_direction_max=90,
        )
        self.source = Source.objects.create(name="test-source")
        now = timezone.now()

        # Create sessions with weather data
        for i in range(5):
            session = SurfSession.objects.create(
                surfspot=self.spot,
                user=self.user,
                datetime=now - timedelta(days=i * 7),
                favorite=(i < 2),  # First 2 are favorites
            )
            # Weather data for each session
            WeatherData.objects.create(
                surfspot=self.spot,
                source=self.source,
                datetime=session.datetime,
                swell_wave_height=1.0 + i * 0.3,
                swell_wave_direction=280 + i * 10,
                swell_wave_period=9 + i,
                wind_speed=10 + i * 2,
                wind_direction=30 + i * 15,
                gust=15 + i * 3,
            )

    def test_returns_data_with_sessions(self):
        data = get_session_condition_chart_data(self.spot, self.user, prefs=self.prefs)
        assert data is not None
        assert data["session_count"] == 5
        assert data["fav_count"] == 2

    def test_returns_none_without_sessions(self):
        other_user = User.objects.create_user(
            email="other@example.com", password="test123"
        )
        data = get_session_condition_chart_data(self.spot, other_user)
        assert data is None

    def test_histogram_structure(self):
        data = get_session_condition_chart_data(self.spot, self.user, prefs=self.prefs)
        sh = data["swell_height"]
        assert sh is not None
        assert "bin_centers" in sh
        assert "counts" in sh
        assert sh["best_min"] == 1.0
        assert sh["best_max"] == 2.5
        assert sh["unit"] == "m"
        c = sh["counts"]
        total = sum(
            c["favorite"][i]
            + c["good"][i]
            + c["neutral"][i]
            + c["poor"][i]
            + c["unrated"][i]
            for i in range(len(sh["bin_centers"]))
        )
        assert total == 5
        assert sum(c["favorite"]) == 2  # first 2 sessions are favorites

    def test_polar_structure(self):
        data = get_session_condition_chart_data(self.spot, self.user, prefs=self.prefs)
        sd = data["swell_direction"]
        assert sd is not None
        assert len(sd["angles"]) == 36
        assert "counts" in sd
        c = sd["counts"]
        total = sum(
            c["favorite"][i]
            + c["good"][i]
            + c["neutral"][i]
            + c["poor"][i]
            + c["unrated"][i]
            for i in range(36)
        )
        assert total == 5
        assert sd["best_min"] == 270
        assert sd["best_max"] == 330

    def test_scatter_structure(self):
        data = get_session_condition_chart_data(self.spot, self.user, prefs=self.prefs)
        sc = data["swell_scatter"]
        assert sc is not None
        assert len(sc["x"]) == 5
        assert len(sc["y"]) == 5
        assert len(sc["source_type"]) == 5
        assert len(sc["rating"]) == 5
        assert len(sc["favorite"]) == 5
        assert sc["best_rect"] is not None
        assert sc["best_rect"]["x_min"] == 8
        assert sc["best_rect"]["y_min"] == 1.0

    def test_wind_charts(self):
        data = get_session_condition_chart_data(self.spot, self.user, prefs=self.prefs)
        assert data["wind_gust"] is not None
        assert data["wind_direction"] is not None
        assert data["wind_scatter"] is not None
        # Wind gust has no best_* range
        assert data["wind_gust"]["best_min"] is None
        assert data["wind_gust"]["best_max"] is None
        # Wind scatter has best rect from prefs
        ws = data["wind_scatter"]
        assert ws["best_rect"] is not None
        assert ws["best_rect"]["x_min"] == 0
        assert ws["best_rect"]["y_min"] == 5

    def test_no_weather_data_returns_none(self):
        spot2 = SurfSpot.objects.create(
            name="Empty Spot", latitude=37.1, longitude=-8.8, created_by=self.user
        )
        SurfSession.objects.create(
            surfspot=spot2,
            user=self.user,
            datetime=timezone.now(),
        )
        data = get_session_condition_chart_data(spot2, self.user)
        assert data is None


class CircularPercentileTest(TestCase):
    """Test _circular_percentile helper."""

    def test_simple_range(self):
        angles = [10, 20, 30, 40, 50]
        result = _circular_percentile(angles, 10, 90)
        assert result is not None
        lo, hi = result
        assert lo >= 0
        assert hi <= 360

    def test_wraparound(self):
        angles = [350, 355, 0, 5, 10]
        result = _circular_percentile(angles, 10, 90)
        assert result is not None

    def test_single_value_returns_none(self):
        assert _circular_percentile([90], 10, 90) is None

    def test_empty_returns_none(self):
        assert _circular_percentile([], 10, 90) is None


class PercentileTest(TestCase):
    """Test _percentile helper."""

    def test_basic(self):
        values = list(range(1, 101))
        assert _percentile(values, 50) == pytest.approx(50.5, abs=0.5)

    def test_two_values(self):
        assert _percentile([10, 20], 50) == pytest.approx(15.0)


class DeriveSpotPreferencesTest(TestCase):
    """Test derive_spot_preferences service function."""

    def setUp(self):
        from weather.models import Source, WeatherData

        self.user = User.objects.create_user(
            email="derive@example.com", password="testpass123"
        )
        self.spot = SurfSpot.objects.create(
            name="Derive Spot",
            latitude=43.0,
            longitude=-1.5,
            created_by=self.user,
        )
        self.source, _ = Source.objects.get_or_create(name="test-source")

        # Create 6 sessions with matching weather data
        base_time = timezone.now() - timedelta(days=30)
        for i in range(6):
            session_dt = base_time + timedelta(days=i)
            SurfSession.objects.create(
                surfspot=self.spot,
                user=self.user,
                datetime=session_dt,
            )
            WeatherData.objects.create(
                surfspot=self.spot,
                source=self.source,
                datetime=session_dt,
                swell_wave_height=1.0 + i * 0.2,
                swell_wave_direction=270 + i * 5,
                swell_wave_period=8 + i * 0.5,
                wind_speed=10 + i,
                wind_direction=180 + i * 10,
            )

    def test_returns_suggestions_with_enough_sessions(self):
        result = derive_spot_preferences(self.spot, self.user)
        assert result is not None
        assert "best_swell_direction_min" in result
        assert "best_swell_direction_max" in result
        assert "best_wind_direction_min" in result
        assert "best_wind_direction_max" in result
        assert "best_swell_size_min" in result
        assert "best_swell_size_max" in result

    def test_returns_none_with_few_sessions(self):
        user2 = User.objects.create_user(
            email="few@example.com", password="testpass123"
        )
        result = derive_spot_preferences(self.spot, user2)
        assert result is None


class SpotPreferencesPartialViewTest(TestCase):
    """Test HTMX preferences partial views."""

    def setUp(self):
        self.user = User.objects.create_user(
            email="partial@example.com", password="testpass123"
        )
        self.spot = SurfSpot.objects.create(
            name="Partial Spot",
            latitude=43.0,
            longitude=-1.5,
            created_by=self.user,
        )
        self.client = Client()
        self.client.login(email="partial@example.com", password="testpass123")

    def test_partial_display_mode(self):
        url = reverse("surf:spot_preferences_partial", args=[self.spot.id])
        response = self.client.get(url)
        assert response.status_code == 200
        assert b"My Optimal Conditions" in response.content

    def test_partial_edit_mode(self):
        url = reverse("surf:spot_preferences_partial", args=[self.spot.id])
        response = self.client.get(url + "?edit=1")
        assert response.status_code == 200
        assert b"Save Preferences" in response.content

    def test_save_preferences(self):
        url = reverse("surf:spot_preferences_save", args=[self.spot.id])
        response = self.client.post(
            url,
            {
                "best_swell_direction_min": "270",
                "best_swell_direction_max": "330",
                "best_wind_direction_min": "180",
                "best_wind_direction_max": "225",
                "best_swell_size_min": "1.0",
                "best_swell_size_max": "2.5",
                "best_tide": "mid",
            },
        )
        assert response.status_code == 200
        prefs = UserSurfSpotPreferences.objects.get(user=self.user, spot=self.spot)
        assert prefs.best_swell_direction_min == 270.0
        assert prefs.best_wind_direction_min == 180.0
        assert prefs.best_swell_size_min == 1.0
        assert prefs.best_tide == "mid"

    def test_save_clears_empty_fields(self):
        # First set some values
        UserSurfSpotPreferences.objects.create(
            user=self.user,
            spot=self.spot,
            best_swell_size_min=1.0,
            best_swell_size_max=2.0,
        )
        url = reverse("surf:spot_preferences_save", args=[self.spot.id])
        # POST without swell_size fields
        response = self.client.post(url, {"best_tide": "low"})
        assert response.status_code == 200
        prefs = UserSurfSpotPreferences.objects.get(user=self.user, spot=self.spot)
        assert prefs.best_swell_size_min is None
        assert prefs.best_tide == "low"


class SpotCreateTest(TestCase):
    """Test spot creation."""

    def setUp(self):
        self.user = User.objects.create_user(
            email="create_dir@example.com", password="testpass123"
        )
        self.client = Client()
        self.client.login(email="create_dir@example.com", password="testpass123")

    @patch("surf.views.fetch_forecast_for_spot")
    def test_create_spot(self, mock_fetch):
        mock_fetch.delay = MagicMock()
        url = reverse("surf:spot_create")
        response = self.client.post(
            url,
            {
                "name": "New Spot",
                "country": "PT",
                "latitude": "43.0",
                "longitude": "-1.5",
            },
        )
        assert response.status_code == 302
        spot = SurfSpot.objects.get(name="New Spot")
        assert not UserSurfSpotPreferences.objects.filter(
            user=self.user, spot=spot
        ).exists()


class SurfSpotCheckModelTest(TestCase):
    """Test SurfSpotCheck model functionality."""

    def setUp(self):
        self.user = User.objects.create_user(
            email="check@example.com", password="testpass123"
        )
        self.spot = SurfSpot.objects.create(
            name="Check Spot",
            country="PT",
            latitude=39.4158,
            longitude=-9.4161,
            created_by=self.user,
        )

    def test_check_creation(self):
        check = SurfSpotCheck.objects.create(
            user=self.user,
            surfspot=self.spot,
            datetime=timezone.now(),
            wave_size="chest-head",
            surf_condition_rating=4,
            crowd_rating=2,
            comment="Looks good",
        )
        assert check.user == self.user
        assert check.surfspot == self.spot
        assert check.wave_size == "chest-head"
        assert check.surf_condition_rating == 4
        assert check.crowd_rating == 2
        assert check.comment == "Looks good"

    def test_check_minimal_creation(self):
        check = SurfSpotCheck.objects.create(
            user=self.user,
            surfspot=self.spot,
            datetime=timezone.now(),
        )
        assert check.wave_size == ""
        assert check.surf_condition_rating is None
        assert check.crowd_rating is None
        assert check.comment is None

    def test_check_str_representation(self):
        dt = timezone.now()
        check = SurfSpotCheck.objects.create(
            user=self.user, surfspot=self.spot, datetime=dt
        )
        assert str(check) == f"Check: check@example.com - Check Spot ({dt.date()})"

    def test_check_uniqueness_constraint(self):
        dt = timezone.now()
        SurfSpotCheck.objects.create(user=self.user, surfspot=self.spot, datetime=dt)
        with pytest.raises(IntegrityError):
            SurfSpotCheck.objects.create(
                user=self.user, surfspot=self.spot, datetime=dt
            )

    def test_check_ordering(self):
        now = timezone.now()
        c1 = SurfSpotCheck.objects.create(
            user=self.user, surfspot=self.spot, datetime=now - timedelta(hours=2)
        )
        c2 = SurfSpotCheck.objects.create(
            user=self.user, surfspot=self.spot, datetime=now
        )
        checks = list(SurfSpotCheck.objects.all())
        assert checks == [c2, c1]  # newest first


class SurfSpotCheckFormTest(TestCase):
    """Test SurfSpotCheckForm."""

    def test_valid_form(self):
        from surf.forms import SurfSpotCheckForm

        data = {
            "datetime": "2025-06-15T10:00",
            "wave_size": "chest-head",
            "surf_condition_rating": 4,
            "crowd_rating": 2,
            "comment": "Clean and fun",
        }
        form = SurfSpotCheckForm(data)
        assert form.is_valid()

    def test_minimal_form(self):
        from surf.forms import SurfSpotCheckForm

        data = {"datetime": "2025-06-15T10:00", "surf_condition_rating": 3}
        form = SurfSpotCheckForm(data)
        assert form.is_valid()

    def test_missing_surf_condition_rating(self):
        from surf.forms import SurfSpotCheckForm

        data = {"datetime": "2025-06-15T10:00"}
        form = SurfSpotCheckForm(data)
        assert not form.is_valid()
        assert "surf_condition_rating" in form.errors

    def test_missing_datetime(self):
        from surf.forms import SurfSpotCheckForm

        data = {"wave_size": "overhead"}
        form = SurfSpotCheckForm(data)
        assert not form.is_valid()
        assert "datetime" in form.errors


class SurfSpotCheckViewsTest(TestCase):
    """Test spot check CRUD views."""

    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(
            email="checkview@example.com", password="testpass123"
        )
        self.other_user = User.objects.create_user(
            email="other@example.com", password="testpass123"
        )
        self.spot = SurfSpot.objects.create(
            name="View Spot",
            country="PT",
            latitude=39.4158,
            longitude=-9.4161,
            created_by=self.user,
        )
        self.check = SurfSpotCheck.objects.create(
            user=self.user,
            surfspot=self.spot,
            datetime=timezone.now(),
            wave_size="waist-chest",
            surf_condition_rating=3,
        )

    def _login(self):
        self.client.login(email="checkview@example.com", password="testpass123")

    # -- check_create --

    def test_check_create_requires_login(self):
        url = reverse("surf:spot_check_create", args=[self.spot.id])
        response = self.client.get(url)
        assert response.status_code == 302

    def test_check_create_get(self):
        self._login()
        url = reverse("surf:spot_check_create", args=[self.spot.id])
        response = self.client.get(url)
        assert response.status_code == 200
        self.assertContains(response, "Spot Check")
        self.assertContains(response, "View Spot")

    def test_check_create_post(self):
        self._login()
        url = reverse("surf:spot_check_create", args=[self.spot.id])
        response = self.client.post(
            url,
            {
                "datetime": "2025-07-01T08:00",
                "wave_size": "overhead",
                "surf_condition_rating": 5,
                "crowd_rating": 1,
                "comment": "Epic morning",
            },
        )
        assert response.status_code == 302
        check = SurfSpotCheck.objects.get(comment="Epic morning")
        assert check.surfspot == self.spot
        assert check.user == self.user
        assert check.wave_size == "overhead"

    # -- check_detail --

    def test_check_detail_requires_login(self):
        url = reverse("surf:spot_check_detail", args=[self.check.id])
        response = self.client.get(url)
        assert response.status_code == 302

    @patch("surf.services.weather.get_hourly_weather")
    def test_check_detail(self, mock_weather):
        mock_weather.return_value = (None, [])
        self._login()
        url = reverse("surf:spot_check_detail", args=[self.check.id])
        response = self.client.get(url)
        assert response.status_code == 200
        self.assertContains(response, "View Spot")

    @patch("surf.services.weather.get_hourly_weather")
    def test_check_detail_other_user_denied(self, mock_weather):
        mock_weather.return_value = (None, [])
        self.client.login(email="other@example.com", password="testpass123")
        url = reverse("surf:spot_check_detail", args=[self.check.id])
        response = self.client.get(url)
        assert response.status_code == 404

    # -- check_edit --

    def test_check_edit_get(self):
        self._login()
        url = reverse("surf:spot_check_edit", args=[self.check.id])
        response = self.client.get(url)
        assert response.status_code == 200
        self.assertContains(response, "Edit Spot Check")

    def test_check_edit_post(self):
        self._login()
        url = reverse("surf:spot_check_edit", args=[self.check.id])
        response = self.client.post(
            url,
            {
                "datetime": "2025-07-01T09:00",
                "wave_size": "overhead",
                "surf_condition_rating": 5,
                "crowd_rating": 1,
                "comment": "Updated check",
            },
        )
        assert response.status_code == 302
        self.check.refresh_from_db()
        assert self.check.comment == "Updated check"
        assert self.check.wave_size == "overhead"

    def test_check_edit_other_user_denied(self):
        self.client.login(email="other@example.com", password="testpass123")
        url = reverse("surf:spot_check_edit", args=[self.check.id])
        response = self.client.get(url)
        assert response.status_code == 404

    # -- check_delete --

    def test_check_delete_post(self):
        self._login()
        url = reverse("surf:spot_check_delete", args=[self.check.id])
        response = self.client.post(url)
        assert response.status_code == 302
        assert not SurfSpotCheck.objects.filter(id=self.check.id).exists()

    @patch("surf.services.forecast.fetch_forecast_for_spot")
    def test_check_delete_from_detail_redirects_to_spot(self, mock_fetch):
        self._login()
        detail_url = reverse("surf:spot_check_detail", args=[self.check.id])
        response = self.client.post(
            reverse("surf:spot_check_delete", args=[self.check.id]),
            HTTP_REFERER=f"http://testserver{detail_url}",
        )
        self.assertRedirects(response, reverse("surf:spot_detail", args=[self.spot.id]))
        assert not SurfSpotCheck.objects.filter(id=self.check.id).exists()

    def test_check_delete_get_not_allowed(self):
        self._login()
        url = reverse("surf:spot_check_delete", args=[self.check.id])
        response = self.client.get(url)
        assert response.status_code == 405

    def test_check_delete_other_user_denied(self):
        self.client.login(email="other@example.com", password="testpass123")
        url = reverse("surf:spot_check_delete", args=[self.check.id])
        response = self.client.post(url)
        assert response.status_code == 404

    # -- convert_check_to_session --

    def test_convert_get_prefills_form(self):
        self._login()
        url = reverse("surf:convert_spot_check_to_session", args=[self.check.id])
        response = self.client.get(url)
        assert response.status_code == 200
        self.assertContains(response, "Convert")

    def test_convert_post_creates_session_deletes_check(self):
        self._login()
        check_id = self.check.id
        url = reverse("surf:convert_spot_check_to_session", args=[check_id])
        response = self.client.post(
            url,
            {
                "datetime": "2025-07-01T08:00",
                "wave_size": "waist-chest",
                "surf_condition_rating": 3,
                "crowd_rating": 2,
                "comment": "Decided to surf",
            },
        )
        assert response.status_code == 302
        # Session created
        session = SurfSession.objects.get(comment="Decided to surf")
        assert session.surfspot == self.spot
        assert session.user == self.user
        # Check deleted
        assert not SurfSpotCheck.objects.filter(id=check_id).exists()

    def test_convert_other_user_denied(self):
        self.client.login(email="other@example.com", password="testpass123")
        url = reverse("surf:convert_spot_check_to_session", args=[self.check.id])
        response = self.client.get(url)
        assert response.status_code == 404


class HomeQuickCheckTest(TestCase):
    """Test home page quick-check cards and mixed recent activity."""

    def setUp(self):
        self.user = User.objects.create_user(
            email="homecheck@example.com", password="testpass123"
        )
        self.spot = SurfSpot.objects.create(
            name="Fav Spot",
            country="PT",
            latitude=39.0,
            longitude=-9.0,
            created_by=self.user,
        )

    def _login(self):
        self.client.login(email="homecheck@example.com", password="testpass123")

    def test_home_shows_favorite_spots_as_quick_check(self):
        UserSurfSpotPreferences.objects.create(
            user=self.user, spot=self.spot, is_favorite=True
        )
        self._login()
        response = self.client.get(reverse("surf:home"))
        assert response.status_code == 200
        self.assertContains(response, "Quick Spot Check")
        self.assertContains(response, "Fav Spot")

    def test_home_shows_recent_session_spots(self):
        SurfSession.objects.create(
            user=self.user,
            surfspot=self.spot,
            datetime=timezone.now(),
            title="Test Session",
        )
        self._login()
        response = self.client.get(reverse("surf:home"))
        self.assertContains(response, "Fav Spot")
        assert self.spot in response.context["quick_check_spots"]

    def test_home_recent_activity_includes_checks(self):
        SurfSpotCheck.objects.create(
            user=self.user,
            surfspot=self.spot,
            datetime=timezone.now(),
            comment="Morning check",
        )
        self._login()
        response = self.client.get(reverse("surf:home"))
        self.assertContains(response, "Check")
        assert any(
            e["type"] == "spot_check" for e in response.context["recent_activity"]
        )

    def test_home_empty_quick_check(self):
        self._login()
        response = self.client.get(reverse("surf:home"))
        self.assertContains(response, "Add spots and mark them as favorites")


class SessionListChecksTest(TestCase):
    """Test that session_list includes checks section."""

    def setUp(self):
        self.user = User.objects.create_user(
            email="listcheck@example.com", password="testpass123"
        )
        self.spot = SurfSpot.objects.create(
            name="List Spot",
            country="PT",
            latitude=39.0,
            longitude=-9.0,
            created_by=self.user,
        )

    def test_session_list_shows_checks(self):
        SurfSpotCheck.objects.create(
            user=self.user,
            surfspot=self.spot,
            datetime=timezone.now(),
        )
        self.client.login(email="listcheck@example.com", password="testpass123")
        response = self.client.get(reverse("surf:session_list"))
        assert response.status_code == 200
        self.assertContains(response, "Spot Checks")
        assert response.context["spot_check_count"] == 1

    def test_check_list_endpoint(self):
        """Check list HTMX endpoint returns paginated checks."""
        SurfSpotCheck.objects.create(
            user=self.user,
            surfspot=self.spot,
            datetime=timezone.now(),
        )
        self.client.login(email="listcheck@example.com", password="testpass123")
        response = self.client.get(reverse("surf:spot_check_list"))
        assert response.status_code == 200


class SpotLogPaginationTest(TestCase):
    """Tests for spot log tab session/check pagination endpoints."""

    def setUp(self):
        self.user = get_user_model().objects.create_user(
            email="logpag@example.com", password="testpass123"
        )
        self.spot = SurfSpot.objects.create(
            name="Log Pagination Spot",
            latitude=43.0,
            longitude=-3.0,
            created_by=self.user,
        )
        self.client.login(email="logpag@example.com", password="testpass123")

    def test_spot_log_sessions_endpoint(self):
        response = self.client.get(
            reverse("surf:spot_log_sessions", args=[self.spot.id])
        )
        assert response.status_code == 200

    def test_spot_log_checks_endpoint(self):
        response = self.client.get(
            reverse("surf:spot_log_spot_checks", args=[self.spot.id])
        )
        assert response.status_code == 200

    def test_spot_log_sessions_pagination(self):
        """Sessions paginate at 5 per page."""
        for _i in range(7):
            SurfSession.objects.create(
                user=self.user,
                surfspot=self.spot,
                datetime=timezone.now(),
            )
        response = self.client.get(
            reverse("surf:spot_log_sessions", args=[self.spot.id])
        )
        assert response.context["has_next"] is True
        assert response.context["next_page"] == 2
        assert len(response.context["sessions"]) == 5

    def test_spot_log_sessions_access_control(self):
        """Cannot view sessions for another user's private spot."""
        other_user = get_user_model().objects.create_user(
            email="other@example.com", password="testpass123"
        )
        private_spot = SurfSpot.objects.create(
            name="Private Spot",
            latitude=43.0,
            longitude=-3.0,
            created_by=other_user,
            visibility="private",
        )
        response = self.client.get(
            reverse("surf:spot_log_sessions", args=[private_spot.id])
        )
        assert response.content == b""


# --- Service Layer Unit Tests ---


class VisibleSpotsServiceTest(TestCase):
    """Test visible_spots service function."""

    def setUp(self):
        self.owner = User.objects.create_user(email="owner@test.com", password="pass")
        self.other = User.objects.create_user(email="other@test.com", password="pass")
        self.private_spot = SurfSpot.objects.create(
            name="Private", latitude=1, longitude=1, created_by=self.owner
        )
        self.public_spot = SurfSpot.objects.create(
            name="Public",
            latitude=2,
            longitude=2,
            created_by=self.owner,
            visibility="public",
        )

    def test_owner_sees_all_own_spots(self):
        spots = visible_spots(self.owner)
        assert self.private_spot in spots
        assert self.public_spot in spots

    def test_other_sees_only_public(self):
        spots = visible_spots(self.other)
        assert self.public_spot in spots
        assert self.private_spot not in spots


class PermissionServiceTest(TestCase):
    """Test can_view_spot and can_edit_spot."""

    def setUp(self):
        self.owner = User.objects.create_user(email="owner@test.com", password="pass")
        self.other = User.objects.create_user(email="other@test.com", password="pass")
        self.staff = User.objects.create_user(
            email="staff@test.com", password="pass", is_staff=True
        )
        self.private_spot = SurfSpot.objects.create(
            name="Private", latitude=1, longitude=1, created_by=self.owner
        )
        self.public_spot = SurfSpot.objects.create(
            name="Public",
            latitude=2,
            longitude=2,
            created_by=self.owner,
            visibility="public",
        )

    def test_can_view_own_private(self):
        assert can_view_spot(self.owner, self.private_spot) is True

    def test_cannot_view_other_private(self):
        assert can_view_spot(self.other, self.private_spot) is False

    def test_anyone_can_view_public(self):
        assert can_view_spot(self.other, self.public_spot) is True

    def test_owner_cannot_edit_public(self):
        assert can_edit_spot(self.owner, self.public_spot) is False

    def test_staff_can_edit_public(self):
        assert can_edit_spot(self.staff, self.public_spot) is True

    def test_owner_can_edit_private(self):
        assert can_edit_spot(self.owner, self.private_spot) is True

    def test_other_cannot_edit_private(self):
        assert can_edit_spot(self.other, self.private_spot) is False


class GetFilteredSpotsServiceTest(TestCase):
    """Test get_filtered_spots service function."""

    def setUp(self):
        self.user = User.objects.create_user(email="filter@test.com", password="pass")
        self.spot_fr = SurfSpot.objects.create(
            name="Hossegor",
            country="FR",
            region="Landes",
            latitude=43.6,
            longitude=-1.4,
            created_by=self.user,
        )
        self.spot_pt = SurfSpot.objects.create(
            name="Nazare",
            country="PT",
            region="Centro",
            latitude=39.6,
            longitude=-9.0,
            created_by=self.user,
        )

    def test_no_filters_returns_all(self):
        result = get_filtered_spots(self.user, {})
        assert result["filtered_count"] == 2

    def test_filter_by_country(self):
        result = get_filtered_spots(self.user, {"country": "FR"})
        assert result["filtered_count"] == 1
        assert self.spot_fr in result["spots"]

    def test_filter_by_name(self):
        result = get_filtered_spots(self.user, {"name": "Naz"})
        assert result["filtered_count"] == 1

    def test_sort_by_name(self):
        result = get_filtered_spots(self.user, {"sort": "name"})
        spots = list(result["spots"])
        assert spots[0].name == "Hossegor"
        assert spots[1].name == "Nazare"

    def test_invalid_sort_defaults_to_name(self):
        result = get_filtered_spots(self.user, {"sort": "invalid"})
        spots = list(result["spots"])
        assert spots[0].name == "Hossegor"

    def test_total_spots_reflects_all_when_filtered(self):
        result = get_filtered_spots(self.user, {"country": "FR"})
        assert result["filtered_count"] == 1
        assert result["total_spots"] == 2

    def test_current_filters_in_result(self):
        result = get_filtered_spots(self.user, {"country": "FR", "sort": "name"})
        assert result["current_filters"]["country"] == "FR"
        assert result["current_filters"]["sort"] == "name"


class GetFilteredSessionsServiceTest(TestCase):
    """Test get_filtered_sessions service function."""

    def setUp(self):
        self.user = User.objects.create_user(email="sess@test.com", password="pass")
        self.spot = SurfSpot.objects.create(
            name="Test Spot", latitude=1, longitude=1, created_by=self.user
        )
        self.s1 = SurfSession.objects.create(
            user=self.user,
            surfspot=self.spot,
            datetime=timezone.now() - timedelta(days=1),
            favorite=True,
        )
        self.s2 = SurfSession.objects.create(
            user=self.user,
            surfspot=self.spot,
            datetime=timezone.now(),
            favorite=False,
        )

    def test_no_filters_returns_all(self):
        result = get_filtered_sessions(self.user, {})
        assert result["filtered_count"] == 2

    def test_filter_favorites(self):
        result = get_filtered_sessions(self.user, {"favorite": "true"})
        assert result["filtered_count"] == 1

    def test_sort_by_datetime(self):
        result = get_filtered_sessions(self.user, {"sort": "datetime"})
        sessions = list(result["sessions"])
        assert sessions[0].id == self.s1.id  # older first

    def test_includes_check_count(self):
        SurfSpotCheck.objects.create(
            user=self.user, surfspot=self.spot, datetime=timezone.now()
        )
        result = get_filtered_sessions(self.user, {})
        assert result["spot_check_count"] == 1


class LocalizeToUtcServiceTest(TestCase):
    """Test localize_to_utc utility."""

    def setUp(self):
        self.user = User.objects.create_user(email="tz@test.com", password="pass")
        # Hossegor is UTC+1 (CET) / UTC+2 (CEST)
        self.spot = SurfSpot.objects.create(
            name="Hossegor",
            latitude=43.66,
            longitude=-1.44,
            created_by=self.user,
        )

    def test_converts_naive_to_utc(self):
        from datetime import datetime

        naive = datetime(2025, 7, 15, 10, 0)  # 10:00 local (CEST = UTC+2)
        result = localize_to_utc(naive, self.spot)
        assert result.tzname() == "UTC"
        assert result.hour == 8  # 10:00 CEST = 08:00 UTC


class GetSessionDetailContextTest(TestCase):
    """Test get_session_detail_context service function."""

    def setUp(self):
        self.user = User.objects.create_user(email="det@test.com", password="pass")
        self.spot = SurfSpot.objects.create(
            name="Test", latitude=43.0, longitude=-1.0, created_by=self.user
        )
        self.session = SurfSession.objects.create(
            user=self.user, surfspot=self.spot, datetime=timezone.now()
        )

    def test_returns_expected_keys(self):
        ctx = get_session_detail_context(self.session)
        assert "session" in ctx
        assert "forecast_json" in ctx
        assert "has_data" in ctx
        assert "spot_tz" in ctx

    def test_session_in_context(self):
        ctx = get_session_detail_context(self.session)
        assert ctx["session"] == self.session


class GetSpotCheckDetailContextTest(TestCase):
    """Test get_spot_check_detail_context service function."""

    def setUp(self):
        self.user = User.objects.create_user(email="chk@test.com", password="pass")
        self.spot = SurfSpot.objects.create(
            name="Test", latitude=43.0, longitude=-1.0, created_by=self.user
        )
        self.check = SurfSpotCheck.objects.create(
            user=self.user, surfspot=self.spot, datetime=timezone.now()
        )

    def test_returns_expected_keys(self):
        ctx = get_spot_check_detail_context(self.check)
        assert "spot_check" in ctx
        assert "forecast_json" in ctx
        assert "has_data" in ctx
        assert "spot_tz" in ctx


class GetInsightsTabContextTest(TestCase):
    """Test get_insights_tab_context service function."""

    def setUp(self):
        self.user = User.objects.create_user(email="ins@test.com", password="pass")
        self.spot = SurfSpot.objects.create(
            name="Test", latitude=43.0, longitude=-1.0, created_by=self.user
        )

    def test_returns_expected_keys(self):
        ctx = get_insights_tab_context(self.spot, self.user)
        assert "spot" in ctx
        assert "prefs" in ctx
        assert "chart_data" in ctx
        assert "session_count" in ctx

    def test_creates_prefs_if_missing(self):
        assert not UserSurfSpotPreferences.objects.filter(
            user=self.user, spot=self.spot
        ).exists()
        get_insights_tab_context(self.spot, self.user)
        assert UserSurfSpotPreferences.objects.filter(
            user=self.user, spot=self.spot
        ).exists()
