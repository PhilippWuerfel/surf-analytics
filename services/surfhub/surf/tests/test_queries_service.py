"""Tests for annotate_favorites() — queryset annotation for spot favorites."""

import pytest

from surf.models import SurfSpot, UserSurfSpotPreferences
from surf.services.queries import annotate_favorites


@pytest.mark.django_db
class TestAnnotateFavorites:
    def test_favorite_spot_annotated_true(self, user, spot):
        UserSurfSpotPreferences.objects.create(user=user, spot=spot, is_favorite=True)

        qs = annotate_favorites(SurfSpot.objects.filter(pk=spot.pk), user)

        assert qs.first().is_favorite is True

    def test_non_favorite_annotated_false(self, user, spot):
        UserSurfSpotPreferences.objects.create(user=user, spot=spot, is_favorite=False)

        qs = annotate_favorites(SurfSpot.objects.filter(pk=spot.pk), user)

        assert qs.first().is_favorite is False

    def test_no_prefs_annotated_false(self, user, spot):
        qs = annotate_favorites(SurfSpot.objects.filter(pk=spot.pk), user)

        assert qs.first().is_favorite is False

    def test_mixed_spots(self, user):
        fav_spot = SurfSpot.objects.create(
            name="Fav Spot", latitude=39.0, longitude=-9.0, created_by=user
        )
        nonfav_spot = SurfSpot.objects.create(
            name="NonFav Spot", latitude=39.1, longitude=-9.1, created_by=user
        )
        noprefs_spot = SurfSpot.objects.create(
            name="NoPref Spot", latitude=39.2, longitude=-9.2, created_by=user
        )
        UserSurfSpotPreferences.objects.create(
            user=user, spot=fav_spot, is_favorite=True
        )
        UserSurfSpotPreferences.objects.create(
            user=user, spot=nonfav_spot, is_favorite=False
        )

        qs = annotate_favorites(
            SurfSpot.objects.filter(
                pk__in=[fav_spot.pk, nonfav_spot.pk, noprefs_spot.pk]
            ),
            user,
        )

        results = {s.name: s.is_favorite for s in qs}
        assert results["Fav Spot"] is True
        assert results["NonFav Spot"] is False
        assert results["NoPref Spot"] is False
