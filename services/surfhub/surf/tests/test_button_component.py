"""Regression tests for the shared button template."""

from __future__ import annotations

from pathlib import Path

import pytest
from django.contrib.auth.forms import AuthenticationForm
from django.template import Context, Engine
from django.template.loader import render_to_string

from surf.forms import SurfSpotCreateForm

SERVICE_ROOT = Path(__file__).resolve().parents[2]
TRASH_ICON_PATH = "m14.74 9-.346 9"


def test_empty_icon_overrides_parent_context() -> None:
    template = Engine.get_default().from_string(
        '{% include "components/button.html" with label="Save" icon="" %}'
    )

    html = template.render(Context({"icon": "trash"}))

    assert "<svg" not in html
    assert "Save" in html


def test_explicit_icon_still_renders() -> None:
    template = Engine.get_default().from_string(
        '{% include "components/button.html" with label="Delete" icon="trash" %}'
    )

    html = template.render(Context())

    assert "<svg" in html
    assert "Delete" in html


@pytest.mark.parametrize(
    ("template_name", "context"),
    [
        ("registration/login.html", {"form": AuthenticationForm()}),
        (
            "surf/spot_create.html",
            {"form": SurfSpotCreateForm(), "title": "Add Surf Spot"},
        ),
    ],
)
def test_form_pages_ignore_inherited_icon(
    template_name: str, context: dict[str, object]
) -> None:
    html = render_to_string(template_name, {**context, "icon": "trash"})

    assert TRASH_ICON_PATH not in html


def test_delete_modal_renders_only_its_explicit_delete_icon() -> None:
    html = render_to_string(
        "components/delete_modal.html",
        {
            "delete_url": "/delete/",
            "description": "Delete this item?",
            "icon": "trash",
            "title": "Confirm deletion",
        },
    )

    assert html.count(TRASH_ICON_PATH) == 1


def test_button_includes_set_icon_explicitly() -> None:
    missing_icon: list[str] = []
    for path in (SERVICE_ROOT / "templates").rglob("*.html"):
        if path.name == "button.html":
            continue
        for line_number, line in enumerate(path.read_text().splitlines(), start=1):
            if 'include "components/button.html"' in line and " icon=" not in line:
                missing_icon.append(f"{path.relative_to(SERVICE_ROOT)}:{line_number}")

    for path in (SERVICE_ROOT / "surf/templates").rglob("*.html"):
        for line_number, line in enumerate(path.read_text().splitlines(), start=1):
            if 'include "components/button.html"' in line and " icon=" not in line:
                missing_icon.append(f"{path.relative_to(SERVICE_ROOT)}:{line_number}")

    assert missing_icon == []
