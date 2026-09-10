from __future__ import annotations

import os

import sentry_sdk
from sentry_sdk.integrations.logging import LoggingIntegration


def _minimize_task_event(event: dict, hint: dict) -> dict:
    """Keep task identity and traceback, not payloads or provider error text."""
    job = event.get("extra", {}).get("celery-job")
    if job is None:
        return event

    # The SDK already redacts args/kwargs with send_default_pii=False. Keep only
    # the task name anyway; exception messages and HTTP/SQL breadcrumbs can also
    # contain notification content, coordinates, or provider credentials.
    event["extra"] = {"celery-job": {"task_name": job["task_name"]}}
    for key in ("request", "user", "breadcrumbs"):
        event.pop(key, None)
    event.get("contexts", {}).pop("celery_job", None)
    for exception in event.get("exception", {}).get("values", []):
        exception["value"] = "Task failed (message omitted for privacy)"
    return event


def configure_sentry() -> None:
    """Enable privacy-conservative production error reporting when configured."""
    dsn = os.environ.get("SENTRY_DSN", "")
    if not dsn:
        return

    sentry_sdk.init(
        dsn=dsn,
        send_default_pii=False,
        max_request_body_size="never",
        include_local_variables=False,
        enable_logs=False,
        before_send=_minimize_task_event,
        # Django and Celery auto-integrate; do not initialize again in workers or
        # capture task_failure signals (that would duplicate exception events).
        integrations=[
            LoggingIntegration(level=None, event_level=None, sentry_logs_level=None)
        ],
    )
