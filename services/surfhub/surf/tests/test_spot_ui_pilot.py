"""HTTP and rendered-behavior regressions for Basecoat/Cotton spot components."""

from __future__ import annotations

from html import unescape
from html.parser import HTMLParser
from typing import TYPE_CHECKING
from unittest.mock import patch

import pytest
from django.template import engines
from django.template.loader import render_to_string
from django.templatetags.static import static
from django.test import Client
from django.test.utils import override_settings
from django.urls import reverse
from django.utils.html import escape, strip_tags
from django_cotton.compiler_regex import CottonCompiler

from surf.forms import SurfSpotEditForm
from surf.models import SurfSpot

if TYPE_CHECKING:
    from users.models import CustomUser as User

pytestmark = pytest.mark.django_db


class _Elements(HTMLParser):
    """Collect rendered attributes without depending on styling or whitespace."""

    def __init__(self, html: str) -> None:
        super().__init__()
        self.tags: list[tuple[str, dict[str, str | None]]] = []
        self.forms: list[
            tuple[dict[str, str | None], list[tuple[str, dict[str, str | None]]]]
        ] = []
        self._in_form = False
        self.feed(html)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        self.tags.append((tag, attributes))
        if tag == "form":
            self.forms.append((attributes, []))
            self._in_form = True
        elif self._in_form:
            self.forms[-1][1].append((tag, attributes))

    def handle_endtag(self, tag: str) -> None:
        if tag == "form":
            self._in_form = False

    def named(self, name: str) -> list[dict[str, str | None]]:
        return [attrs for _, attrs in self.tags if attrs.get("name") == name]


@pytest.fixture
def edit_data() -> dict[str, str]:
    return {
        "name": "Updated pilot beach",
        "region": "Updated region",
        "country": "FR",
        "description": "Updated access notes",
        "break_type": "reef",
    }


@pytest.mark.parametrize("visibility", ["", "private", "public"])
def test_list_renders_only_owned_private_and_public_spots(
    client: Client, user: User, spot: SurfSpot, visibility: str
) -> None:
    other = type(user).objects.create_user(
        email="other-pilot@example.test", password=None
    )
    public = SurfSpot.objects.create(
        name="Public pilot beach",
        country="FR",
        region="Public region",
        latitude=44,
        longitude=-1,
        created_by=other,
        visibility="public",
    )
    hidden = SurfSpot.objects.create(
        name="Secret pilot beach",
        country="ES",
        region="Secret region",
        latitude=43,
        longitude=-2,
        created_by=other,
    )
    client.force_login(user)

    response = client.get(reverse("surf:spot_list"), {"visibility": visibility})

    assert response.status_code == 200
    expected = (
        [spot, public]
        if not visibility
        else ([spot] if visibility == "private" else [public])
    )
    assert {item.pk for item in response.context["spots"]} == {
        item.pk for item in expected
    }
    assert response.context["total_spots"] == 2
    assert response.context["filtered_count"] == len(expected)
    html = response.content.decode()
    links = [attrs.get("href") for tag, attrs in _Elements(html).tags if tag == "a"]
    for item in expected:
        assert item.name in html
        assert reverse("surf:spot_detail", args=[item.pk]) in links
    assert hidden.name not in html
    assert hidden.region not in html
    assert reverse("surf:spot_detail", args=[hidden.pk]) not in links


@pytest.mark.parametrize(
    ("route", "method"),
    [
        ("spot_list", "get"),
        ("spot_edit", "get"),
        ("spot_edit", "post"),
        ("spot_delete", "post"),
    ],
)
def test_spot_actions_require_login(
    client: Client, spot: SurfSpot, route: str, method: str
) -> None:
    url = reverse(f"surf:{route}", args=[] if route == "spot_list" else [spot.pk])
    with override_settings(LOGIN_URL="/accounts/login/"):
        response = getattr(client, method)(url)
    assert response.status_code == 302
    assert response.url == f"/accounts/login/?next={url}"
    assert SurfSpot.objects.filter(pk=spot.pk).exists()


