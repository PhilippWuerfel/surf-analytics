"""HTTP regressions for the shared shell and browser account components."""

from html.parser import HTMLParser

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.template.loader import render_to_string
from django.test import Client
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

pytestmark = pytest.mark.django_db
PASSWORD = "CurrentSurfPassword123!"  # noqa: S105 - isolated test credential
NEW_PASSWORD = "DifferentSurfPassword456!"  # noqa: S105 - isolated test credential


class Elements(HTMLParser):
    def __init__(self, response):
        super().__init__()
        self.elements = []
        self.feed(response.content.decode())

    def handle_starttag(self, tag, attrs):
        self.elements.append((tag, dict(attrs)))

    def matching(self, tag, **attrs):
        return [
            element
            for element_tag, element in self.elements
            if element_tag == tag
            and all(element.get(key) == value for key, value in attrs.items())
        ]


@pytest.fixture
def account():
    return get_user_model().objects.create_user(
        email="shell@example.com", password=PASSWORD, email_verified=True
    )


@pytest.mark.parametrize(
    ("name", "heading"),
    [
        ("login", "Sign in to your account"),
        ("signup", "Create your account"),
        ("resend_verification", "Resend Verification Email"),
        ("password_reset", "Reset your password"),
        ("password_reset_done", "Check your email"),
        ("password_reset_complete", "Password reset complete"),
    ],
)
def test_public_account_pages_keep_shell_and_states(client, name, heading):
    response = client.get(reverse(f"users:{name}"))
    assert response.status_code == 200
    html = response.content.decode()
    assert heading in html
    assert "<footer" in html
    assert "shell-mobile-tab" not in html
    assert "<c-ui." not in html
    assert "data-variant=" in html
    for url in (
        "/accounts/login/",
        "/accounts/signup/",
        "/about/",
        "/imprint/",
        "/privacy/",
    ):
        assert Elements(response).matching("a", href=url)


def test_shell_controls_isolate_hostile_parent_context(account):
    html = render_to_string(
        "base.html",
        {
            "user": account,
            "nav_active": "spots",
            "type": "reset",
            "variant": "destructive",
            "href": "/untrusted-parent/",
            "class": "untrusted-parent-class",
            "csrf_token": "explicit-shell-token",
        },
    )
    assert 'type="reset"' not in html
    assert "/untrusted-parent/" not in html
    assert "untrusted-parent-class" not in html
    assert 'data-variant="destructive"' not in html
    assert html.count('value="explicit-shell-token"') == 2
    assert html.count('data-active="true"') == 2
    assert html.count('type="submit"') == 2


def test_login_errors_success_and_csrf(account):
    client = Client(enforce_csrf_checks=True)
    url = reverse("users:login")
    response = client.get(url)
    elements = Elements(response)
    assert elements.matching("input", name="username", autocomplete="username")
    assert elements.matching("input", name="password", autocomplete="current-password")
    token = elements.matching("input", name="csrfmiddlewaretoken")[0]["value"]
    assert (
        client.post(url, {"username": account.email, "password": PASSWORD}).status_code
        == 403
    )
    response = client.post(
        url,
        {"username": account.email, "password": "wrong", "csrfmiddlewaretoken": token},
    )
    assert response.status_code == 200
    assert Elements(response).matching(
        "div", role="alert", **{"data-variant": "danger"}
    )
    assert Elements(response).matching("input", name="username", value=account.email)
    response = client.post(
        url,
        {"username": account.email, "password": PASSWORD, "csrfmiddlewaretoken": token},
    )
    assert response.status_code == 302
    assert client.session["_auth_user_id"] == str(account.pk)


def test_settings_shell_errors_save_and_logout(client, account):
    url = reverse("users:settings")
    assert client.get(url).status_code == 302
    client.force_login(account)
    response = client.get(url)
    html = response.content.decode()
    assert "<footer" not in html
    assert 'x-on:click="accountOpen = !accountOpen"' in html
    assert '@click="open = !open"' in html
    assert 'x-show="accountOpen"' in html
    assert 'x-show="open"' in html
    assert html.count("shell-desktop-link") == 4
    assert html.count("shell-mobile-tab") == 4
    elements = Elements(response)
    assert (
        len(elements.matching("form", method="post", action=reverse("users:logout")))
        == 2
    )
    assert len(elements.matching("input", name="csrfmiddlewaretoken")) == 3
    for name in ("home", "spot_list", "spot_map", "plan", "session_list"):
        assert elements.matching("a", href=reverse(f"surf:{name}"))
    assert account.email in html
    assert "Email address cannot be changed for security reasons" in html

    response = client.post(
        reverse("users:settings"),
        {
            "first_name": "Bound name",
            "preferred_units": "invalid",
            "preferred_wind_speed_unit": "invalid",
        },
    )
    assert response.status_code == 200
    assert Elements(response).matching("input", name="first_name", value="Bound name")
    assert "Select a valid choice" in response.content.decode()
    response = client.post(
        reverse("users:settings"),
        {
            "first_name": "Saved",
            "last_name": "Surfer",
            "preferred_units": "imperial",
            "preferred_wind_speed_unit": "knots",
        },
    )
    assert response.status_code == 302
    account.refresh_from_db()
    assert account.first_name == "Saved"
    assert account.preferred_units == "imperial"
    assert account.preferred_wind_speed_unit == "knots"
    assert (
        "Settings updated successfully!"
        in client.get(reverse("users:settings")).content.decode()
    )
    assert client.get(reverse("users:logout")).status_code == 405
    assert client.post(reverse("users:logout")).status_code == 302
    assert "_auth_user_id" not in client.session


