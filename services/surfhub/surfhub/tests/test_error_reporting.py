from __future__ import annotations

import json
import socket
from collections.abc import Iterator
from copy import deepcopy
from unittest.mock import Mock, patch

import pytest
import sentry_sdk
from celery import Task
from celery.exceptions import Retry
from django.db import OperationalError
from sentry_sdk.envelope import Envelope
from sentry_sdk.transport import Transport

from surf.models import SurfSpot
from surf.tasks import (
    derive_all_preferences,
    derive_all_weights,
    update_spot_session_stats,
)
from surfhub.error_reporting import _minimize_task_event, configure_sentry
from users.models import CustomUser
from users.tasks import process_user_analytics, send_user_notification
from weather.tasks import fetch_forecast_for_spot, update_spot_forecasts


def test_sentry_is_disabled_without_dsn(monkeypatch):
    monkeypatch.delenv("SENTRY_DSN", raising=False)

    with patch("surfhub.error_reporting.sentry_sdk.init") as init:
        configure_sentry()

    init.assert_not_called()


def test_sentry_uses_privacy_conservative_configuration(monkeypatch):
    monkeypatch.setenv("SENTRY_DSN", "https://public@example.com/1")

    with patch("surfhub.error_reporting.sentry_sdk.init") as init:
        configure_sentry()

    options = init.call_args.kwargs
    assert options["dsn"] == "https://public@example.com/1"
    assert options["send_default_pii"] is False
    assert options["max_request_body_size"] == "never"
    assert options["include_local_variables"] is False


@pytest.fixture
def events(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[dict]]:
    """Use production options with a scoped SDK client and local test transport."""
    monkeypatch.setenv("SENTRY_DSN", "https://public@example.invalid/1")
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
        client = sentry_sdk.Client(**init.call_args.kwargs, transport=MemoryTransport)
        scope.set_client(client)
        assert {"django", "celery"} <= client.integrations.keys()
        assert client.options["enable_logs"] is False
        try:
            yield captured
        finally:
            client.close()


@pytest.mark.parametrize(
    ("task", "args", "boundary"),
    [
        (derive_all_weights, (), "surf.models.UserSurfSpotPreferences.objects.filter"),
        (
            send_user_notification,
            (
                1,
                "system",
                {"message": "synthetic-private-payload-must-not-be-exported"},
            ),
            "users.models.CustomUser.objects.get",
        ),
        (update_spot_forecasts, (), "surf.models.SurfSpot.objects.all"),
    ],
)
def test_swallowed_failure_reports_without_changing_result(
    events: list[dict], task: Task, args: tuple, boundary: str
) -> None:
    marker = "synthetic-private-payload-must-not-be-exported"
    sentry_sdk.add_breadcrumb(category="http", data={"url": marker})
    sentry_sdk.set_user({"email": marker})
    sentry_sdk.set_extra("notification", marker)
    sentry_sdk.set_context("celery_job", {"kwargs": {"body": marker}})
    with patch(boundary, side_effect=OperationalError(marker)):
        result = task.apply(args=args, throw=False)

    assert result.state == "SUCCESS"
    assert result.result == {"status": "error", "message": marker}
    assert len(events) == 1
    event = events[0]
    assert event["extra"] == {"celery-job": {"task_name": task.name}}
    assert event["tags"]["celery_task_id"] == result.id
    exception = event["exception"]["values"][-1]
    assert exception["type"] == "OperationalError"
    assert exception["mechanism"]["handled"] is True
    assert exception["stacktrace"]["frames"]
    assert all("vars" not in frame for frame in exception["stacktrace"]["frames"])
    assert marker not in json.dumps(event)
    assert not any(event.get(key) for key in ("request", "user", "breadcrumbs"))
    assert "celery_job" not in event.get("contexts", {})


