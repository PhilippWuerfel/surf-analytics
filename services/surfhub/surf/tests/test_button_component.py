"""Render regressions for the shared button's isolated include contract."""

from __future__ import annotations

from dataclasses import dataclass
from html.parser import HTMLParser

import pytest
from django.contrib.auth.forms import AuthenticationForm
from django.template import Context, Engine
from django.template.loader import render_to_string
from django.urls import reverse

from surf.forms import SurfSpotCreateForm

TRASH_ICON_PATH = "m14.74 9-.346 9"
HOSTILE_CONTEXT = {"icon": "trash", "title": "Unrelated parent title"}


@dataclass
class Action:
    tag: str
    attrs: dict[str, str]
    text: str = ""
    icons: int = 0


class ActionParser(HTMLParser):
    """Inspect rendered links/buttons, not Django template source."""

    def __init__(self) -> None:
        super().__init__()
        self.actions: list[Action] = []
        self.current: Action | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"a", "button"}:
            self.current = Action(tag, {key: value or "" for key, value in attrs})
            self.actions.append(self.current)
        elif tag == "svg" and self.current is not None:
            self.current.icons += 1

    def handle_data(self, data: str) -> None:
        if self.current is not None:
            self.current.text += data

    def handle_endtag(self, tag: str) -> None:
        if self.current is not None and tag == self.current.tag:
            self.current.text = self.current.text.strip()
            self.current = None


def actions(html: str) -> list[Action]:
    parser = ActionParser()
    parser.feed(html)
    return parser.actions


def test_omitted_icon_and_title_ignore_parent_context() -> None:
    template = Engine.get_default().from_string(
        '{% include "components/button.html" with label="Save" only %}'
    )
    html = template.render(
        Context(
            {
                **HOSTILE_CONTEXT,
                "tag": "a",
                "type": "submit",
                "variant": "danger",
                "size": "sm",
                "class": "parent-class",
                "id": "parent-id",
                "disabled": "true",
                "alpine_click": "unrelated()",
            }
        )
    )

    (button,) = actions(html)
    assert button.tag == "button"
    assert button.text == "Save"
    assert button.icons == 0
    assert button.attrs["type"] == "button"
    assert set(button.attrs) == {"type", "class"}
    classes = button.attrs["class"].split()
    assert "bg-primary" in classes
    assert "px-4" in classes
    assert "parent-class" not in classes


def test_explicit_icon_only_button_keeps_its_accessible_name() -> None:
    template = Engine.get_default().from_string(
        '{% include "components/button.html" with variant="ghost" '
        'icon="pencil" title="Edit" size="sm" only %}'
    )
    html = template.render(
        Context({**HOSTILE_CONTEXT, "label": "Unrelated parent label"})
    )

    (button,) = actions(html)
    assert button.tag == "button"
    assert button.text == ""
    assert button.icons == 1
    assert TRASH_ICON_PATH not in html
    assert button.attrs["title"] == button.attrs["aria-label"] == "Edit"
    assert button.attrs["type"] == "button"
    assert "px-3" in button.attrs["class"].split()


def test_link_resolves_explicit_values_before_isolating_context() -> None:
    template = Engine.get_default().from_string(
        '{% include "components/button.html" with variant="secondary" '
        'tag="a" href=back_url label=caption id="back" class="shrink-0" only %}'
    )
    html = template.render(
        Context({**HOSTILE_CONTEXT, "back_url": "/back/", "caption": "Cancel"})
    )

    (link,) = actions(html)
    assert link.tag == "a"
    assert link.text == "Cancel"
    assert link.icons == 0
    assert link.attrs["href"] == "/back/"
    assert link.attrs["id"] == "back"
    assert set(link.attrs) == {"href", "id", "class"}
    assert "shrink-0" in link.attrs["class"].split()


def test_submit_keeps_explicit_icon_disabled_state_and_alpine_handler() -> None:
    template = Engine.get_default().from_string(
        '{% include "components/button.html" with variant="danger" '
        'type="submit" label="Delete" icon="trash" disabled="true" '
        'alpine_click="showDelete = false" only %}'
    )
    html = template.render(Context(HOSTILE_CONTEXT))

    (button,) = actions(html)
    assert button.tag == "button"
    assert button.text == "Delete"
    assert button.icons == 1
    assert html.count(TRASH_ICON_PATH) == 1
    assert button.attrs["type"] == "submit"
    assert "disabled" in button.attrs
    assert button.attrs["@click"] == "showDelete = false"
    assert "title" not in button.attrs
    assert "aria-label" not in button.attrs
    assert "bg-danger" in button.attrs["class"].split()


@pytest.mark.parametrize("parent", [{"icon": "trash"}, HOSTILE_CONTEXT])
def test_login_action_ignores_parent_icon_and_title(
    parent: dict[str, str],
) -> None:
    html = render_to_string(
        "registration/login.html", {"form": AuthenticationForm(), **parent}
    )

    (button,) = [action for action in actions(html) if action.tag == "button"]
    assert button.text == "Sign In"
    assert button.icons == 0
    assert button.attrs["type"] == "submit"
    assert "title" not in button.attrs
    assert "aria-label" not in button.attrs
    assert "w-full" in button.attrs["class"].split()


@pytest.mark.parametrize("icon", [None, "trash"])
def test_spot_create_actions_keep_visible_names_and_intended_icons(
    icon: str | None,
) -> None:
    html = render_to_string(
        "surf/spot_create.html",
        {
            "form": SurfSpotCreateForm(),
            "title": "Add New Surf Spot",
            "icon": icon,
        },
    )
    page_actions = {action.text: action for action in actions(html)}

    for label in ("Back to My Spots", "Cancel", "Create Surf Spot"):
        action = page_actions[label]
        assert "title" not in action.attrs
        assert "aria-label" not in action.attrs
        assert action.icons == (1 if label == "Back to My Spots" else 0)
        if label == "Create Surf Spot":
            assert action.tag == "button"
            assert action.attrs["type"] == "submit"
        else:
            assert action.tag == "a"
            assert action.attrs["href"] == reverse("surf:spot_list")
    assert TRASH_ICON_PATH not in html
    assert "<title>Add New Surf Spot - Surfpulse</title>" in html


def test_nested_delete_modal_isolates_buttons_but_keeps_form_context() -> None:
    template = Engine.get_default().from_string(
        '{% include "components/delete_modal.html" with '
        'title="Delete this session?" delete_url=target %}'
    )
    html = template.render(
        Context(
            {
                **HOSTILE_CONTEXT,
                "target": "/sessions/7/delete/",
                "csrf_token": "test-csrf-token",
            }
        )
    )

    cancel, delete = actions(html)
    assert cancel.text == "Cancel"
    assert cancel.icons == 0
    assert cancel.attrs["type"] == "button"
    assert cancel.attrs["@click"] == "showDelete = false"
    assert delete.text == "Delete"
    assert delete.icons == 1
    assert delete.attrs["type"] == "submit"
    for button in (cancel, delete):
        assert "title" not in button.attrs
        assert "aria-label" not in button.attrs
    assert html.count(TRASH_ICON_PATH) == 1
    assert "Delete this session?</h3>" in html
    assert 'method="post" action="/sessions/7/delete/"' in html
    assert 'name="csrfmiddlewaretoken" value="test-csrf-token"' in html
    assert 'x-show="showDelete"' in html
