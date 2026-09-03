from unittest.mock import patch

from surfhub.error_reporting import configure_sentry


def test_sentry_is_disabled_without_dsn(monkeypatch):
    monkeypatch.delenv("SENTRY_DSN", raising=False)

    with patch("surfhub.error_reporting.sentry_sdk.init") as init:
        configure_sentry()

    init.assert_not_called()


def test_sentry_uses_privacy_conservative_configuration(monkeypatch):
    monkeypatch.setenv("SENTRY_DSN", "https://public@example.com/1")
    monkeypatch.setenv("SENTRY_ENVIRONMENT", "staging")
    monkeypatch.setenv("SENTRY_RELEASE", "v1.2.3")

    with patch("surfhub.error_reporting.sentry_sdk.init") as init:
        configure_sentry()

    options = init.call_args.kwargs
    assert options["dsn"] == "https://public@example.com/1"
    assert options["environment"] == "staging"
    assert options["release"] == "v1.2.3"
    assert options["send_default_pii"] is False
    assert options["max_request_body_size"] == "never"
    assert options["include_local_variables"] is False
    assert options["traces_sample_rate"] == 0

    logging = options["integrations"][0]
    assert logging._handler is None
    assert logging._breadcrumb_handler is None