def test_edit_renders_existing_values_and_read_only_coordinates(
    client: Client, user: User, spot: SurfSpot, edit_data: dict[str, str]
) -> None:
    for field, value in edit_data.items():
        setattr(spot, field, value)
    spot.save()
    client.force_login(user)

    response = client.get(reverse("surf:spot_edit", args=[spot.pk]))

    assert response.status_code == 200
    html = response.content.decode()
    elements = _Elements(html)
    for field in ("name", "region", "country"):
        assert elements.named(field)[0]["value"] == edit_data[field]
    assert edit_data["description"] in html
    assert any(
        tag == "option" and attrs.get("value") == "reef" and "selected" in attrs
        for tag, attrs in elements.tags
    )
    assert not elements.named("latitude")
    assert not elements.named("longitude")
    assert str(spot.latitude) in html
    assert str(spot.longitude) in html
    assert any(
        tag == "a" and attrs.get("href") == reverse("surf:spot_detail", args=[spot.pk])
        for tag, attrs in elements.tags
    )
    assert elements.named("csrfmiddlewaretoken")[0]["value"]


def test_edit_saves_allowed_values_but_ignores_forged_coordinates_and_ownership(
    client: Client, user: User, spot: SurfSpot, edit_data: dict[str, str]
) -> None:
    spot.refresh_from_db()
    coordinates = (spot.latitude, spot.longitude)
    other = type(user).objects.create_user(
        email="forged-owner@example.test", password=None
    )
    client.force_login(user)

    response = client.post(
        reverse("surf:spot_edit", args=[spot.pk]),
        {
            **edit_data,
            "latitude": "0",
            "longitude": "0",
            "created_by": other.pk,
            "visibility": "public",
        },
    )

    assert response.status_code == 302
    assert response.url == reverse("surf:spot_detail", args=[spot.pk])
    spot.refresh_from_db()
    for field, value in edit_data.items():
        assert str(getattr(spot, field)) == value
    assert (spot.latitude, spot.longitude) == coordinates
    assert spot.created_by_id == user.pk
    assert spot.visibility == "private"


@pytest.mark.parametrize(
    ("field", "invalid_value"),
    [("name", ""), ("region", "r" * 101), ("country", "XX"), ("break_type", "invalid")],
)
def test_edit_invalid_fields_show_errors_and_preserve_bound_values(
    client: Client,
    user: User,
    spot: SurfSpot,
    edit_data: dict[str, str],
    field: str,
    invalid_value: str,
) -> None:
    client.force_login(user)
    original_name = spot.name
    data = {**edit_data, field: invalid_value}

    response = client.post(reverse("surf:spot_edit", args=[spot.pk]), data)

    assert response.status_code == 200
    form = response.context["form"]
    assert field in form.errors
    html = response.content.decode()
    for error in form.errors[field]:
        assert escape(error) in html
    elements = _Elements(html)
    for input_name in ("name", "region", "country"):
        assert elements.named(input_name)[0].get("value", "") == data[input_name]
    assert data["description"] in html
    spot.refresh_from_db()
    assert spot.name == original_name


