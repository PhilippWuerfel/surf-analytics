"""HTTP/render regressions for the bounded Home, Map and Plan conversion."""

from html.parser import HTMLParser

import pytest
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone

from surf.models import SurfSession, SurfSpot, SurfSpotCheck, UserSurfSpotPreferences

pytestmark = pytest.mark.django_db


class Elements(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.tags = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def by_id(self, element_id):
        return next(attrs for _, attrs in self.tags if attrs.get("id") == element_id)


@pytest.mark.parametrize("page", ["home", "spot_map", "plan"])
def test_pages_require_login(client, page):
    response = client.get(reverse(f"surf:{page}"))
    assert response.status_code == 302
    assert "login" in response.url


@pytest.mark.parametrize("page", ["home", "spot_map", "plan"])
@pytest.mark.parametrize("staff", [False, True])
def test_empty_pages_preserve_content(client, user, page, staff):
    user.is_staff = staff
    user.save(update_fields=["is_staff"])
    client.force_login(user)
    response = client.get(reverse(f"surf:{page}"))
    assert response.status_code == 200
    html = response.content.decode()
    assert "ui card" in html
    if page == "home":
        assert "No activity yet." in html
        assert "Add spots and mark them as favorites" in html
        assert "Coming soon: spot scoring" in html
        assert "Best Windows Next 3 Days" in html
    elif page == "plan":
        assert "Surf Trip Planner" in html
        assert "Coming soon" in html
        assert "7-day forecast comparison across your spots" in html
    else:
        assert 'id="map" data-ui-visualization' in html
        assert "window._mapMarkers" in html


def test_home_keeps_quick_checks_and_user_activity(client, user, spot):
    favorite = SurfSpot.objects.create(
        name="Favorite quick beach", latitude=41, longitude=-8, created_by=user
    )
    UserSurfSpotPreferences.objects.create(user=user, spot=favorite, is_favorite=True)
    session = SurfSession.objects.create(
        user=user,
        surfspot=spot,
        datetime=timezone.now(),
        title="My recent session",
        wave_size="waist",
        personal_rating=4,
        favorite=True,
    )
    check = SurfSpotCheck.objects.create(
        user=user,
        surfspot=spot,
        datetime=timezone.now(),
        wave_size="waist",
        surf_condition_rating=3,
    )
    other = type(user).objects.create_user(email="other-home@test.com", password=None)
    SurfSession.objects.create(
        user=other, surfspot=spot, datetime=timezone.now(), title="Other private log"
    )
    client.force_login(user)
    response = client.get(reverse("surf:home"))
    html = response.content.decode()
    assert response.status_code == 200
    assert "Other private log" not in html
    elements = Elements(html)
    hrefs = [attrs.get("href") for tag, attrs in elements.tags if tag == "a"]
    for page, pk in [
        ("spot_check_create", favorite.pk),
        ("spot_check_create", spot.pk),
        ("session_detail", session.pk),
        ("spot_check_detail", check.pk),
    ]:
        assert reverse(f"surf:{page}", args=[pk]) in hrefs
    assert "home-page-wave-badge" in html
    assert "home-page-check-badge" in html
    assert "My recent session" in html
    assert "4/5" in html
    assert "3/5" in html


@pytest.mark.parametrize("staff", [False, True])
@pytest.mark.parametrize(
    "filters",
    [
        {},
        {"visibility": "private"},
        {"visibility": "public"},
        {"name": "Public"},
        {"country": "ES"},
        {"region": "Own"},
    ],
)
def test_map_keeps_visibility_filters_and_favorite_metadata(
    client, user, spot, staff, filters
):
    spot.region = "Own region"
    spot.save(update_fields=["region"])
    user.is_staff = staff
    user.save(update_fields=["is_staff"])
    other = type(user).objects.create_user(email="other-map@test.com", password=None)
    public = SurfSpot.objects.create(
        name="Public map beach",
        country="ES",
        region="Public region",
        latitude=43,
        longitude=-2,
        created_by=other,
        visibility="public",
    )
    SurfSpot.objects.create(
        name="Hidden map beach",
        country="DE",
        region="Hidden region",
        latitude=42,
        longitude=-3,
        created_by=other,
    )
    UserSurfSpotPreferences.objects.create(user=user, spot=public, is_favorite=True)
    client.force_login(user)
    response = client.get(reverse("surf:spot_map"), filters)
    html = response.content.decode()
    assert response.status_code == 200
    assert "Hidden map beach" not in html
    assert "Hidden region" not in html
    expected = [spot, public]
    if filters in ({"visibility": "private"}, {"region": "Own"}):
        expected = [spot]
    elif filters:
        expected = [public]
    assert {s.pk for s in response.context["spots"]} == {s.pk for s in expected}
    if public in expected:
        assert "v:'public',f:true" in html
    assert 'x-model="search"' in html
    assert 'x-model="country"' in html
    assert 'x-model="region"' in html
    assert 'x-model="visibility"' in html
    assert "syncMarkers()" in html
    assert "marker.bindPopup" in html
    assert "View Details →" in html


@pytest.mark.parametrize("page", ["home", "spot_map", "plan"])
def test_page_components_isolate_hostile_parent_context(user, spot, page):
    html = render_to_string(
        f"surf/{page}.html",
        {
            "user": user,
            "quick_check_spots": [spot],
            "recent_activity": [],
            "spots": [spot],
            "all_countries": ["PT"],
            "all_regions": ["North & South"],
            "href": "/ambient-target/",
            "variant": "destructive",
            "type": "reset",
            "class": "ambient-class",
            "slot": "ambient-slot",
            "title": "ambient-title",
            "text": "ambient-text",
            "disabled": True,
            "attrs": {"disabled": True, "title": "ambient-attrs"},
        },
    )
    elements = Elements(html)
    components = [
        attrs for _, attrs in elements.tags if "ui" in attrs.get("class", "").split()
    ]
    assert components
    for attrs in components:
        assert "ambient-class" not in attrs.get("class", "")
        assert attrs.get("href") != "/ambient-target/"
        assert attrs.get("type") != "reset"
        assert attrs.get("title") not in {"ambient-title", "ambient-attrs"}
        assert "disabled" not in attrs
    assert "ambient-slot" not in html
    if page == "home":
        assert reverse("surf:spot_check_create", args=[spot.pk]) in html
        assert "Scans forecasts across your favorite spots" in html
    elif page == "spot_map":
        assert "data-ui-visualization" in elements.by_id("map")
        assert "North &amp; South" in html
        clear = next(
            attrs
            for tag, attrs in elements.tags
            if tag == "button" and attrs.get("aria-label") == "Clear filters"
        )
        assert clear["type"] == "button"
        assert "visibility = ''" in clear["@click"]
        assert elements.by_id("map-spot-country")[":data-active"] == "!!country"
        assert reverse("surf:spot_create") in html
    else:
        assert "Best window finder for upcoming swells" in html


@pytest.mark.parametrize("page", ["home", "spot_map", "plan"])
def test_htmx_requests_retain_existing_full_page_response(client, user, page):
    # These pages have no recommendation/planner HTMX partial endpoint yet.
    client.force_login(user)
    response = client.get(reverse(f"surf:{page}"), HTTP_HX_REQUEST="true")
    assert response.status_code == 200
    assert b"<!DOCTYPE html>" in response.content
    assert "base.html" in [template.name for template in response.templates]
