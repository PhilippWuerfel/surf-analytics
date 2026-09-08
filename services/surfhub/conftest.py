"""Keep non-integration tests independent of live HTTP services."""

from __future__ import annotations

from typing import NoReturn

import pytest
import requests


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
