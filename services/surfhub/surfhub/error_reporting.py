from __future__ import annotations

import os

import sentry_sdk
from sentry_sdk.integrations.logging import LoggingIntegration


def configure_sentry() -> None:
    """Enable privacy-conservative production error reporting when configured."""
    dsn = os.environ.get("SENTRY_DSN", "")
    if not dsn:
        return

    sentry_sdk.init(
        dsn=dsn,
        environment=os.environ.get("SENTRY_ENVIRONMENT", "production"),
        release=os.environ.get("SENTRY_RELEASE") or None,
        send_default_pii=False,
        max_request_body_size="never",
        include_local_variables=False,
        traces_sample_rate=0,
        integrations=[LoggingIntegration(level=None, event_level=None)],
    )