@pytest.mark.parametrize("action", ["spot_edit", "spot_delete"])
@pytest.mark.parametrize(
    ("visibility", "is_owner", "is_staff", "allowed"),
    [
        ("private", True, False, True),
        ("private", False, False, False),
        ("private", False, True, False),
        ("public", True, False, False),
        ("public", False, False, False),
        ("public", False, True, True),
    ],
)
def test_edit_and_delete_enforce_permissions_with_valid_csrf(
    user: User,
    spot: SurfSpot,
    edit_data: dict[str, str],
    action: str,
    visibility: str,
    is_owner: bool,
    is_staff: bool,
    allowed: bool,
) -> None:
    spot.visibility = visibility
    spot.save()
    original_name = spot.name
    actor = (
        user
        if is_owner
        else type(user).objects.create_user(
            email="actor-pilot@example.test", password=None, is_staff=is_staff
        )
    )
    client = Client(enforce_csrf_checks=True)
    client.force_login(actor)
    page = client.get(reverse("surf:spot_list"))
    assert page.status_code == 200
    token = _Elements(page.content.decode()).named("csrfmiddlewaretoken")[0]["value"]
    url = reverse(f"surf:{action}", args=[spot.pk])

    if action == "spot_edit":
        page = client.get(url)
        assert page.status_code == (200 if allowed else 302)
        if not allowed:
            assert page.url == reverse("surf:spot_detail", args=[spot.pk])

    response = client.post(url, {**edit_data, "csrfmiddlewaretoken": token})

    assert response.status_code == 302
    if action == "spot_delete" and allowed:
        assert response.url == reverse("surf:spot_list")
        assert not SurfSpot.objects.filter(pk=spot.pk).exists()
    else:
        assert response.url == reverse("surf:spot_detail", args=[spot.pk])
        spot.refresh_from_db()
        assert spot.name == (edit_data["name"] if allowed else original_name)
    if not allowed:
        messages = [str(message) for message in response.wsgi_request._messages]
        assert any("permission" in message for message in messages)


def test_delete_requires_post_and_csrf(user: User, spot: SurfSpot) -> None:
    client = Client(enforce_csrf_checks=True)
    client.force_login(user)
    url = reverse("surf:spot_delete", args=[spot.pk])

    assert client.get(url).status_code == 405
    assert client.post(url).status_code == 403
    assert client.post(url, {"csrfmiddlewaretoken": "invalid"}).status_code == 403
    assert SurfSpot.objects.filter(pk=spot.pk).exists()


@pytest.fixture
def hostile_context() -> dict[str, object]:
    return {
        "title": "ambient-title",
        "icon": "trash",
        "label": "ambient-label",
        "slot": "ambient-slot",
        "tag": "a",
        "type": "reset",
        "href": "/ambient-target/",
        "variant": "destructive",
        "class": "ambient-class",
        "disabled": True,
        "attrs": {"disabled": True, "title": "ambient-attrs"},
        "alpine_click": "ambientAction()",
    }


def _render_cotton(source: str, context: dict[str, object]) -> str:
    # Use the same compiler as Cotton's filesystem loader for inline test callers.
    compiled = CottonCompiler().process(source)
    return engines["django"].from_string(compiled).render(context)


@pytest.mark.parametrize(
    ("source", "tag", "expected"),
    [
        (
            "<c-spot-ui.button only>Clear filters</c-spot-ui.button>",
            "button",
            {"type": "button", "data-variant": "primary"},
        ),
        (
            '<c-spot-ui.button only type="submit" variant="destructive">'
            "Clear filters</c-spot-ui.button>",
            "button",
            {"type": "submit", "data-variant": "destructive"},
        ),
        (
            '<c-spot-ui.link only :href="destination">Clear filters</c-spot-ui.link>',
            "a",
            {"href": "/spots/?country=PT&region=North", "data-variant": "outline"},
        ),
    ],
)
def test_cotton_controls_ignore_hostile_parent_context(
    hostile_context: dict[str, object],
    source: str,
    tag: str,
    expected: dict[str, str],
) -> None:
    html = _render_cotton(
        source,
        {**hostile_context, "destination": "/spots/?country=PT&region=North"},
    )

    elements = _Elements(html)
    assert len(elements.tags) == 1
    actual_tag, attrs = elements.tags[0]
    assert actual_tag == tag
    assert strip_tags(html).strip() == "Clear filters"
    for key, value in expected.items():
        assert attrs[key] == value
    assert attrs["class"].strip() == "btn"
    for key in ("title", "disabled", "icon", "label", "@click", "alpine_click"):
        assert key not in attrs
    assert "href" not in attrs if tag == "button" else "type" not in attrs
    assert "ambient" not in html


