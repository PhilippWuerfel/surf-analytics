from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

from surfhub.error_reporting import configure_sentry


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
    assert options["enable_logs"] is False


@pytest.mark.parametrize("entrypoint", ["django", "worker", "prefork"])
def test_production_error_capture_in_fresh_process(entrypoint: str) -> None:
    # Deliberately do not inherit application credentials, Sentry options, broker
    # overrides, or Django test settings from the parent environment.
    env = {
        "PATH": os.environ["PATH"],
        "DJANGO_SETTINGS_MODULE": "surfhub.settings.production",
        "SECRET_KEY": "synthetic-test-key-not-for-production",
        "SENTRY_DSN": "https://public@example.invalid/1",
        "CELERY_BROKER_URL": "memory://",
        "CELERY_RESULT_BACKEND": "cache+memory://",
    }
    result = subprocess.run(  # noqa: S603 — fixed local test module and entrypoints
        [
            sys.executable,
            "-m",
            "surfhub.tests.test_celery_error_reporting_probe",
            entrypoint,
        ],
        cwd=Path(__file__).resolve().parents[2],
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
