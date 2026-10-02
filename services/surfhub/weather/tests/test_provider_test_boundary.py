"""Verify provider-test selection and HTTP permissions without network access."""

from __future__ import annotations

from pathlib import Path

import pytest

pytest_plugins = ["pytester"]


@pytest.fixture
def provider_suite(
    pytester: pytest.Pytester, monkeypatch: pytest.MonkeyPatch
) -> pytest.Pytester:
    """Run the real boundary hooks against synthetic tests in an isolated process."""
    monkeypatch.setenv("PYTEST_DISABLE_PLUGIN_AUTOLOAD", "1")
    monkeypatch.delenv("PYTEST_ADDOPTS", raising=False)
    conftest = Path(__file__).resolve().parents[2] / "conftest.py"
    pytester.makeconftest(conftest.read_text())
    pytester.makeini(
        """
        [pytest]
        addopts = --strict-markers
        markers =
            integration: controlled service tests
            live_provider: explicitly opted-in provider tests
        """
    )
    pytester.makepyfile(
        """
        import pytest
        import requests

        @pytest.fixture(scope="session", autouse=True)
        def synthetic_transport():
            # Even a broken guard can never send a real request in this suite.
            def send(session, request, **kwargs):
                response = requests.Response()
                response.status_code = 200
                return response

            with pytest.MonkeyPatch.context() as patch:
                patch.setattr(requests.Session, "send", send)
                yield

        def test_ordinary_http_is_blocked():
            with pytest.raises(pytest.fail.Exception, match="Unexpected HTTP request"):
                requests.get("https://provider.invalid", timeout=1)

        @pytest.mark.integration
        def test_integration_http_is_blocked():
            with pytest.raises(pytest.fail.Exception, match="Unexpected HTTP request"):
                requests.get("https://provider.invalid", timeout=1)

        @pytest.mark.live_provider
        def test_live_http_is_allowed():
            assert requests.get("https://provider.invalid", timeout=1).status_code == 200
        """
    )
    return pytester


@pytest.mark.parametrize(
    ("args", "passed", "deselected", "exit_code"),
    [
        ([], 2, 1, pytest.ExitCode.OK),
        (["--run-live-providers"], 3, 0, pytest.ExitCode.OK),
        (["--run-live-providers", "-m", "live_provider"], 1, 2, pytest.ExitCode.OK),
        (["-m", "live_provider"], 0, 3, pytest.ExitCode.NO_TESTS_COLLECTED),
    ],
    ids=["default", "all", "live-only", "missing-opt-in"],
)
def test_live_selection_and_http_permissions(
    provider_suite: pytest.Pytester,
    args: list[str],
    passed: int,
    deselected: int,
    exit_code: pytest.ExitCode,
) -> None:
    result = provider_suite.runpytest_subprocess(*args, timeout=20)

    assert result.ret == exit_code
    result.assert_outcomes(passed=passed, deselected=deselected)


def test_opted_in_provider_failure_fails_the_run(
    provider_suite: pytest.Pytester,
) -> None:
    provider_suite.makepyfile(
        test_unavailable="""
        import pytest

        @pytest.mark.live_provider
        def test_provider_unavailable():
            raise RuntimeError("Provider unavailable; compatibility unverified")
        """
    )
    result = provider_suite.runpytest_subprocess(
        "--run-live-providers", "-m", "live_provider", timeout=20
    )

    assert result.ret == pytest.ExitCode.TESTS_FAILED
    result.assert_outcomes(passed=1, failed=1, deselected=2)