def test_cotton_button_forwards_explicit_alpine_htmx_and_accessibility_attributes(
    hostile_context: dict[str, object],
) -> None:
    html = _render_cotton(
        '<c-spot-ui.button only class="explicit-class" title="Explicit title" '
        'aria-label="Clear filters" ::aria-expanded="expanded" '
        'x-show="hasFilters" x-cloak @click="resetFilters()" '
        'hx-post="/spots/7/favorite/" hx-target="#result" hx-swap="outerHTML">'
        "<span>Clear filters</span></c-spot-ui.button>",
        hostile_context,
    )

    attrs = _Elements(html).tags[0][1]
    assert attrs["type"] == "button"
    assert attrs["class"].split() == ["btn", "explicit-class"]
    assert attrs["title"] == "Explicit title"
    assert attrs["aria-label"] == "Clear filters"
    assert attrs[":aria-expanded"] == "expanded"
    assert attrs["x-show"] == "hasFilters"
    assert "x-cloak" in attrs
    assert attrs["@click"] == "resetFilters()"
    assert attrs["hx-post"] == "/spots/7/favorite/"
    assert attrs["hx-target"] == "#result"
    assert attrs["hx-swap"] == "outerHTML"
    assert "disabled" not in attrs
    assert strip_tags(html).strip() == "Clear filters"
    assert "ambient" not in html


def test_cotton_button_keeps_explicit_disabled_attribute(
    hostile_context: dict[str, object],
) -> None:
    html = _render_cotton(
        "<c-spot-ui.button only disabled>Saving</c-spot-ui.button>",
        hostile_context,
    )
    assert "disabled" in _Elements(html).tags[0][1]
    assert strip_tags(html).strip() == "Saving"


def test_cotton_card_keeps_caller_slot_and_nested_link_context(
    hostile_context: dict[str, object],
) -> None:
    html = _render_cotton(
        '<c-spot-ui.card only aria-label="Spot collection">'
        '<h2>{{ heading }}</h2><c-spot-ui.link only :href="destination" '
        'variant="primary" @click="visit()"><c-spot-ui.icon only name="plus" />'
        "{{ visible_label }}</c-spot-ui.link></c-spot-ui.card>",
        {
            **hostile_context,
            "heading": "My collection",
            "destination": "/spots/create/",
            "visible_label": "Add spot",
        },
    )

    tags = _Elements(html).tags
    assert tags[0][0] == "section"
    assert tags[0][1]["class"].split() == ["card"]
    assert tags[0][1]["aria-label"] == "Spot collection"
    links = [attrs for tag, attrs in tags if tag == "a"]
    assert len(links) == 1
    assert links[0]["href"] == "/spots/create/"
    assert links[0]["data-variant"] == "primary"
    assert links[0]["@click"] == "visit()"
    assert "title" not in links[0]
    assert "disabled" not in links[0]
    assert len([tag for tag, _ in tags if tag == "svg"]) == 1
    assert "My collection" in strip_tags(html)
    assert "Add spot" in strip_tags(html)
    assert "ambient" not in html


@pytest.mark.parametrize("is_favorite", [False, True])
def test_cotton_favorite_uses_explicit_spot_and_state(
    spot: SurfSpot, hostile_context: dict[str, object], is_favorite: bool
) -> None:
    html = _render_cotton(
        '<c-spot-ui.favorite only :spot="chosen_spot" :is-favorite="chosen_state" />',
        {
            **hostile_context,
            "spot": SurfSpot(id=99999),
            "is_favorite": not is_favorite,
            "chosen_spot": spot,
            "chosen_state": is_favorite,
        },
    )

    buttons = [attrs for tag, attrs in _Elements(html).tags if tag == "button"]
    assert len(buttons) == 1
    assert buttons[0]["id"] == f"fav-star-{spot.pk}"
    assert buttons[0]["hx-post"] == reverse("surf:spot_favorite_toggle", args=[spot.pk])
    assert buttons[0]["hx-target"] == f"#fav-star-{spot.pk}"
    assert buttons[0]["hx-swap"] == "outerHTML"
    assert buttons[0]["title"] == (
        "Remove from favorites" if is_favorite else "Add to favorites"
    )
    assert unescape(strip_tags(html)).strip() == ("★" if is_favorite else "☆")
    assert "disabled" not in buttons[0]
    assert "ambient" not in html


