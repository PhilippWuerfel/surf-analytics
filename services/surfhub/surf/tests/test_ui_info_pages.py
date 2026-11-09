"""Preserve informational-page copy and structure without styling all prose as UI."""

from __future__ import annotations

from collections import Counter
from hashlib import sha256
from html.parser import HTMLParser
from typing import TYPE_CHECKING

import pytest
from django.test import Client
from django.urls import reverse

if TYPE_CHECKING:
    from users.models import CustomUser as User

pytestmark = pytest.mark.django_db


class _MainContent(HTMLParser):
    def __init__(self, html: str) -> None:
        super().__init__()
        self.in_main = False
        self.text: list[str] = []
        self.tags: list[tuple[str, dict[str, str | None]]] = []
        self.feed(html)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "main":
            self.in_main = True
        elif self.in_main:
            self.tags.append((tag, dict(attrs)))

    def handle_endtag(self, tag: str) -> None:
        if tag == "main":
            self.in_main = False

    def handle_data(self, data: str) -> None:
        if self.in_main:
            self.text.append(data)


# SHA-256 snapshots of all whitespace-normalized document copy before package 6.
# They exclude the changing shared navigation/footer and preserve both languages.
@pytest.mark.parametrize(
    ("page", "copy_digest", "paragraphs", "list_items", "headings"),
    [
        (
            "about",
            "768eca08d960212861db560ccb31a6a96f9526d6d1d4d0c0da237be19a80a36d",
            7,
            19,
            (1, 3, 0),
        ),
        (
            "imprint",
            "0fbdf9de557dcbff787499ce12a73ea43b80e48deaa61e4d79a701f6e74718cd",
            12,
            0,
            (2, 6, 6),
        ),
        (
            "privacy",
            "bc1316e6cecf08d616ae4020f25ac0ffb2dcc1b731f360e533298273ac18e271",
            50,
            60,
            (2, 8, 18),
        ),
    ],
)
@pytest.mark.parametrize("authenticated", [False, True])
def test_info_pages_preserve_public_copy_and_structure(
    client: Client,
    user: User,
    page: str,
    copy_digest: str,
    paragraphs: int,
    list_items: int,
    headings: tuple[int, int, int],
    authenticated: bool,
) -> None:
    if authenticated:
        client.force_login(user)

    response = client.get(reverse(page))

    assert response.status_code == 200
    assert f"{page}.html" in [template.name for template in response.templates]
    content = _MainContent(response.content.decode())
    copy = " ".join(" ".join(content.text).split())
    assert sha256(copy.encode()).hexdigest() == copy_digest
    counts = Counter(tag for tag, _ in content.tags)
    assert counts["p"] == paragraphs
    assert counts["li"] == list_items
    assert tuple(counts[tag] for tag in ("h1", "h2", "h3")) == headings
    assert counts["form"] == counts["button"] == 0

    links = [attrs for tag, attrs in content.tags if tag == "a"]
    if page == "about":
        assert [attrs["href"] for attrs in links] == ["mailto:surfpulse@mailbox.org"]
    elif page == "privacy":
        assert [attrs["href"] for attrs in links] == [
            "https://www.brevo.com/de/legal/privacypolicy/",
            "https://www.brevo.com/de/legal/impressum/",
            "https://sentry.io/privacy/",
            "https://wiki.osmfoundation.org/wiki/Privacy_Policy",
            "https://www.brevo.com/legal/privacypolicy/",
            "https://www.brevo.com/legal/notice/",
            "https://sentry.io/privacy/",
            "https://wiki.osmfoundation.org/wiki/Privacy_Policy",
        ]
        assert all(attrs["target"] == "_blank" for attrs in links)
        assert all(attrs["rel"] == "noopener" for attrs in links)
    else:
        assert links == []