@pytest.mark.parametrize(
    ("name", "authenticated"),
    [
        ("signup", False),
        ("resend_verification", False),
        ("password_reset", False),
        ("settings", True),
        ("password_change", True),
        ("logout", True),
    ],
)
def test_account_posts_require_csrf(account, name, authenticated):
    client = Client(enforce_csrf_checks=True)
    if authenticated:
        client.force_login(account)
    url = reverse(f"users:{name}")
    if name != "logout":
        response = client.get(url)
        assert response.status_code == 200
        assert Elements(response).matching("input", name="csrfmiddlewaretoken")
    assert client.post(url, {}).status_code == 403


def test_signup_bound_errors_verification_and_inactive_login(client):
    url = reverse("users:signup")
    response = client.post(
        url,
        {
            "signup-email": "bad",
            "signup-first_name": "Bound",
            "signup-password1": "short",
            "signup-password2": "mismatch",
        },
    )
    assert response.status_code == 200
    assert Elements(response).matching("input", name="signup-first_name", value="Bound")
    assert Elements(response).matching("ul", role="alert", id="id_signup-email_error")
    assert not get_user_model().objects.exists()
    response = client.post(
        url,
        {
            "signup-email": "new-shell@example.com",
            "signup-password1": PASSWORD,
            "signup-password2": PASSWORD,
            "signup-preferred_units": "metric",
        },
        follow=True,
    )
    assert "Account created!" in response.content.decode()
    user = get_user_model().objects.get(email="new-shell@example.com")
    assert not user.is_active
    assert not user.email_verified
    assert len(mail.outbox) == 1
    response = client.post(
        reverse("users:login"), {"username": user.email, "password": PASSWORD}
    )
    assert response.status_code == 200
    assert "_auth_user_id" not in client.session
    response = client.get(
        reverse("users:verify_email", args=[user.email_verification_token]), follow=True
    )
    assert "Email verified successfully!" in response.content.decode()
    user.refresh_from_db()
    assert user.is_active
    assert user.email_verified
    response = client.get(reverse("users:verify_email", args=["invalid"]), follow=True)
    assert "Invalid or expired verification link." in response.content.decode()
    assert 'data-variant="danger"' in response.content.decode()


def test_resend_validation_and_confirmation(client):
    url = reverse("users:resend_verification")
    response = client.get(url)
    assert Elements(response).matching(
        "input", name="email", type="email", required=None
    )
    assert client.post(url, {}, follow=True).status_code == 200
    response = client.post(url, {"email": "unknown@example.com"})
    assert "No account found" in response.content.decode()
    user = get_user_model().objects.create_user(
        email="inactive@example.com", password=PASSWORD, is_active=False
    )
    response = client.post(url, {"email": user.email}, follow=True)
    assert "Verification email sent!" in response.content.decode()
    assert len(mail.outbox) == 1
    user.refresh_from_db()
    assert user.email_verification_token
    assert not user.is_active


def test_password_change_validation_success_and_session(client, account):
    url = reverse("users:password_change")
    assert client.get(url).status_code == 302
    client.force_login(account)
    response = client.get(url)
    assert "at least 12 characters" in response.content.decode()
    assert Elements(response).matching(
        "input", name="old_password", autocomplete="current-password"
    )
    response = client.post(
        url,
        {
            "old_password": "wrong",
            "new_password1": NEW_PASSWORD,
            "new_password2": NEW_PASSWORD,
        },
    )
    assert response.status_code == 200
    assert "Your old password was entered incorrectly" in response.content.decode()
    response = client.post(
        url,
        {
            "old_password": PASSWORD,
            "new_password1": NEW_PASSWORD,
            "new_password2": NEW_PASSWORD,
        },
        follow=True,
    )
    assert "Password changed successfully" in response.content.decode()
    assert client.session["_auth_user_id"] == str(account.pk)
    account.refresh_from_db()
    assert account.check_password(NEW_PASSWORD)


def test_password_reset_errors_email_confirm_and_completion(client, account):
    url = reverse("users:password_reset")
    page = client.get(url)
    assert '<label for="id_email">Email Address</label>' in page.content.decode()
    response = client.post(url, {"email": "bad"})
    assert response.status_code == 200
    assert Elements(response).matching("ul", role="alert", id="id_email_error")
    response = client.post(url, {"email": account.email}, follow=True)
    assert "Check your email" in response.content.decode()
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == [account.email]
    uid = urlsafe_base64_encode(force_bytes(account.pk))
    token = default_token_generator.make_token(account)
    response = client.get(
        reverse("users:password_reset_confirm", args=[uid, "invalid"])
    )
    assert "invalid or has expired" in response.content.decode()
    response = client.get(reverse("users:password_reset_confirm", args=[uid, token]))
    assert response.status_code == 302
    confirm_url = response.url
    response = client.get(confirm_url)
    assert Elements(response).matching(
        "input", name="new_password1", autocomplete="new-password"
    )
    response = client.post(
        confirm_url, {"new_password1": NEW_PASSWORD, "new_password2": "mismatch"}
    )
    assert "The two password fields" in response.content.decode()
    response = client.post(
        confirm_url,
        {"new_password1": NEW_PASSWORD, "new_password2": NEW_PASSWORD},
        follow=True,
    )
    assert "Password reset complete" in response.content.decode()
    account.refresh_from_db()
    assert account.check_password(NEW_PASSWORD)