def test_list_cotton_callers_keep_labels_and_targets_with_hostile_context(
    spot: SurfSpot, hostile_context: dict[str, object]
) -> None:
    html = render_to_string(
        "surf/spot_list.html",
        {
            **hostile_context,
            "spots": [spot],
            "all_regions": ["North"],
            "all_countries": ["PT"],
            "filtered_count": 1,
            "total_spots": 1,
        },
    )

    tags = _Elements(html).tags
    add_links = [
        attrs
        for tag, attrs in tags
        if tag == "a" and attrs.get("href") == reverse("surf:spot_create")
    ]
    assert len(add_links) == 1
    assert add_links[0]["title"] == "Add spot"
    assert add_links[0]["aria-label"] == "Add spot"
    resets = [attrs for tag, attrs in tags if attrs.get("@click") == "resetFilters()"]
    assert len(resets) == 3
    assert all(
        attrs["type"] == "button" and "disabled" not in attrs for attrs in resets
    )
    assert "Clear filters" in strip_tags(html)
    assert "Show all" in strip_tags(html)
    assert spot.name in strip_tags(html)
    assert "ambient" not in html


def test_list_keeps_compact_toolbar_without_added_headings(
    client: Client, user: User, spot: SurfSpot
) -> None:
    client.force_login(user)
    response = client.get(reverse("surf:spot_list"))
    html = response.content.decode()
    tags = _Elements(html).tags
    assert not any(tag == "h1" for tag, _ in tags)
    assert "Your surf atlas" not in html
    assert "Find your next session" not in html
    assert "Spot collection" not in html
    assert sum(attrs.get("x-text") == "visibleCount" for _, attrs in tags) == 1
    toolbar = next(i for i, (_, a) in enumerate(tags) if a.get("role") == "search")
    collection = next(
        i for i, (_, a) in enumerate(tags) if a.get("aria-label") == "Surf spots"
    )
    for label in ("Add spot", "Clear filters"):
        controls = [
            (i, a) for i, (_, a) in enumerate(tags) if a.get("aria-label") == label
        ]
        assert len(controls) == 1
        index, control = controls[0]
        assert toolbar < index < collection
        assert "spot-ui-icon-button" in control["class"].split()


def test_edit_has_no_added_page_intro(
    client: Client, user: User, spot: SurfSpot
) -> None:
    client.force_login(user)
    response = client.get(reverse("surf:spot_edit", args=[spot.pk]))
    html = response.content.decode()
    assert not any(tag == "h1" for tag, _ in _Elements(html).tags)
    assert "Spot details" not in html
    assert "Keep the details of this surf spot up to date" not in html


def test_pilot_stylesheet_is_loaded_on_list_but_not_adjacent_map(
    client: Client, user: User
) -> None:
    client.force_login(user)
    for route, expected in (("spot_list", True), ("spot_map", False)):
        response = client.get(reverse(f"surf:{route}"))
        assert response.status_code == 200
        stylesheets = [
            attrs.get("href")
            for tag, attrs in _Elements(response.content.decode()).tags
            if tag == "link" and attrs.get("rel") == "stylesheet"
        ]
        assert (static("css/dist/spot-ui.css") in stylesheets) is expected


