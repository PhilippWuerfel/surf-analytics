"""HTTP and rendered-behavior regressions for Basecoat/Cotton spot components."""

from __future__ import annotations

from html import unescape
from html.parser import HTMLParser
from typing import TYPE_CHECKING
from unittest.mock import patch

import pytest
from django import forms
from django.core.files.uploadedfile import SimpleUploadedFile
from django.template import engines
from django.template.loader import render_to_string
from django.templatetags.static import static
from django.test import Client
from django.test.utils import override_settings
from django.urls import reverse
from django.utils.html import escape, strip_tags
from django_cotton.compiler_regex import CottonCompiler

from surf.forms import CSVUploadForm, SurfSessionForm, SurfSpotEditForm
from surf.models import SurfSpot, UserSurfSpotPreferences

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
        "name": "Updated component beach",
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
        email="other-component@example.test", password=None
    )
    public = SurfSpot.objects.create(
        name="Public component beach",
        country="FR",
        region="Public region",
        latitude=44,
        longitude=-1,
        created_by=other,
        visibility="public",
    )
    hidden = SurfSpot.objects.create(
        name="Secret component beach",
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
            email="actor-component@example.test", password=None, is_staff=is_staff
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
            "<c-ui.button only>Clear filters</c-ui.button>",
            "button",
            {"type": "button", "data-variant": "primary"},
        ),
        (
            '<c-ui.button only type="submit" variant="destructive">'
            "Clear filters</c-ui.button>",
            "button",
            {"type": "submit", "data-variant": "destructive"},
        ),
        (
            '<c-ui.link only :href="destination">Clear filters</c-ui.link>',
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
    assert attrs["class"].split() == ["ui", "btn"]
    for key in ("title", "disabled", "icon", "label", "@click", "alpine_click"):
        assert key not in attrs
    assert "href" not in attrs if tag == "button" else "type" not in attrs
    assert "ambient" not in html


def test_cotton_button_forwards_explicit_alpine_htmx_and_accessibility_attributes(
    hostile_context: dict[str, object],
) -> None:
    html = _render_cotton(
        '<c-ui.button only class="explicit-class" title="Explicit title" '
        'aria-label="Clear filters" ::aria-expanded="expanded" '
        'x-show="hasFilters" x-cloak @click="resetFilters()" '
        'hx-post="/spots/7/favorite/" hx-target="#result" hx-swap="outerHTML">'
        "<span>Clear filters</span></c-ui.button>",
        hostile_context,
    )

    attrs = _Elements(html).tags[0][1]
    assert attrs["type"] == "button"
    assert attrs["class"].split() == ["ui", "btn", "explicit-class"]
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
        "<c-ui.button only disabled>Saving</c-ui.button>",
        hostile_context,
    )
    assert "disabled" in _Elements(html).tags[0][1]
    assert strip_tags(html).strip() == "Saving"


def test_cotton_card_keeps_caller_slot_and_nested_link_context(
    hostile_context: dict[str, object],
) -> None:
    html = _render_cotton(
        '<c-ui.card only aria-label="Spot collection">'
        '<h2>{{ heading }}</h2><c-ui.link only :href="destination" '
        'variant="primary" @click="visit()"><c-ui.icon only name="plus" />'
        "{{ visible_label }}</c-ui.link></c-ui.card>",
        {
            **hostile_context,
            "heading": "My collection",
            "destination": "/spots/create/",
            "visible_label": "Add spot",
        },
    )

    tags = _Elements(html).tags
    assert tags[0][0] == "section"
    assert tags[0][1]["class"].split() == ["ui", "card"]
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
        '<c-ui.favorite only :spot="chosen_spot" :is-favorite="chosen_state" />',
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
    star = next(attrs for tag, attrs in _Elements(html).tags if tag == "span")
    assert star["class"] == (
        "text-yellow-500" if is_favorite else "text-gray-300 hover:text-yellow-400"
    )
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
        assert "ui-icon-button" in control["class"].split()


