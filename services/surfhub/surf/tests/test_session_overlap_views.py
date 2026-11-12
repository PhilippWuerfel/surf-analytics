"""Manual session create/edit reject overlaps with a form error that keeps input."""

from datetime import datetime, timedelta

import pytest
from django.urls import reverse

from surf.models import SurfSession
from surf.utils import localize_to_utc

BASE = {"wave_size": "waist-chest", "surf_condition_rating": 3, "crowd_rating": 2}
OVERLAP_ERROR = "A session already exists in this time range"


@pytest.fixture
def logged_in(client, user):
    client.force_login(user)
    return client


def _session(user, spot, hour, **kwargs):
    return SurfSession.objects.create(
        user=user,
        surfspot=spot,
        datetime=localize_to_utc(datetime(2025, 7, 1, hour), spot),
        **kwargs,
    )


@pytest.mark.django_db
class TestManualSessionOverlap:
    def test_create_overlap_shows_form_error_and_keeps_input(
        self, logged_in, user, spot
    ):
        existing = _session(user, spot, 8, elapsed_time=timedelta(hours=2))

        response = logged_in.post(
            reverse("surf:session_create", args=[spot.id]),
            {**BASE, "datetime": "2025-07-01T09:00", "comment": "Kept comment"},
        )

        assert response.status_code == 200
        assert OVERLAP_ERROR in str(response.context["form"].non_field_errors())
        assert reverse("surf:session_detail", args=[existing.id]) in (
            response.content.decode()
        )
        assert "Kept comment" in response.content.decode()
        assert SurfSession.objects.count() == 1

    def test_create_identical_start_without_duration_is_form_error(
        self, logged_in, user, spot
    ):
        _session(user, spot, 8)

        response = logged_in.post(
            reverse("surf:session_create", args=[spot.id]),
            {**BASE, "datetime": "2025-07-01T08:00", "comment": "Same start"},
        )

        assert response.status_code == 200
        assert OVERLAP_ERROR in str(response.context["form"].non_field_errors())
        assert SurfSession.objects.count() == 1

    def test_create_without_overlap_saves(self, logged_in, user, spot):
        _session(user, spot, 8, elapsed_time=timedelta(hours=1))

        response = logged_in.post(
            reverse("surf:session_create", args=[spot.id]),
            {**BASE, "datetime": "2025-07-01T14:00", "comment": "Afternoon"},
        )

        assert response.status_code == 302
        assert SurfSession.objects.filter(comment="Afternoon").exists()

    def test_edit_overlap_shows_form_error_and_keeps_stored_values(
        self, logged_in, user, spot
    ):
        _session(user, spot, 8, elapsed_time=timedelta(hours=2))
        edited = _session(user, spot, 14, comment="Original")

        response = logged_in.post(
            reverse("surf:session_edit", args=[edited.id]),
            {**BASE, "datetime": "2025-07-01T09:00", "comment": "Edited comment"},
        )

        assert response.status_code == 200
        assert OVERLAP_ERROR in str(response.context["form"].non_field_errors())
        assert "Edited comment" in response.content.decode()
        edited.refresh_from_db()
        assert edited.comment == "Original"
        assert edited.datetime == localize_to_utc(datetime(2025, 7, 1, 14), spot)
