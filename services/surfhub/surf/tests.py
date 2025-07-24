"""Comprehensive test suite for surf app."""

from datetime import datetime, timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase
from django.urls import reverse

from .models import SurfSession, SurfSpot
from .services import SpotRecommendationService

User = get_user_model()


class SurfSpotModelTest(TestCase):
    """Test SurfSpot model functionality."""

    def setUp(self):
        self.user = User.objects.create_user(
            email="test@example.com", password="testpass123", experience_level="basic"
        )

    def test_surf_spot_creation(self):
        """Test creating a surf spot."""
        spot = SurfSpot.objects.create(
            name="Test Spot",
            country_code="PT",
            region="Ericeira",
            latitude=39.4158,
            longitude=-9.4161,
            break_type="beach",
            best_tide="mid",
        )

        assert spot.name == "Test Spot"
        assert spot.country_code == "PT"
        assert spot.region == "Ericeira"
        assert float(spot.latitude) == 39.4158
        assert float(spot.longitude) == -9.4161
        assert spot.break_type == "beach"
        assert spot.best_tide == "mid"

    def test_surf_spot_str_representation(self):
        """Test string representation of surf spot."""
        spot = SurfSpot.objects.create(name="Test Spot", country_code="PT")
        assert str(spot) == "Test Spot (Portugal)"

    def test_surf_spot_optional_fields(self):
        """Test surf spot with minimal required fields."""
        spot = SurfSpot.objects.create(name="Minimal Spot", country_code="FR")

        assert spot.latitude is None
        assert spot.longitude is None
        assert spot.region == ""  # CharField defaults to empty string
        assert spot.description == ""  # TextField defaults to empty string


class SurfSessionModelTest(TestCase):
    """Test SurfSession model functionality."""

    def setUp(self):
        self.user = User.objects.create_user(
            email="test@example.com", password="testpass123", experience_level="basic"
        )

        self.spot = SurfSpot.objects.create(
            name="Test Spot", country_code="PT", latitude=39.4158, longitude=-9.4161
        )

    def test_surf_session_creation(self):
        """Test creating a surf session."""
        session_time = datetime.now()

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
        session_time = datetime.now()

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
        session_time = datetime.now()

        session = SurfSession.objects.create(
            user=self.user, surfspot=self.spot, datetime=session_time
        )

        expected = f"{self.user.email} - {self.spot.name} ({session_time.date()})"
        assert str(session) == expected


class SurfViewsTest(TestCase):
    """Test surf app views."""

    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(
            email="test@example.com", password="testpass123", experience_level="basic"
        )

        self.spot = SurfSpot.objects.create(
            name="Test Spot", country_code="PT", latitude=39.4158, longitude=-9.4161
        )

        self.session = SurfSession.objects.create(
            user=self.user,
            surfspot=self.spot,
            datetime=datetime.now(),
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
        self.assertContains(response, "Today's Top Surf Spots")

    def test_spot_list_view(self):
        """Test spot list view."""
        self.client.login(email="test@example.com", password="testpass123")
        response = self.client.get(reverse("surf:spot_list"))
        assert response.status_code == 200
        self.assertContains(response, "Test Spot")

    def test_spot_detail_view(self):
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
        User.objects.create_user(
            email="other@example.com", password="testpass123", experience_level="basic"
        )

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
            datetime=datetime.now(),
            title="Test Session 2",
        )
        session3 = SurfSession.objects.create(
            user=self.user,
            surfspot=self.spot,
            datetime=datetime.now(),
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

    def test_spot_create_post(self):
        """Test creating a new spot via POST."""
        self.client.login(email="test@example.com", password="testpass123")

        form_data = {
            "name": "New Spot",
            "country_code": "ES",
            "region": "Galicia",
            "latitude": 43.3623,
            "longitude": -8.4115,
            "break_type": "beach",
            "best_tide": "low",
        }

        response = self.client.post(reverse("surf:spot_create"), data=form_data)

        # Should redirect to spot list
        assert response.status_code == 302

        # Verify spot was created
        new_spot = SurfSpot.objects.get(name="New Spot")
        assert new_spot.country_code == "ES"
        assert new_spot.region == "Galicia"


class SpotRecommendationServiceTest(TestCase):
    """Test SpotRecommendationService functionality."""

    def setUp(self):
        self.user = User.objects.create_user(
            email="test@example.com", password="testpass123", experience_level="basic"
        )

        self.spot = SurfSpot.objects.create(
            name="Test Spot", country_code="PT", latitude=39.4158, longitude=-9.4161
        )

        self.service = SpotRecommendationService()

    @patch("surf.services.weather_service_manager")
    def test_get_top_spots_for_user(self, mock_weather_service):
        """Test getting top recommended spots."""
        # Mock weather service response
        mock_weather_service.get_current_conditions.return_value = {
            "wave_height": 1.5,
            "wind_speed": 10,
            "temperature": 20,
        }
        mock_weather_service.calculate_spot_score.return_value = 7.5

        spots = self.service.get_top_spots_for_user(self.user, limit=5)

        assert isinstance(spots, list)
        if spots:  # If weather service returns data
            assert "spot" in spots[0]
            assert "score" in spots[0]

    @patch("surf.services.weather_service_manager")
    def test_get_spot_details(self, mock_weather_service):
        """Test getting detailed spot information."""
        # Mock weather service responses
        mock_weather_service.get_current_conditions.return_value = {
            "wave_height": 1.5,
            "wind_speed": 10,
            "temperature": 20,
        }
        mock_weather_service.get_forecast.return_value = []
        mock_weather_service.calculate_spot_score.return_value = 7.5

        details = self.service.get_spot_details(self.spot, self.user)

        assert "spot" in details
        assert "current_conditions" in details
        assert "current_score" in details
        assert "forecast" in details
        assert "detailed_forecast" in details
        assert "user_sessions" in details
        assert "hourly_forecast" in details

        assert details["spot"] == self.spot

    def test_apply_user_preferences_basic_user(self):
        """Test user preference application for basic users."""
        # Basic users should get simplified scoring
        score = self.service._apply_user_preferences(self.spot, self.user, 7.5)
        assert isinstance(score, float)
        assert score >= 0
        assert score <= 10


class CSVUploadTest(TestCase):
    """Test CSV upload functionality."""

    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(
            email="test@example.com", password="testpass123", experience_level="basic"
        )

    def test_csv_upload_view(self):
        """Test CSV upload view is accessible."""
        self.client.login(email="test@example.com", password="testpass123")
        response = self.client.get(reverse("surf:csv_upload"))
        assert response.status_code == 200
        self.assertContains(response, "Upload")

    def test_csv_upload_post_no_file(self):
        """Test CSV upload without file."""
        self.client.login(email="test@example.com", password="testpass123")
        response = self.client.post(reverse("surf:csv_upload"), data={})
        # Should show form error
        assert response.status_code == 200

    def test_csv_upload_post_invalid_file(self):
        """Test CSV upload with invalid file."""
        self.client.login(email="test@example.com", password="testpass123")

        # Create invalid file
        invalid_file = SimpleUploadedFile(
            "test.txt", b"This is not a CSV file", content_type="text/plain"
        )

        response = self.client.post(
            reverse("surf:csv_upload"), data={"csv_file": invalid_file}
        )

        # Should show form with error
        assert response.status_code == 200