@pytest.mark.parametrize("notification_type", ["system", "surf_alert"])
def test_notification_none_payload_keeps_original_error_return(
    events: list[dict], notification_type: str
) -> None:
    with patch("users.models.CustomUser.objects.get", return_value=Mock()):
        result = send_user_notification.apply(args=(1, notification_type), throw=False)
    assert result.state == "SUCCESS"
    assert result.result == {
        "status": "error",
        "message": "'NoneType' object has no attribute 'get'",
    }
    assert len(events) == 1
    assert events[0]["exception"]["values"][-1]["type"] == "AttributeError"


@pytest.mark.parametrize("failure", [OperationalError, SurfSpot.DoesNotExist])
def test_stats_batch_keeps_counts_and_continues(
    events: list[dict], failure: type[Exception]
) -> None:
    with (
        patch("surf.models.SurfSession.objects.values_list") as pairs,
        patch(
            "surf.models.SurfSpot.objects.get",
            side_effect=[failure("synthetic"), Mock()],
        ),
        patch("users.models.CustomUser.objects.get", return_value=Mock()),
        patch("surf.tasks._collect_session_weather_stats", return_value={}),
        patch("surf.tasks._compute_stats_defaults", return_value={}),
        patch("surf.models.SurfSpotSessionStats.objects.update_or_create") as save,
    ):
        pairs.return_value.distinct.return_value = [(1, 1), (2, 1)]
        result = update_spot_session_stats.apply(throw=False)
    assert result.state == "SUCCESS"
    assert result.result == {
        "status": "completed",
        "updated_count": 1,
        "skipped_count": 0,
        "error_count": 1,
        "total_pairs": 2,
    }
    save.assert_called_once()
    assert len(events) == 1


def test_preference_batch_keeps_counts_and_continues(events: list[dict]) -> None:
    failed, successful = Mock(), Mock()
    with (
        patch("surf.models.UserSurfSpotPreferences.objects.filter") as prefs,
        patch(
            "surf.services.analytics.derive_spot_preferences",
            side_effect=[
                RuntimeError("synthetic"),
                {"best_swell_size_min": 1.0},
                None,
            ],
        ),
    ):
        prefs.return_value.select_related.return_value = [failed, successful, Mock()]
        result = derive_all_preferences.apply(throw=False)
    assert result.state == "SUCCESS"
    assert result.result == {
        "status": "completed",
        "updated": 1,
        "skipped": 1,
        "errors": 1,
    }
    failed.save.assert_not_called()
    successful.save.assert_called_once_with(update_fields=["best_swell_size_min"])
    assert len(events) == 1


def test_deleted_user_remains_quiet(events: list[dict]) -> None:
    with patch(
        "users.models.CustomUser.objects.get", side_effect=CustomUser.DoesNotExist
    ):
        result = process_user_analytics.apply(args=(1,), throw=False)
    assert result.state == "SUCCESS"
    assert result.result == {"status": "error", "message": "User not found"}
    assert events == []


def test_retry_handler_does_not_manually_capture() -> None:
    failure = OperationalError("synthetic")
    with (
        patch("surf.models.SurfSpot.objects.get", side_effect=failure),
        patch.object(fetch_forecast_for_spot, "retry", side_effect=Retry) as retry,
        patch("weather.tasks.sentry_sdk.capture_exception") as capture,
        pytest.raises(Retry),
    ):
        fetch_forecast_for_spot.run(1)
    retry.assert_called_once_with(exc=failure)
    capture.assert_not_called()


@pytest.mark.parametrize("task_event", [False, True])
def test_privacy_callback_preserves_existing_events(task_event: bool) -> None:
    event = {
        "extra": {"original": "synthetic"},
        "exception": {
            "values": [
                {
                    "value": "original message",
                    "mechanism": {"handled": not task_event},
                }
            ]
        },
        "breadcrumbs": {"values": [{"message": "original breadcrumb"}]},
    }
    if task_event:
        event["extra"]["celery-job"] = {"task_name": "tests.failure", "args": [1]}
    original = deepcopy(event)
    assert _minimize_task_event(event, {}) is event
    assert event == original
