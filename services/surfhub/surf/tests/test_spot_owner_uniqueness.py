"""Spot names are unique per owner and location, not globally."""

from __future__ import annotations

from unittest.mock import patch

import pytest
from django.test import Client
from django.urls import reverse

from surf.models import SurfSpot
from users.models import CustomUser

LAT, LON = 39.4158, -9.4161


def _create_data(name: str = "Ribeira d'Ilhas") -> dict[str, str]:
    return {
        "name": name,
        "latitude": str(LAT),
        "longitude": str(LON),
        "region": "Ericeira",
        "country": "PT",
        "description": "",
        "break_type": "reef",
    }


@pytest.fixture
def owner(db) -> CustomUser:
    return CustomUser.objects.create_user(email="owner@example.test", password=None)


@pytest.fixture
def other(db) -> CustomUser:
    return CustomUser.objects.create_user(email="other@example.test", password=None)


@pytest.fixture(autouse=True)
def _no_forecast_task():
    with patch("surf.views.fetch_forecast_for_spot") as task:
        yield task


@pytest.mark.django_db
def test_other_users_private_spot_does_not_block_create(
    client: Client, owner: CustomUser, other: CustomUser
) -> None:
    SurfSpot.objects.create(
        name="Ribeira d'Ilhas",
        latitude=LAT,
        longitude=LON,
        country="PT",
        created_by=other,
        visibility="private",
    )
    client.force_login(owner)

    response = client.post(reverse("surf:spot_create"), _create_data())

    assert response.status_code == 302
    assert SurfSpot.objects.filter(created_by=owner, name="Ribeira d'Ilhas").exists()
    assert SurfSpot.objects.filter(name="Ribeira d'Ilhas").count() == 2


@pytest.mark.django_db
def test_own_duplicate_create_shows_form_error(
    client: Client, owner: CustomUser
) -> None:
    SurfSpot.objects.create(
        name="Ribeira d'Ilhas",
        latitude=LAT,
        longitude=LON,
        country="PT",
        created_by=owner,
    )
    client.force_login(owner)

    response = client.post(reverse("surf:spot_create"), _create_data())

    assert response.status_code == 200
    assert response.context["form"].errors["name"] == [
        "You already have a spot with this name at these coordinates."
    ]
    assert SurfSpot.objects.filter(created_by=owner).count() == 1


@pytest.mark.django_db
def test_rename_into_own_duplicate_shows_form_error(
    client: Client, owner: CustomUser
) -> None:
    SurfSpot.objects.create(
        name="Ribeira d'Ilhas",
        latitude=LAT,
        longitude=LON,
        country="PT",
        created_by=owner,
    )
    second = SurfSpot.objects.create(
        name="Reef", latitude=LAT, longitude=LON, country="PT", created_by=owner
    )
    client.force_login(owner)
    data = _create_data()
    del data["latitude"], data["longitude"]

    response = client.post(reverse("surf:spot_edit", args=[second.pk]), data)

    assert response.status_code == 200
    assert "name" in response.context["form"].errors
    second.refresh_from_db()
    assert second.name == "Reef"


@pytest.mark.django_db
def test_rename_matching_other_users_spot_is_allowed(
    client: Client, owner: CustomUser, other: CustomUser
) -> None:
    SurfSpot.objects.create(
        name="Ribeira d'Ilhas",
        latitude=LAT,
        longitude=LON,
        country="PT",
        created_by=other,
        visibility="public",
    )
    mine = SurfSpot.objects.create(
        name="Reef", latitude=LAT, longitude=LON, country="PT", created_by=owner
    )
    client.force_login(owner)
    data = _create_data()
    del data["latitude"], data["longitude"]

    response = client.post(reverse("surf:spot_edit", args=[mine.pk]), data)

    assert response.status_code == 302
    mine.refresh_from_db()
    assert mine.name == "Ribeira d'Ilhas"


@pytest.mark.django_db
def test_saving_unchanged_spot_is_not_a_duplicate(
    client: Client, owner: CustomUser
) -> None:
    spot = SurfSpot.objects.create(
        name="Ribeira d'Ilhas",
        latitude=LAT,
        longitude=LON,
        country="PT",
        created_by=owner,
    )
    client.force_login(owner)
    data = _create_data()
    del data["latitude"], data["longitude"]

    response = client.post(reverse("surf:spot_edit", args=[spot.pk]), data)

    assert response.status_code == 302


@pytest.mark.django_db
def test_visibility_change_does_not_collide(
    owner: CustomUser, other: CustomUser
) -> None:
    mine = SurfSpot.objects.create(
        name="Ribeira d'Ilhas",
        latitude=LAT,
        longitude=LON,
        country="PT",
        created_by=owner,
        visibility="private",
    )
    SurfSpot.objects.create(
        name="Ribeira d'Ilhas",
        latitude=LAT,
        longitude=LON,
        country="PT",
        created_by=other,
        visibility="public",
    )

    SurfSpot.objects.filter(pk=mine.pk).update(visibility="public")

    assert SurfSpot.objects.filter(visibility="public").count() == 2