def test_delete_dialog_uses_explicit_context_and_separate_cancel_post_forms(
    hostile_context: dict[str, object],
) -> None:
    token = "a" * 64  # Synthetic token for isolated component rendering only.
    html = _render_cotton(
        '<c-spot-ui.delete-dialog only :spot-name="chosen_name" '
        ':delete-url="chosen_url" :csrf-token="chosen_token" />',
        {
            **hostile_context,
            "spot_name": "ambient-spot",
            "delete_url": "/ambient-delete/",
            "csrf_token": "ambient-token",
            "chosen_name": '<script>alert("spot")</script>',
            "chosen_url": "/spots/7/delete/",
            "chosen_token": token,
        },
    )

    elements = _Elements(html)
    dialogs = [attrs for tag, attrs in elements.tags if tag == "dialog"]
    assert len(dialogs) == 1
    dialog = dialogs[0]
    ids = {attrs.get("id") for _, attrs in elements.tags}
    assert dialog["aria-labelledby"] in ids
    assert dialog["aria-describedby"] in ids
    assert "open" not in dialog
    triggers = [
        attrs
        for tag, attrs in elements.tags
        if tag == "button" and attrs.get("aria-controls") == dialog["id"]
    ]
    assert len(triggers) == 1
    assert triggers[0]["type"] == "button"
    assert triggers[0]["aria-haspopup"] == "dialog"
    assert triggers[0]["aria-label"] == "Delete spot"
    assert triggers[0]["title"] == "Delete spot"
    assert len(elements.forms) == 2
    cancel, delete = elements.forms
    assert cancel[0]["method"] == "dialog"
    assert "action" not in cancel[0]
    assert any(
        tag == "button" and attrs.get("type") == "submit" and "autofocus" in attrs
        for tag, attrs in cancel[1]
    )
    assert delete[0] == {"method": "post", "action": "/spots/7/delete/"}
    assert any(
        tag == "input"
        and attrs.get("name") == "csrfmiddlewaretoken"
        and attrs.get("value") == token
        for tag, attrs in delete[1]
    )
    assert any(
        tag == "button" and attrs.get("type") == "submit" for tag, attrs in delete[1]
    )
    assert escape('<script>alert("spot")</script>') in html
    assert "script" not in [tag for tag, _ in elements.tags]
    assert "ambient" not in html


@pytest.mark.parametrize(
    ("visibility", "is_owner", "is_staff", "editable"),
    [
        ("private", True, False, True),
        ("public", True, False, False),
        ("public", False, False, False),
        ("public", False, True, True),
    ],
)
def test_detail_management_controls_match_server_permissions(
    client: Client,
    user: User,
    spot: SurfSpot,
    visibility: str,
    is_owner: bool,
    is_staff: bool,
    editable: bool,
) -> None:
    spot.visibility = visibility
    spot.save()
    actor = (
        user
        if is_owner
        else type(user).objects.create_user(
            email="detail-pilot@example.test", password=None, is_staff=is_staff
        )
    )
    client.force_login(actor)
    # Keep real forecast/database rendering; do not dispatch live-provider work.
    with patch("surf.services.forecast.fetch_forecast_for_spot.delay"):
        response = client.get(reverse("surf:spot_detail", args=[spot.pk]))

    assert response.status_code == 200
    html = response.content.decode()
    assert "spot-ui-eyebrow" not in html
    elements = _Elements(html)
    links = {attrs.get("href") for tag, attrs in elements.tags if tag == "a"}
    description = next(
        i
        for i, (_, attrs) in enumerate(elements.tags)
        if attrs.get("class") == "spot-ui-description"
    )
    for route in ("spot_check_create", "session_create"):
        action = next(
            i
            for i, (_, attrs) in enumerate(elements.tags)
            if attrs.get("href") == reverse(f"surf:{route}", args=[spot.pk])
        )
        assert action < description
    if editable:
        edit_link = next(
            attrs
            for _, attrs in elements.tags
            if attrs.get("aria-label") == "Edit spot"
        )
        assert "spot-ui-icon-button" in edit_link["class"].split()
    assert (reverse("surf:spot_edit", args=[spot.pk]) in links) is editable
    assert bool([tag for tag, _ in elements.tags if tag == "dialog"]) is editable
    delete_forms = [
        attrs
        for attrs, _ in elements.forms
        if attrs.get("action") == reverse("surf:spot_delete", args=[spot.pk])
    ]
    assert bool(delete_forms) is editable
    for route in ("spot_check_create", "session_create"):
        assert reverse(f"surf:{route}", args=[spot.pk]) in links
    for section, route in (("insights", "spot_tab_insights"), ("log", "spot_tab_log")):
        tabs = [
            attrs
            for tag, attrs in elements.tags
            if tag == "button"
            and attrs.get("aria-controls") == f"{section}-tab-content"
        ]
        assert len(tabs) == 1
        assert tabs[0]["type"] == "button"
        assert reverse(f"surf:{route}", args=[spot.pk]) in tabs[0]["@click"]
        assert tabs[0][":aria-pressed"] == f"activeTab === '{section}'"


