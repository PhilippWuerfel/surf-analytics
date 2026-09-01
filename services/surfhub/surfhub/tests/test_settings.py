"""Tests for environment-specific Django settings."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ImproperlyConfigured, ValidationError

from surfhub.settings.base import _envbool

SERVICE_ROOT = Path(__file__).resolve().parents[2]
REPOSITORY_ROOT = SERVICE_ROOT.parents[1]
SECURITY_ENV_VARS = {
    "CSRF_COOKIE_SECURE",
    "DEBUG",
    "EMAIL_USE_SSL",
    "EMAIL_USE_TLS",
    "SECURE_CONTENT_TYPE_NOSNIFF",
    "SECURE_SSL_REDIRECT",
    "SESSION_COOKIE_SECURE",
}


def _production_settings_process(
    *, secret_key: str | None, overrides: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["DJANGO_SETTINGS_MODULE"] = "surfhub.settings.production"
    for name in SECURITY_ENV_VARS:
        env.pop(name, None)

    if secret_key is None:
        env.pop("SECRET_KEY", None)
    else:
        env["SECRET_KEY"] = secret_key
    env.update(overrides or {})

    script = """
import json
from django.conf import settings

print(json.dumps({
    "csrf_cookie_secure": settings.CSRF_COOKIE_SECURE,
    "email_use_ssl": settings.EMAIL_USE_SSL,
    "email_use_tls": settings.EMAIL_USE_TLS,
    "hsts_include_subdomains": settings.SECURE_HSTS_INCLUDE_SUBDOMAINS,
    "hsts_preload": settings.SECURE_HSTS_PRELOAD,
    "hsts_seconds": settings.SECURE_HSTS_SECONDS,
    "proxy_ssl_header": settings.SECURE_PROXY_SSL_HEADER,
    "secure_content_type_nosniff": settings.SECURE_CONTENT_TYPE_NOSNIFF,
    "secure_ssl_redirect": settings.SECURE_SSL_REDIRECT,
    "session_cookie_secure": settings.SESSION_COOKIE_SECURE,
}))
"""
    return subprocess.run(  # noqa: S603 - trusted interpreter and static script
        [sys.executable, "-c", script],
        cwd=SERVICE_ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize("secret_key", [None, "", "   "])
def test_production_rejects_missing_or_blank_secret(secret_key: str | None) -> None:
    result = _production_settings_process(secret_key=secret_key)

    assert result.returncode != 0
    assert "SECRET_KEY environment variable is required" in result.stderr


def test_production_security_defaults() -> None:
    result = _production_settings_process(secret_key="production-test-secret")

    assert result.returncode == 0, result.stderr
    values = json.loads(result.stdout)
    assert values == {
        "csrf_cookie_secure": True,
        "email_use_ssl": False,
        "email_use_tls": True,
        "hsts_include_subdomains": True,
        "hsts_preload": True,
        "hsts_seconds": 31536000,
        "proxy_ssl_header": ["HTTP_X_FORWARDED_PROTO", "https"],
        "secure_content_type_nosniff": True,
        "secure_ssl_redirect": True,
        "session_cookie_secure": True,
    }


def test_production_security_flags_accept_explicit_false() -> None:
    result = _production_settings_process(
        secret_key="production-test-secret",
        overrides={
            "CSRF_COOKIE_SECURE": "off",
            "EMAIL_USE_SSL": "no",
            "EMAIL_USE_TLS": "0",
            "SECURE_CONTENT_TYPE_NOSNIFF": "false",
            "SECURE_SSL_REDIRECT": "false",
            "SESSION_COOKIE_SECURE": "0",
        },
    )

    assert result.returncode == 0, result.stderr
    values = json.loads(result.stdout)
    assert values["csrf_cookie_secure"] is False
    assert values["email_use_ssl"] is False
    assert values["email_use_tls"] is False
    assert values["secure_content_type_nosniff"] is False
    assert values["secure_ssl_redirect"] is False
    assert values["session_cookie_secure"] is False


def test_production_rejects_invalid_boolean() -> None:
    result = _production_settings_process(
        secret_key="production-test-secret",
        overrides={"SECURE_SSL_REDIRECT": "treu"},
    )

    assert result.returncode != 0
    assert "SECURE_SSL_REDIRECT must be one of" in result.stderr


@pytest.mark.parametrize("value", ["1", "true", "YES", " on "])
def test_envbool_accepts_true_values(
    monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    monkeypatch.setenv("TEST_BOOLEAN", value)
    assert _envbool("TEST_BOOLEAN") is True


@pytest.mark.parametrize("value", ["0", "false", "NO", " off "])
def test_envbool_accepts_false_values(
    monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    monkeypatch.setenv("TEST_BOOLEAN", value)
    assert _envbool("TEST_BOOLEAN", True) is False


def test_envbool_uses_default_when_absent(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("TEST_BOOLEAN", raising=False)
    assert _envbool("TEST_BOOLEAN", True) is True


def test_envbool_rejects_invalid_value(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TEST_BOOLEAN", "treu")
    with pytest.raises(ImproperlyConfigured, match="TEST_BOOLEAN must be one of"):
        _envbool("TEST_BOOLEAN", True)


def test_non_production_security_is_explicitly_disabled() -> None:
    from surfhub.settings import development, testing

    for module in (development, testing):
        assert module.SECURE_SSL_REDIRECT is False
        assert module.SESSION_COOKIE_SECURE is False
        assert module.CSRF_COOKIE_SECURE is False
        assert module.SECURE_HSTS_SECONDS == 0


def test_password_minimum_length_is_twelve() -> None:
    minimum_length = next(
        validator["OPTIONS"]["min_length"]
        for validator in settings.AUTH_PASSWORD_VALIDATORS
        if validator["NAME"].endswith("MinimumLengthValidator")
    )
    assert minimum_length == 12


@pytest.mark.parametrize(
    "password", ["Aa1!abcd", "Aa1!abcde", "Aa1!abcdef", "Aa1!abcdefg"]
)
def test_passwords_shorter_than_twelve_are_rejected(password: str) -> None:
    with pytest.raises(ValidationError, match="at least 12 characters"):
        validate_password(password)


def test_twelve_character_password_is_accepted() -> None:
    validate_password("Aa1!abcdefgh")


def test_nginx_emits_one_authoritative_hsts_header_per_tls_vhost() -> None:
    config = (REPOSITORY_ROOT / "nginx/prod/surfpulse.conf").read_text()
    header = (
        "add_header Strict-Transport-Security "
        '"max-age=31536000; includeSubDomains; preload" always;'
    )

    assert config.count(header) == 2
    assert config.count("proxy_hide_header Strict-Transport-Security;") == 2
    assert config.count('add_header X-Content-Type-Options "nosniff" always;') == 2
    assert config.count("proxy_hide_header X-Content-Type-Options;") == 2


def test_production_uv_commands_disable_implicit_sync() -> None:
    dockerfile = (SERVICE_ROOT / "Dockerfile").read_text()
    compose = (REPOSITORY_ROOT / "docker-compose.prod.yml").read_text()
    post_deploy = (REPOSITORY_ROOT / "scripts/post-deploy.sh").read_text()

    assert "uv run --no-sync python manage.py collectstatic" in dockerfile
    assert 'CMD ["uv", "run", "--no-sync", "gunicorn"' in dockerfile
    compose_commands = [
        line
        for line in compose.splitlines()
        if line.strip().startswith("command: uv run")
    ]
    post_deploy_commands = [
        line for line in post_deploy.splitlines() if "surfhub uv run" in line
    ]
    assert len(compose_commands) == 4
    assert all("--no-sync" in line for line in compose_commands)
    assert len(post_deploy_commands) == 4
    assert all("--no-sync" in line for line in post_deploy_commands)
