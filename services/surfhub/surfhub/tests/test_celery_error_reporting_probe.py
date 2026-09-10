"""Fresh production-loader/worker probe, run only by test_error_reporting.

Uses the real SDK and worker tracer, with an in-memory broker and transport.
Database/provider calls are patched; no Redis, HTTP, or production DSN is used.
"""

from __future__ import annotations

import json
import logging
import os
import socket
import sys
from typing import TYPE_CHECKING
from unittest.mock import Mock, patch

import sentry_sdk
from celery import Task
from sentry_sdk.transport import Transport

if TYPE_CHECKING:
    from celery.result import AsyncResult
    from sentry_sdk.envelope import Envelope


class MemoryTransport(Transport):
    def __init__(self, options: dict) -> None:
        super().__init__(options)
        self.events: list[dict] = []
        self.item_types: list[str] = []

    def capture_envelope(self, envelope: Envelope) -> None:
        for item in envelope.items:
            # Assert outside the transport: the SDK can swallow transport errors.
            self.item_types.append(item.type)
            if item.type == "event":
                self.events.append(item.payload.json)


def run() -> None:
    original_init = sentry_sdk.init

    def init_with_transport(**options: object) -> object:
        return original_init(**options, transport=MemoryTransport)

    # Refuse every outbound socket, including non-Requests Sentry transports.
    with (
        patch.object(
            socket.socket, "connect", side_effect=AssertionError("Network forbidden")
        ),
        patch("sentry_sdk.init", side_effect=init_with_transport) as initialize,
    ):
        if sys.argv[1] == "django":
            from surfhub.wsgi import application

            assert application is not None
        else:
            from surfhub.celery import app

            # This is Celery's Django initialization boundary, not django.setup()
            # or configure_sentry() called manually by the test.
            app.loader.init_worker()

        client = sentry_sdk.get_client()
        assert initialize.call_count == 1
        assert {"django", "celery", "dedupe"} <= client.integrations.keys()
        assert client.options["send_default_pii"] is False
        assert client.options["max_request_body_size"] == "never"
        assert client.options["include_local_variables"] is False
        assert client.options["enable_logs"] is False
        assert client.integrations["celery"].monitor_beat_tasks is False

        if sys.argv[1] == "django":
            return

        # Import the worker after SDK initialization: Celery's solo consumer
        # caches build_tracer at import time. Production prefork children build
        # their tracers after Django settings load as well.
        from celery.contrib.testing.worker import start_worker

        assert app.conf.task_always_eager is False
        assert app.conf.broker_url == "memory://"
        assert app.conf.result_backend == "cache+memory://"
        registered = {
            name
            for name in app.tasks
            if name.startswith(
                ("surf.tasks.", "users.tasks.", "weather.tasks.", "surfhub.celery.")
            )
        }
        assert len(registered) == 18, registered
        transport = client.transport
        assert isinstance(transport, MemoryTransport)
        marker = "synthetic-private-payload-" + "must-not-be-exported"

        @app.task(name="tests.private_failure")
        def private_failure(payload: str, *, data: dict) -> None:
            logging.getLogger("users").error(payload)
            sentry_sdk.add_breadcrumb(category="http", data=data)
            sentry_sdk.set_user({"email": payload})
            sentry_sdk.set_extra("notification", data)
            sentry_sdk.set_context("celery_job", {"args": [payload], "kwargs": data})
            raise ValueError(payload)

        if sys.argv[1] == "prefork":
            # Exercise the production pool's real child initialization/tracer and
            # shutdown boundary. The memory backend is process-local, so receive
            # the SDK event via a pipe rather than waiting for a task result.
            from multiprocessing import Pipe

            receiver, sender = Pipe(duplex=False)

            def capture_from_child(envelope: Envelope) -> None:
                for item in envelope.items:
                    sender.send((os.getpid(), item.type, item.payload.json))

            with (
                receiver,
                sender,
                patch.object(transport, "capture_envelope", capture_from_child),
                start_worker(
                    app,
                    pool="prefork",
                    concurrency=1,
                    perform_ping_check=False,
                    shutdown_timeout=10,
                ),
            ):
                result = private_failure.apply_async(
                    args=(marker,),
                    kwargs={"data": {"body": marker}},
                    ignore_result=True,
                )
                assert receiver.poll(10), "Prefork child did not capture the failure"
                pid, item_type, event = receiver.recv()
                assert pid != os.getpid()
                assert item_type == "event"
                assert event["tags"]["celery_task_id"] == result.id
                assert event["extra"] == {
                    "celery-job": {"task_name": private_failure.name}
                }
                assert event["exception"]["values"][-1]["mechanism"]["type"] == "celery"
                assert marker not in json.dumps(event)
                assert not receiver.poll(0.5), "Duplicate prefork event"
            return

        @app.task(bind=True, name="tests.retry_then_success", max_retries=1)
        def retry_then_success(self: Task) -> str:
            if self.request.retries == 0:
                raise self.retry(exc=RuntimeError(marker), countdown=0)
            return "ok"

        from surf.models import SurfSpot
        from surf.tasks import derive_all_preferences, derive_all_weights
        from users.models import CustomUser
        from users.tasks import process_user_analytics
        from weather.services import (
            APIRequestFailedError,
            QuotaExceededError,
            RateLimitExceededError,
        )
        from weather.tasks import (
            fetch_forecast_for_spot,
            fetch_historical_conditions_date_range,
            update_spot_forecasts,
        )

        def completed(task: Task, *args: object, **kwargs: object) -> AsyncResult:
            result = task.apply_async(args=args, kwargs=kwargs)
            result.get(timeout=10, propagate=False, interval=0.01)
            return result

        def failure(task: Task, *args: object, **kwargs: object) -> None:
            before = len(transport.events)
            result = completed(task, *args, **kwargs)
            assert result.state == "FAILURE", (task.name, result.state)
            events = transport.events[before:]
            assert len(events) == 1, (task.name, events)
            event = events[0]
            assert event["tags"]["celery_task_id"] == result.id
            assert event["extra"] == {"celery-job": {"task_name": task.name}}
            assert event["exception"]["values"][-1]["mechanism"] == {
                "type": "celery",
                "handled": False,
            }
            assert event["exception"]["values"][-1]["stacktrace"]["frames"]
            assert "vars" not in json.dumps(event)
            assert marker not in json.dumps(event)
            assert not event.get("request")
            assert not event.get("user")
            assert not event.get("breadcrumbs")
            assert "celery_job" not in event.get("contexts", {})

        with start_worker(
            app, pool="solo", perform_ping_check=False, shutdown_timeout=10
        ):
            failure(private_failure, marker, data={"body": marker})
            assert completed(retry_then_success).state == "SUCCESS"
            assert len(transport.events) == 1

            with patch(
                "surf.models.UserSurfSpotPreferences.objects.filter",
                side_effect=RuntimeError(marker),
            ):
                failure(derive_all_weights)
            with patch(
                "users.models.CustomUser.objects.get", side_effect=RuntimeError(marker)
            ):
                failure(process_user_analytics, 1)
            with patch(
                "surf.models.SurfSpot.objects.all", side_effect=RuntimeError(marker)
            ):
                failure(update_spot_forecasts)

            prefs = [Mock(), Mock()]
            with (
                patch("surf.models.UserSurfSpotPreferences.objects.filter") as query,
                patch(
                    "surf.services.analytics.derive_spot_preferences",
                    side_effect=RuntimeError(marker),
                ) as derive,
            ):
                query.return_value.select_related.return_value = prefs
                failure(derive_all_preferences)
                assert derive.call_count == 2  # continue batch, capture only once

            with (
                patch(
                    "surf.models.SurfSpot.objects.get", return_value=Mock(name="spot")
                ),
                patch("weather.tasks.WeatherServiceManager") as service,
                patch.object(fetch_forecast_for_spot, "default_retry_delay", 0),
            ):
                service.return_value.fetch_and_save_forecast.side_effect = (
                    APIRequestFailedError(marker)
                )
                failure(fetch_forecast_for_spot, 1)
                assert service.return_value.fetch_and_save_forecast.call_count == 3

            with (
                patch(
                    "surf.models.SurfSpot.objects.get",
                    return_value=Mock(latitude=1, longitude=2),
                ),
                patch("weather.models.WeatherData.objects.filter") as weather,
                patch("weather.tasks.WeatherServiceManager") as service,
                patch.object(
                    fetch_historical_conditions_date_range, "default_retry_delay", 0
                ),
            ):
                weather.return_value.count.return_value = 0
                raw = service.return_value.historical_service.get_raw_data
                raw.side_effect = APIRequestFailedError(marker)
                failure(
                    fetch_historical_conditions_date_range,
                    1,
                    "2026-01-01",
                    "2026-01-01",
                )
                assert raw.call_count == 4  # one retry publication per attempt
                for expected in (QuotaExceededError, RateLimitExceededError):
                    raw.reset_mock(side_effect=True)
                    raw.side_effect = expected(marker)
                    failure(
                        fetch_historical_conditions_date_range,
                        1,
                        "2026-01-01",
                        "2026-01-01",
                    )
                    assert raw.call_count == 1
                before = len(transport.events)
                weather.return_value.count.return_value = 24
                result = completed(
                    fetch_historical_conditions_date_range,
                    1,
                    "2026-01-01",
                    "2026-01-01",
                )
                assert result.result["status"] == "skipped"
                assert len(transport.events) == before

            before = len(transport.events)
            with patch(
                "users.models.CustomUser.objects.get",
                side_effect=CustomUser.DoesNotExist,
            ):
                assert completed(process_user_analytics, 1).state == "SUCCESS"
            with patch(
                "surf.models.SurfSpot.objects.get", side_effect=SurfSpot.DoesNotExist
            ):
                assert completed(fetch_forecast_for_spot, 1).state == "SUCCESS"
            assert len(transport.events) == before

        sentry_sdk.flush()
        assert len(transport.events) == 9
        assert transport.item_types == ["event"] * 9


if __name__ == "__main__":
    run()
