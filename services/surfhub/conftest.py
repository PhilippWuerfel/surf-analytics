"""Keep non-integration tests independent of live HTTP services."""

from __future__ import annotations

from typing import NoReturn

import pytest
import requests


@pytest.fixture(autouse=True)
def isolate_automatic_tide_dispatch(monkeypatch: pytest.MonkeyPatch) -> None:
    """Spot-save signals must not require the optional 11 GB FES dataset.

    Only mock enqueueing: dedicated tide tests call the real task/extractor
    directly, so extraction errors and persistence are still exercised.
    """
    from unittest.mock import Mock

    monkeypatch.setattr("weather.tasks.extract_tide_for_spot.delay", Mock())


@pytest.fixture(autouse=True)
def block_external_http(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Require an explicit integration marker before sending real HTTP."""
    if request.node.get_closest_marker("integration"):
        return

    def blocked_send(
        session: requests.Session,
        prepared_request: requests.PreparedRequest,
        **kwargs: object,
    ) -> NoReturn:
        pytest.fail(
            "Unexpected HTTP request in an isolated test; mock the external "
            "boundary or mark the live-provider test as integration.",
            pytrace=False,
        )

    monkeypatch.setattr(requests.Session, "send", blocked_send)
