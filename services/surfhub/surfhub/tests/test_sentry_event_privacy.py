from __future__ import annotations

import socket
from collections.abc import Iterator
from copy import deepcopy
from unittest.mock import patch

import pytest
import sentry_sdk
from celery import shared_task
from sentry_sdk.envelope import Envelope
from sentry_sdk.transport import Transport

from surfhub.error_reporting import _minimize_task_event, configure_sentry


def _synthetic_failure(message: str, *, payload: str, handled: bool) -> str:
    """Inject test-only fields, not evidence of application telemetry contents."""
    sentry_sdk.add_breadcrumb(category="http", data={"url": payload})
    sentry_sdk.set_user({"id": "synthetic-user"})
    sentry_sdk.set_extra("notification", payload)
    sentry_sdk.set_extra("api_key", "synthetic-key")
    sentry_sdk.set_context("celery_job", {"payload": payload})
    sentry_sdk.set_context("diagnostic", {"component": "synthetic"})
    sentry_sdk.set_tag("diagnostic", "synthetic")

    def add_request(event: dict, hint: dict) -> dict:
        event["request"] = {"url": "https://example.invalid/synthetic", "method": "GET"}
        return event

    sentry_sdk.get_isolation_scope().add_event_processor(add_request)
    try:
        try:
            raise ValueError(payload)
        except ValueError as cause:
            raise RuntimeError(message) from cause
    except RuntimeError as error:
        if not handled:
            raise
        sentry_sdk.capture_exception(error)
    return "handled"


synthetic_task = shared_task(name="tests.sentry_event_privacy")(_synthetic_failure)


@pytest.fixture
def events(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[list[dict], list[dict]]]:
    """Observe the production hook's input and locally transported output."""
    monkeypatch.setenv("SENTRY_DSN", "https://public@example.invalid/1")
    before: list[dict] = []
    captured: list[dict] = []

    class MemoryTransport(Transport):
        def capture_envelope(self, envelope: Envelope) -> None:
            captured.extend(
                item.payload.json for item in envelope.items if item.type == "event"
            )

    with (
        sentry_sdk.isolation_scope() as scope,
        patch.object(
            socket.socket, "connect", side_effect=AssertionError("No network")
        ),
        patch("surfhub.error_reporting.sentry_sdk.init") as init,
    ):
        configure_sentry()
        options = init.call_args.kwargs
        hook = options["before_send"]
        assert hook is _minimize_task_event

        def observe(event: dict, hint: dict) -> dict:
            before.append(deepcopy(event))
            return hook(event, hint)

        options["before_send"] = observe
        client = sentry_sdk.Client(**options, transport=MemoryTransport)
        scope.set_client(client)
        assert {"django", "celery"} <= client.integrations.keys()
        try:
            yield before, captured
        finally:
            client.close()


@pytest.mark.parametrize("kind", ["handled-task", "unhandled-task", "non-task"])
def test_sdk_event_minimization_boundaries(
    events: tuple[list[dict], list[dict]], kind: str
) -> None:
    before, captured = events
    message, payload = "synthetic failure detail", "synthetic payload detail"
    if kind == "non-task":
        assert _synthetic_failure(message, payload=payload, handled=True) == "handled"
    else:
        result = synthetic_task.apply(
            args=(message,),
            kwargs={"payload": payload, "handled": kind == "handled-task"},
            throw=False,
        )
        assert result.state == ("SUCCESS" if kind == "handled-task" else "FAILURE")

    assert len(before) == len(captured) == 1
    original, event = before[0], captured[0]
    exceptions = original["exception"]["values"]
    assert [value["value"] for value in exceptions] == [payload, message]
    assert [value["type"] for value in exceptions] == ["ValueError", "RuntimeError"]
    assert exceptions[-1]["mechanism"]["handled"] is (kind != "unhandled-task")
    assert original["extra"]["api_key"] == "[Filtered]"
    assert original["extra"]["notification"] == payload
    assert original["contexts"]["celery_job"] == {"payload": payload}
    assert original["request"]
    assert original["user"]
    assert original["breadcrumbs"]["values"]
    if kind != "non-task":
        # Existing SDK masking happens before the custom filter runs.
        assert original["extra"]["celery-job"] == {
            "task_name": synthetic_task.name,
            "args": "[Filtered]",
            "kwargs": "[Filtered]",
        }
        assert event["tags"]["celery_task_id"] == result.id
    else:
        assert "celery-job" not in original["extra"]

    if kind != "handled-task":
        # The SDK moves sampling metadata into envelope headers after before_send.
        original["contexts"]["trace"].pop("dynamic_sampling_context", None)
        assert event == original
        return

    assert event["extra"] == {"celery-job": {"task_name": synthetic_task.name}}
    assert all(key not in event for key in ("request", "user", "breadcrumbs"))
    assert "celery_job" not in event["contexts"]
    assert event["contexts"]["diagnostic"] == original["contexts"]["diagnostic"]
    assert event["tags"] == original["tags"]
    minimized = event["exception"]["values"]
    assert len(minimized) == len(exceptions)
    for original_exception, exception in zip(exceptions, minimized, strict=True):
        assert exception["value"] == "Task failed (message omitted for privacy)"
        assert exception["type"] == original_exception["type"]
        assert exception["mechanism"] == original_exception["mechanism"]
        assert exception["stacktrace"] == original_exception["stacktrace"]
        frames = exception["stacktrace"]["frames"]
        assert frames
        assert all("vars" not in frame for frame in frames)


@pytest.mark.parametrize("values", [[], [{"value": "synthetic"}]])
def test_task_event_without_explicit_handled_exception_passes_through(
    values: list[dict],
) -> None:
    event = {
        "extra": {"celery-job": {"task_name": "tests.sentry_event_privacy"}},
        "exception": {"values": values},
    }
    original = deepcopy(event)
    assert _minimize_task_event(event, {}) is event
    assert event == original