def test_edit_has_no_added_page_intro(
    client: Client, user: User, spot: SurfSpot
) -> None:
    client.force_login(user)
    response = client.get(reverse("surf:spot_edit", args=[spot.pk]))
    html = response.content.decode()
    assert not any(tag == "h1" for tag, _ in _Elements(html).tags)
    assert "Spot details" not in html
    assert "Keep the details of this surf spot up to date" not in html


def test_shared_stylesheet_is_loaded_once_on_list_and_map(
    client: Client, user: User
) -> None:
    client.force_login(user)
    for route in ("spot_list", "spot_map"):
        response = client.get(reverse(f"surf:{route}"))
        assert response.status_code == 200
        stylesheets = [
            attrs.get("href")
            for tag, attrs in _Elements(response.content.decode()).tags
            if tag == "link" and attrs.get("rel") == "stylesheet"
        ]
        assert stylesheets.count(static("css/dist/styles.css")) == 1
        assert [url for url in stylesheets if "/css/dist/" in url] == [
            static("css/dist/styles.css")
        ]


def test_delete_dialog_uses_explicit_context_and_separate_cancel_post_forms(
    hostile_context: dict[str, object],
) -> None:
    token = "a" * 64  # Synthetic token for isolated component rendering only.
    html = _render_cotton(
        '<c-ui.delete-dialog only dialog-id="delete-session" :title="chosen_title" '
        ':description="chosen_description" trigger-label="Delete session" '
        'confirm-label="Delete session" '
        ':delete-url="chosen_url" :csrf-token="chosen_token" />',
        {
            **hostile_context,
            "description": "ambient-description",
            "dialog_id": "ambient-id",
            "trigger_label": "ambient-trigger",
            "confirm_label": "ambient-confirm",
            "delete_url": "/ambient-delete/",
            "csrf_token": "ambient-token",
            "chosen_title": '<script>alert("session")</script>',
            "chosen_description": "Remove only this session? <img src=x>",
            "chosen_url": "/sessions/7/delete/",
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
    assert triggers[0]["aria-label"] == "Delete session"
    assert triggers[0]["title"] == "Delete session"
    assert dialog["id"] == "delete-session"
    assert dialog["@click"] == "if ($event.target === $el) $el.close()"
    assert dialog["@close"] == "if (opener) opener.focus()"
    assert "showModal()" in triggers[0]["@click"]
    assert len(elements.forms) == 2
    cancel, delete = elements.forms
    assert cancel[0]["method"] == "dialog"
    assert "action" not in cancel[0]
    assert any(
        tag == "button" and attrs.get("type") == "submit" and "autofocus" in attrs
        for tag, attrs in cancel[1]
    )
    assert delete[0] == {"method": "post", "action": "/sessions/7/delete/"}
    assert any(
        tag == "input"
        and attrs.get("name") == "csrfmiddlewaretoken"
        and attrs.get("value") == token
        for tag, attrs in delete[1]
    )
    assert any(
        tag == "button" and attrs.get("type") == "submit" for tag, attrs in delete[1]
    )
    assert "Delete session" in strip_tags(html)
    assert "Delete spot" not in html
    assert escape('<script>alert("session")</script>') in html
    assert escape("Remove only this session? <img src=x>") in html
    assert "script" not in [tag for tag, _ in elements.tags]
    assert "img" not in [tag for tag, _ in elements.tags]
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
            email="detail-component@example.test", password=None, is_staff=is_staff
        )
    )
    client.force_login(actor)
    # Keep real forecast/database rendering; do not dispatch live-provider work.
    with patch("surf.services.forecast.fetch_forecast_for_spot.delay"):
        response = client.get(reverse("surf:spot_detail", args=[spot.pk]))

    assert response.status_code == 200
    html = response.content.decode()
    assert "spot-page-eyebrow" not in html
    elements = _Elements(html)
    links = {attrs.get("href") for tag, attrs in elements.tags if tag == "a"}
    description = next(
        i
        for i, (_, attrs) in enumerate(elements.tags)
        if attrs.get("class") == "spot-page-description"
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
        assert "ui-icon-button" in edit_link["class"].split()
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
        if "spot-page-edit-form" in attrs.get("class", "").split()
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


@pytest.mark.parametrize(
    "field_name",
    ["title", "datetime", "total_waves", "wave_size", "comment", "favorite"],
)
def test_field_preserves_bound_session_widgets_and_explicit_wrapper_attributes(
    hostile_context: dict[str, object], field_name: str
) -> None:
    form = SurfSessionForm(
        {
            "title": '<script>alert("title")</script>',
            "datetime": "2026-10-03T10:15",
            "total_waves": "12",
            "wave_size": "invalid-choice",
            "comment": "Session notes",
            "favorite": "on",
        }
    )
    form.fields[field_name].help_text = "Explicit help"
    field = form[field_name]
    html = _render_cotton(
        '<c-ui.field only :field="chosen_field" class="explicit-field" '
        'x-show="visible" hx-target="#errors" />',
        {**hostile_context, "field": form["title"], "chosen_field": field},
    )
    elements = _Elements(html)
    wrapper = elements.tags[0][1]
    assert "explicit-field" in wrapper["class"].split()
    assert wrapper["x-show"] == "visible"
    assert wrapper["hx-target"] == "#errors"
    # Compare to Django's actual widget, not a reconstructed approximation.
    assert str(field) in html
    assert any(
        tag == "label" and attrs.get("for") == field.id_for_label
        for tag, attrs in elements.tags
    )
    assert any(
        attrs.get("id") == f"{field.auto_id}_helptext" for _, attrs in elements.tags
    )
    assert "Explicit help" in html
    if field_name == "favorite":
        assert "checked" in elements.named(field_name)[0]
        assert html.index('name="favorite"') < html.index("<label")
    for error in field.errors:
        assert escape(error) in html
        assert elements.named(field_name)[0]["aria-invalid"] == "true"
        assert (
            f"{field.auto_id}_error"
            in elements.named(field_name)[0]["aria-describedby"]
        )
    assert "ambient" not in html


def test_file_field_keeps_django_upload_attributes_and_errors(
    hostile_context: dict[str, object],
) -> None:
    form = CSVUploadForm({"csv_type": "activities"})
    html = _render_cotton(
        '<c-ui.field only :field="chosen_field" />',
        {**hostile_context, "chosen_field": form["csv_file"]},
    )
    field = _Elements(html).named("csv_file")[0]
    assert field["type"] == "file"
    assert field["accept"] == ".csv"
    assert "required" in field
    assert "value" not in field
    assert field["aria-invalid"] == "true"
    assert set(field["aria-describedby"].split()) == {
        "id_csv_file_helptext",
        "id_csv_file_error",
    }
    assert "Select your Garmin CSV file" in html
    for error in form["csv_file"].errors:
        assert escape(error) in html
    assert "ambient" not in html


def test_checkbox_field_shows_required_error_and_help(
    hostile_context: dict[str, object],
) -> None:
    class ConfirmationForm(forms.Form):
        confirmed = forms.BooleanField(help_text="Confirm the choice")

    form = ConfirmationForm({})
    html = _render_cotton(
        '<c-ui.field only :field="chosen_field" />',
        {**hostile_context, "chosen_field": form["confirmed"]},
    )
    checkbox = _Elements(html).named("confirmed")[0]
    assert "checked" not in checkbox
    assert checkbox["aria-invalid"] == "true"
    assert set(checkbox["aria-describedby"].split()) == {
        "id_confirmed_helptext",
        "id_confirmed_error",
    }
    assert "Confirm the choice" in html
    assert "This field is required." in html
    assert "ambient" not in html


def test_hidden_field_renders_only_django_widget(
    hostile_context: dict[str, object],
) -> None:
    class HiddenForm(forms.Form):
        target = forms.CharField(widget=forms.HiddenInput)

    field = HiddenForm({"target": "chosen-target"})["target"]
    html = _render_cotton(
        '<c-ui.field only :field="chosen_field" />',
        {**hostile_context, "chosen_field": field},
    )
    assert html.strip() == str(field)


@pytest.mark.parametrize("component", ["badge", "empty", "icon"])
def test_small_components_isolate_context_and_forward_attributes(
    hostile_context: dict[str, object], component: str
) -> None:
    html = _render_cotton(
        f'<c-ui.{component} only class="explicit-class" data-test="chosen" '
        'x-show="visible" />',
        hostile_context,
    )
    root = _Elements(html).tags[0][1]
    assert "explicit-class" in root["class"].split()
    assert root["data-test"] == "chosen"
    assert root["x-show"] == "visible"
    assert "ambient" not in html


def test_multiple_delete_dialogs_keep_unique_labels_targets_and_tokens(
    hostile_context: dict[str, object],
) -> None:
    html = _render_cotton(
        "{% for item in items %}<c-ui.delete-dialog only "
        'dialog-id="delete-{{ item }}" title="Delete {{ item }}?" '
        'description="This cannot be undone." '
        'delete-url="/{{ item }}/delete/" :csrf-token="token" />{% endfor %}',
        {**hostile_context, "items": ["session", "check"], "token": "b" * 64},
    )
    elements = _Elements(html)
    ids = [attrs["id"] for _, attrs in elements.tags if "id" in attrs]
    assert len(ids) == len(set(ids)) == 6
    for item in ("session", "check"):
        assert f"Delete {item}?" in html
        assert any(
            tag == "button" and attrs.get("aria-controls") == f"delete-{item}"
            for tag, attrs in elements.tags
        )
        assert any(
            attrs.get("method") == "post" and attrs.get("action") == f"/{item}/delete/"
            for attrs, _ in elements.forms
        )
    assert [attrs["value"] for attrs in elements.named("csrfmiddlewaretoken")] == [
        "b" * 64,
        "b" * 64,
    ]
    assert "ambient" not in html


def test_country_field_keeps_bound_widget_in_hostile_context(
    hostile_context: dict[str, object],
) -> None:
    form = SurfSpotEditForm({"country": "XX"})
    html = _render_cotton(
        '<c-ui.field only :field="chosen_field" :country-search="True" />',
        {**hostile_context, "chosen_field": form["country"]},
    )
    elements = _Elements(html)
    assert elements.named("country")[0]["type"] == "hidden"
    assert elements.named("country")[0]["value"] == "XX"
    assert any(
        tag == "label" and attrs.get("for") == "search-country"
        for tag, attrs in elements.tags
    )
    assert any(
        attrs.get("id") == "search-country" and attrs.get("onkeyup")
        for _, attrs in elements.tags
    )
    assert elements.tags[0][1]["aria-describedby"] == "id_country_error"
    for error in form["country"].errors:
        assert escape(error) in html
    assert "ambient" not in html


@pytest.mark.parametrize("component", ["alert", "control", "spinner", "hint"])
def test_spot_support_components_isolate_context_and_attributes(
    hostile_context: dict[str, object], component: str
) -> None:
    html = _render_cotton(
        f'<c-ui.{component} only class="chosen" data-test="explicit" '
        'text="Explicit help" label="Loading chosen data">Slot content</c-ui.'
        f"{component}>",
        hostile_context,
    )
    root = _Elements(html).tags[0][1]
    assert "chosen" in root["class"].split()
    assert root["data-test"] == "explicit"
    assert "ambient" not in html
    if component == "hint":
        assert 'role="tooltip"' in html
        assert ':aria-expanded="open"' in html
        assert "Explicit help" in html
    elif component == "spinner":
        assert root["role"] == "status"
        assert "Loading chosen data" in html
    else:
        assert "Slot content" in html


@pytest.mark.parametrize(
    "route",
    [
        "spot_create",
        "spot_csv_upload",
        "spot_tab_insights",
        "spot_tab_log",
        "spot_preferences_partial",
        "spot_preferences_save",
        "spot_notes_save",
    ],
)
def test_remaining_spot_surfaces_require_authentication(
    client: Client, spot: SurfSpot, route: str
) -> None:
    url = reverse(f"surf:{route}", args=[] if route == "spot_create" else [spot.pk])
    with override_settings(LOGIN_URL="/accounts/login/"):
        response = client.get(url)
    assert response.status_code == 302
    assert response.url == f"/accounts/login/?next={url}"


@pytest.mark.parametrize("staff", [False, True])
def test_upload_keeps_private_visibility_boundary(
    client: Client, user: User, spot: SurfSpot, staff: bool
) -> None:
    other = type(user).objects.create_user(
        email="other-surface@example.test", password=None, is_staff=staff
    )
    client.force_login(other)
    response = client.get(reverse("surf:spot_csv_upload", args=[spot.pk]))
    assert response.status_code == 302
    assert response.url == reverse("surf:spot_list")
    assert not UserSurfSpotPreferences.objects.filter(user=other, spot=spot).exists()


def test_create_retains_field_order_widgets_bound_errors_and_csrf(
    client: Client, user: User
) -> None:
    client.force_login(user)
    response = client.post(
        reverse("surf:spot_create"),
        {
            "name": " ",
            "region": "Kept region",
            "country": "FR",
            "latitude": "not-a-latitude",
            "longitude": "-1.25",
            "break_type": "beach",
        },
    )
    assert response.status_code == 200
    html = response.content.decode()
    elements = _Elements(html)
    fields = [
        attrs.get("name")
        for _, attrs in elements.tags
        if attrs.get("name") in response.context["form"].fields
    ]
    assert fields == [
        "name",
        "region",
        "country",
        "latitude",
        "longitude",
        "description",
        "break_type",
    ]
    assert elements.named("latitude")[0]["aria-invalid"] == "true"
    assert elements.named("longitude")[0]["value"] == "-1.25"
    assert elements.named("country")[0]["value"] == "FR"
    assert elements.named("csrfmiddlewaretoken")[0]["value"]
    assert 'for="search-country"' in html
    assert "data-ui-visualization" in html
    assert "Decimal degrees (e.g., 43.123456)" in html


def test_upload_keeps_multipart_radio_checkbox_file_and_validation_feedback(
    client: Client, user: User, spot: SurfSpot
) -> None:
    client.force_login(user)
    response = client.post(
        reverse("surf:spot_csv_upload", args=[spot.pk]),
        {
            "csv_type": "activities",
            "update_existing_sessions": "on",
            "csv_file": SimpleUploadedFile("empty.csv", b"", content_type="text/csv"),
        },
    )
    assert response.status_code == 200
    html = response.content.decode()
    elements = _Elements(html)
    assert any(
        attrs.get("enctype") == "multipart/form-data" for attrs, _ in elements.forms
    )
    assert elements.named("csv_type")[0]["type"] == "radio"
    assert "checked" in elements.named("csv_type")[0]
    assert "checked" in elements.named("update_existing_sessions")[0]
    assert elements.named("csv_file")[0]["accept"] == ".csv"
    assert elements.named("csv_file")[0]["aria-invalid"] == "true"
    for error in response.context["form"]["csv_file"].errors:
        assert escape(error) in html
    assert elements.named("csrfmiddlewaretoken")[0]["value"]
    assert '@drop.prevent="handleDrop($event)"' in html
    for target in elements.named("csv_file")[0]["aria-describedby"].split():
        assert sum(attrs.get("id") == target for _, attrs in elements.tags) == 1


def test_insights_notes_have_one_swap_root_and_save_escaped_user_scoped_text(
    user: User, spot: SurfSpot
) -> None:
    client = Client(enforce_csrf_checks=True)
    client.force_login(user)
    response = client.get(reverse("surf:spot_tab_insights", args=[spot.pk]))
    elements = _Elements(response.content.decode())
    assert (
        sum(attrs.get("id") == "spot-notes-section" for _, attrs in elements.tags) == 1
    )
    note_form = next(
        (attrs, children)
        for attrs, children in elements.forms
        if attrs.get("hx-target") == "#spot-notes-section"
    )
    token = next(
        attrs["value"]
        for _, attrs in note_form[1]
        if attrs.get("name") == "csrfmiddlewaretoken"
    )
    url = reverse("surf:spot_notes_save", args=[spot.pk])
    assert client.post(url, {"notes": "forged"}).status_code == 403
    response = client.post(
        url,
        {
            "csrfmiddlewaretoken": token,
            "notes": "<script>bad()</script> https://example.test",
        },
    )
    assert response.status_code == 200
    html = response.content.decode()
    assert "<script>bad()</script>" not in html
    assert "&lt;script&gt;bad()&lt;/script&gt;" in html
    assert 'href="https://example.test"' in html
    assert 'x-data="{ editing: false }"' in html
    assert UserSurfSpotPreferences.objects.get(user=user, spot=spot).notes.startswith(
        "<script>"
    )
    assert UserSurfSpotPreferences.objects.filter(spot=spot).count() == 1


def test_inline_preferences_keep_alpine_ranges_cancel_and_csrf_save(
    user: User, spot: SurfSpot
) -> None:
    client = Client(enforce_csrf_checks=True)
    client.force_login(user)
    response = client.get(
        reverse("surf:spot_preferences_partial", args=[spot.pk]), {"edit": "1"}
    )
    html = response.content.decode()
    elements = _Elements(html)
    assert len(elements.named("best_swell_direction_min")) == 1
    assert elements.named("best_swell_direction_min")[0][":disabled"] == "autoPrefs"
    assert elements.named("auto_derive_preferences")[0]["x-model"] == "autoPrefs"
    labels = {attrs.get("for") for tag, attrs in elements.tags if tag == "label"}
    assert "id_edit_swell_dir_min" in labels
    assert any(
        tag == "button"
        and attrs.get("hx-get")
        == reverse("surf:spot_preferences_partial", args=[spot.pk])
        for tag, attrs in elements.tags
    )
    token = elements.named("csrfmiddlewaretoken")[0]["value"]
    url = reverse("surf:spot_preferences_save", args=[spot.pk])
    assert client.post(url, {"best_swell_size_min": "1.5"}).status_code == 403
    response = client.post(
        url,
        {
            "csrfmiddlewaretoken": token,
            "best_swell_size_min": "1.5",
            "best_swell_size_max": "2.5",
            "best_tide": "mid",
            "auto_derive_weights": "on",
        },
    )
    assert response.status_code == 200
    assert "Swell Size: 1.5m - 2.5m" in response.content.decode()
    prefs = UserSurfSpotPreferences.objects.get(user=user, spot=spot)
    assert prefs.best_swell_size_min == 1.5
    assert not prefs.auto_derive_preferences
    assert prefs.auto_derive_weights


@pytest.mark.parametrize("staff", [False, True])
@pytest.mark.parametrize(
    ("route", "method"),
    [("spot_preferences_partial", "get"), ("spot_preferences_save", "post")],
)
def test_inline_preferences_keep_private_visibility_boundary(
    client: Client, user: User, spot: SurfSpot, staff: bool, route: str, method: str
) -> None:
    prefs = UserSurfSpotPreferences.objects.create(
        user=user, spot=spot, best_swell_size_min=1.7, notes="Private sentinel"
    )
    other = type(user).objects.create_user(
        email="other-preferences@example.test", password=None, is_staff=staff
    )
    client.force_login(other)
    response = getattr(client, method)(
        reverse(f"surf:{route}", args=[spot.pk]),
        {"edit": "1", "best_swell_size_min": "9"},
    )
    assert response.status_code == 404
    assert "1.7" not in response.content.decode()
    assert "Private sentinel" not in response.content.decode()
    assert not _Elements(response.content.decode()).named("best_swell_size_min")
    assert not UserSurfSpotPreferences.objects.filter(user=other, spot=spot).exists()
    prefs.refresh_from_db()
    assert prefs.best_swell_size_min == 1.7
    assert prefs.notes == "Private sentinel"


def test_shared_pagination_spinner_keeps_intersection_and_query_contract() -> None:
    html = render_to_string(
        "components/infinite_scroll_trigger.html",
        {
            "base_url": "/spots/123/log/sessions/",
            "container_id": "log-sessions",
            "query_string": "search=beach&favorite=1",
            "has_next": True,
            "next_page": 2,
            "label": "ambient label",
            "size": "ambient size",
        },
    )
    elements = _Elements(html)
    root = elements.tags[0][1]
    assert root["hx-get"] == "/spots/123/log/sessions/?search=beach&favorite=1&page=2"
    assert root["hx-trigger"] == "intersect root:#log-sessions"
    assert root["hx-swap"] == "outerHTML"
    assert any(attrs.get("role") == "status" for _, attrs in elements.tags)
    assert "ambient" not in html


def test_number_field_retains_invalid_bound_value_help_and_errors() -> None:
    form = SurfSessionForm({"total_waves": "bad"})
    form.fields["total_waves"].help_text = "Recorded wave count"
    field = form["total_waves"]
    html = _render_cotton('<c-ui.field only :field="chosen" />', {"chosen": field})
    widget = _Elements(html).named("total_waves")[0]
    assert widget["type"] == "number"
    assert widget["value"] == "bad"
    assert widget["aria-invalid"] == "true"
    assert set(widget["aria-describedby"].split()) == {
        "id_total_waves_helptext",
        "id_total_waves_error",
    }
    assert "Recorded wave count" in html
    assert field.errors
    for error in field.errors:
        assert escape(error) in html
    assert str(field) in html


def test_log_retains_nested_lazy_targets_and_action_destinations(
    client: Client, user: User, spot: SurfSpot
) -> None:
    client.force_login(user)
    response = client.get(reverse("surf:spot_tab_log", args=[spot.pk]))
    assert response.status_code == 200
    elements = _Elements(response.content.decode())
    for target, route in [
        ("log-sessions", "spot_log_sessions"),
        ("log-spot-checks", "spot_log_spot_checks"),
    ]:
        attrs = next(attrs for _, attrs in elements.tags if attrs.get("id") == target)
        assert attrs["hx-get"] == reverse(f"surf:{route}", args=[spot.pk])
        assert attrs["hx-trigger"] == "load"
        assert attrs["hx-swap"] == "innerHTML"
    links = {attrs.get("href") for tag, attrs in elements.tags if tag == "a"}
    for route in ["session_create", "spot_check_create", "spot_csv_upload"]:
        assert reverse(f"surf:{route}", args=[spot.pk]) in links


@pytest.mark.parametrize("kind", ["session", "spot_check"])
def test_log_detail_dialog_uses_explicit_csrf_and_owned_target(
    user, make_session, make_spot_check, kind
) -> None:
    entry = make_session() if kind == "session" else make_spot_check()
    client = Client(enforce_csrf_checks=True)
    client.force_login(user)
    response = client.get(reverse(f"surf:{kind}_detail", args=[entry.pk]))
    assert response.status_code == 200
    elements = _Elements(response.content.decode())
    dialogs = [attrs for tag, attrs in elements.tags if tag == "dialog"]
    assert len(dialogs) == 1
    assert (
        f"Delete this {'session' if kind == 'session' else 'spot check'}?"
        in response.content.decode()
    )
    assert "showDelete" not in response.content.decode()
    target = reverse(f"surf:{kind}_delete", args=[entry.pk])
    delete_form, children = next(
        (attrs, children)
        for attrs, children in elements.forms
        if attrs.get("action") == target
    )
    assert delete_form["method"] == "post"
    token = next(
        attrs["value"]
        for tag, attrs in children
        if attrs.get("name") == "csrfmiddlewaretoken"
    )
    assert client.post(target).status_code == 403
    assert type(entry).objects.filter(pk=entry.pk).exists()
    assert client.post(target, {"csrfmiddlewaretoken": token}).status_code == 302
    assert not type(entry).objects.filter(pk=entry.pk).exists()


@pytest.mark.parametrize(
    "route",
    [
        "session_create",
        "session_edit",
        "spot_check_create",
        "spot_check_edit",
        "convert_spot_check_to_session",
    ],
)
def test_log_forms_keep_bound_errors_values_and_actions(
    client, user, spot, make_session, make_spot_check, route
) -> None:
    client.force_login(user)
    if route == "session_edit":
        pk = make_session().pk
    elif route in ("spot_check_edit", "convert_spot_check_to_session"):
        pk = make_spot_check(comment="Prefilled check").pk
    else:
        pk = spot.pk
    url = reverse(f"surf:{route}", args=[pk])
    page = client.get(url)
    assert page.status_code == 200
    elements = _Elements(page.content.decode())
    datetime_input = elements.named("datetime")[0]
    assert datetime_input["type"] == "datetime-local"
    assert elements.named("csrfmiddlewaretoken")
    assert len(elements.named("comment")) == 1
    if route == "convert_spot_check_to_session":
        assert "Prefilled check" in page.content.decode()
        assert "Convert to Session" in page.content.decode()
    response = client.post(
        url,
        {
            "datetime": "bad timestamp",
            "comment": "Bound comment sentinel",
            "surf_condition_rating": "999",
        },
    )
    assert response.status_code == 200
    html = response.content.decode()
    elements = _Elements(html)
    assert elements.named("datetime")[0]["aria-invalid"] == "true"
    assert any(
        attrs.get("id") == "id_datetime_error" and attrs.get("role") == "alert"
        for _, attrs in elements.tags
    )
    assert "Bound comment sentinel" in html
    assert "<c-ui." not in html


def test_log_list_keeps_filters_bulk_selection_and_lazy_checks(
    client, user, spot, make_session, make_spot_check
) -> None:
    client.force_login(user)
    session = make_session(favorite=True)
    make_spot_check()
    response = client.get(
        reverse("surf:session_list"),
        {"name": spot.name, "favorite": "true", "sort": "datetime"},
    )
    assert response.status_code == 200
    html = response.content.decode()
    elements = _Elements(html)
    assert elements.named("name")[0]["value"] == spot.name
    assert elements.named("favorite")[0]["onchange"] == "this.form.submit()"
    assert elements.named("sort")[0]["aria-label"] == "Sort"
    selection = next(
        attrs
        for tag, attrs in elements.tags
        if tag == "input" and attrs.get("value") == str(session.pk)
    )
    assert "session-checkbox" in selection["class"].split()
    assert "selectedSessions.push" in selection["@change"]
    assert any(attrs.get("x-model") == "selectAll" for _, attrs in elements.tags)
    assert any(
        attrs.get("action") == reverse("surf:session_bulk_delete")
        for attrs, _ in elements.forms
    )
    check_container = next(
        attrs for _, attrs in elements.tags if attrs.get("id") == "spot-check-rows"
    )
    assert check_container["hx-trigger"] == "load"
    assert check_container["hx-swap"] == "innerHTML"
    assert check_container["hx-get"].startswith(reverse("surf:spot_check_list") + "?")
    assert "max-h-[50vh]" in html
    assert "max-h-[30vh]" in html


@pytest.mark.parametrize("kind", ["session", "spot_check"])
def test_log_dialog_controls_do_not_expose_other_users_records(
    client, user, make_session, make_spot_check, kind
) -> None:
    entry = make_session() if kind == "session" else make_spot_check()
    other = type(user).objects.create_user(
        email="log-other@example.test", password=None
    )
    client.force_login(other)
    for action in ("detail", "edit"):
        assert (
            client.get(reverse(f"surf:{kind}_{action}", args=[entry.pk])).status_code
            == 404
        )
    assert (
        client.post(reverse(f"surf:{kind}_delete", args=[entry.pk])).status_code == 404
    )
    assert type(entry).objects.filter(pk=entry.pk).exists()