def test_detail_delete_form_submits_its_rendered_csrf_token(
    user: User,
    spot: SurfSpot,
) -> None:
    client = Client(enforce_csrf_checks=True)
    client.force_login(user)
    with patch("surf.services.forecast.fetch_forecast_for_spot.delay"):
        page = client.get(reverse("surf:spot_detail", args=[spot.pk]))
    assert page.status_code == 200
    forms = [
        (attrs, children)
        for attrs, children in _Elements(page.content.decode()).forms
        if attrs.get("action") == reverse("surf:spot_delete", args=[spot.pk])
    ]
    assert len(forms) == 1
    attrs, children = forms[0]
    assert attrs["method"] == "post"
    tokens = [
        child["value"]
        for tag, child in children
        if tag == "input" and child.get("name") == "csrfmiddlewaretoken"
    ]
    assert len(tokens) == 1
    assert tokens[0]

    response = client.post(attrs["action"], {"csrfmiddlewaretoken": tokens[0]})

    assert response.status_code == 302
    assert response.url == reverse("surf:spot_list")
    assert not SurfSpot.objects.filter(pk=spot.pk).exists()


def test_edit_form_labels_errors_help_and_csrf_survive_isolated_card(
    client: Client,
    user: User,
    spot: SurfSpot,
    edit_data: dict[str, str],
) -> None:
    client.force_login(user)
    response = client.post(
        reverse("surf:spot_edit", args=[spot.pk]),
        {**edit_data, "name": "", "country": "XX"},
    )
    assert response.status_code == 200
    elements = _Elements(response.content.decode())
    form = response.context["form"]
    labels = {attrs.get("for"): attrs for tag, attrs in elements.tags if tag == "label"}
    for field in form:
        target = "search-country" if field.name == "country" else field.id_for_label
        assert target in labels
        assert any(attrs.get("id") == target for _, attrs in elements.tags)
    assert elements.named("name")[0]["aria-invalid"] == "true"
    assert "id_name_error" in elements.named("name")[0]["aria-describedby"].split()
    assert any(
        attrs.get("id") == "id_country_error" and attrs.get("role") == "alert"
        for _, attrs in elements.tags
    )
    assert escape(form["region"].help_text) in response.content.decode()
    edit_forms = [
        (attrs, children)
        for attrs, children in elements.forms
        if "spot-ui-edit-form" in attrs.get("class", "").split()
    ]
    assert len(edit_forms) == 1
    assert edit_forms[0][0]["method"] == "post"
    assert any(
        attrs.get("name") == "csrfmiddlewaretoken" and attrs.get("value")
        for _, attrs in edit_forms[0][1]
    )
    submits = [
        attrs
        for tag, attrs in edit_forms[0][1]
        if tag == "button" and attrs.get("type") == "submit"
    ]
    assert len(submits) == 1
    assert "disabled" not in submits[0]


def test_edit_displays_non_field_errors_and_escapes_submitted_values(
    spot: SurfSpot,
    edit_data: dict[str, str],
) -> None:
    data = {**edit_data, "name": '<script>alert("name")</script>'}
    form = SurfSpotEditForm(data, instance=spot)
    assert form.is_valid()
    form.add_error(None, "Synthetic non-field validation error")

    html = render_to_string(
        "surf/spot_edit.html", {"form": form, "spot": spot, "csrf_token": "a" * 64}
    )

    assert "Synthetic non-field validation error" in strip_tags(html)
    assert escape(data["name"]) in html
    assert _Elements(html).named("name")[0]["value"] == data["name"]
