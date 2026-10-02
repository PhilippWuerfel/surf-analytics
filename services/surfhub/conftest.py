"""Keep provider HTTP opt-in and separate from controlled integration tests."""

from __future__ import annotations

from typing import NoReturn

import pytest
import requests


def pytest_addoption(parser: pytest.Parser) -> None:
    """Require an explicit option to run live-provider smoke tests."""
    parser.addoption(
        "--run-live-providers",
        action="store_true",
        default=False,
        help="Include live-provider tests (makes real external HTTP requests).",
    )


def pytest_collection_modifyitems(
    config: pytest.Config, items: list[pytest.Item]
) -> None:
    """Deselect live-provider tests unless the caller explicitly opts in."""
    if config.getoption("--run-live-providers"):
        return

    live_tests = [item for item in items if item.get_closest_marker("live_provider")]
    items[:] = [item for item in items if not item.get_closest_marker("live_provider")]
    config.hook.pytest_deselected(items=live_tests)


@pytest.fixture(autouse=True)
def block_external_http(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Only opted-in live-provider tests may send real HTTP through Requests."""
    if request.node.get_closest_marker("live_provider") and request.config.getoption(
        "--run-live-providers"
    ):
        return

    def blocked_send(
        session: requests.Session,
        prepared_request: requests.PreparedRequest,
        **kwargs: object,
    ) -> NoReturn:
        pytest.fail(
            "Unexpected HTTP request in an isolated test; mock the external "
            "boundary. Live-provider tests need the live_provider marker and "
            "--run-live-providers.",
            pytrace=False,
        )

    monkeypatch.setattr(requests.Session, "send", blocked_send)
