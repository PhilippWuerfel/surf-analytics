"""Comprehensive test suite for surf app."""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from .models import SurfSession, SurfSpot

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
            email="test@example.com", password="testpass123"
        )

        self.spot = SurfSpot.objects.create(
            name="Test Spot",
            country_code="PT",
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


class SurfViewsTest(TestCase):
    """Test surf app views."""

    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(
            email="test@example.com", password="testpass123"
        )

        self.spot = SurfSpot.objects.create(
            name="Test Spot",
            country_code="PT",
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
