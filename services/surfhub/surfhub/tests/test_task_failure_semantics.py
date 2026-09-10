"""Focused eager task results; worker/SDK coverage is in test_error_reporting."""

from __future__ import annotations

from unittest.mock import Mock, patch

import pytest
from celery import Task
from django.db import OperationalError

from surf.models import SurfSpot
from surf.tasks import (
    derive_all_preferences,
    derive_all_weights,
    update_spot_session_stats,
    update_spot_session_stats_single,
)
from users.models import CustomUser
from users.tasks import (
    cleanup_inactive_users,
    process_user_analytics,
    send_user_notification,
)
from weather.tasks import update_spot_forecasts


@pytest.mark.parametrize(
    ("task", "args", "boundary"),
    [
        (update_spot_session_stats, (), "surf.models.SurfSession.objects.values_list"),
        (update_spot_session_stats_single, (1,), "surf.models.SurfSpot.objects.get"),
        (
            derive_all_preferences,
            (),
            "surf.models.UserSurfSpotPreferences.objects.filter",
        ),
        (derive_all_weights, (), "surf.models.UserSurfSpotPreferences.objects.filter"),
        (update_spot_forecasts, (), "surf.models.SurfSpot.objects.all"),
        (send_user_notification, (1, "system"), "users.models.CustomUser.objects.get"),
        (process_user_analytics, (1,), "users.models.CustomUser.objects.get"),
        (cleanup_inactive_users, (), "users.models.CustomUser.objects.filter"),
    ],
)
def test_database_failures_are_celery_failures(
    task: Task, args: tuple, boundary: str
) -> None:
    with patch(boundary, side_effect=OperationalError("synthetic database outage")):
        result = task.apply(args=args, throw=False)
    assert result.state == "FAILURE"
    assert isinstance(result.result, OperationalError)


def test_forecast_dispatch_failure_is_not_returned_as_success() -> None:
    with (
        patch("surf.models.SurfSpot.objects.all") as spots,
        patch(
            "weather.tasks.fetch_forecast_for_spot.apply_async",
            side_effect=RuntimeError("synthetic broker outage"),
        ) as publish,
    ):
        spots.return_value.values_list.return_value = [1, 2]
        result = update_spot_forecasts.apply(throw=False)
    assert result.state == "FAILURE"
    assert isinstance(result.result, RuntimeError)
    assert publish.call_count == 1


@pytest.mark.parametrize("notification_type", ["system", "surf_alert"])
def test_notification_helper_failure_propagates(notification_type: str) -> None:
    payload = Mock()
    payload.get.side_effect = RuntimeError("synthetic notification failure")
    with patch("users.models.CustomUser.objects.get", return_value=Mock()):
        result = send_user_notification.apply(
            args=(1, notification_type, payload), throw=False
        )
    assert result.state == "FAILURE"
    assert isinstance(result.result, RuntimeError)


@pytest.mark.parametrize("notification_type", ["system", "surf_alert"])
@pytest.mark.parametrize("payload", ["", [], 0])
def test_malformed_falsey_notification_payload_fails(
    notification_type: str, payload: object
) -> None:
    with patch("users.models.CustomUser.objects.get", return_value=Mock()):
        result = send_user_notification.apply(
            args=(1, notification_type, payload), throw=False
        )
    assert result.state == "FAILURE"
    assert isinstance(result.result, AttributeError)


@pytest.mark.parametrize("notification_type", ["system", "surf_alert"])
def test_optional_notification_payload_uses_defaults(notification_type: str) -> None:
    with patch("users.models.CustomUser.objects.get", return_value=Mock()):
        result = send_user_notification.apply(args=(1, notification_type), throw=False)
    assert result.state == "SUCCESS"
    assert result.result["status"] == "success"


@pytest.mark.parametrize(
    ("task", "args", "boundary", "missing"),
    [
        (
            update_spot_session_stats_single,
            (1,),
            "surf.models.SurfSpot.objects.get",
            SurfSpot.DoesNotExist,
        ),
        (
            send_user_notification,
            (1, "system"),
            "users.models.CustomUser.objects.get",
            CustomUser.DoesNotExist,
        ),
        (
            process_user_analytics,
            (1,),
            "users.models.CustomUser.objects.get",
            CustomUser.DoesNotExist,
        ),
    ],
)
def test_deleted_records_remain_non_failures(
    task: Task, args: tuple, boundary: str, missing: type[Exception]
) -> None:
    with patch(boundary, side_effect=missing):
        result = task.apply(args=args, throw=False)
    assert result.state == "SUCCESS"


def test_expected_user_business_returns_remain_non_failures() -> None:
    with (
        patch("users.models.CustomUser.objects.get", return_value=Mock()),
        patch("surf.models.SurfSession.objects.filter") as sessions,
    ):
        sessions.return_value.exists.return_value = False
        assert process_user_analytics(1)["status"] == "no_data"
        assert send_user_notification(1, "unknown")["status"] == "error"


def test_stats_batch_stops_at_first_failure() -> None:
    with (
        patch("surf.models.SurfSession.objects.values_list") as pairs,
        patch("surf.models.SurfSpot.objects.get", return_value=Mock()),
        patch("users.models.CustomUser.objects.get", return_value=Mock()),
        patch(
            "surf.tasks._collect_session_weather_stats",
            side_effect=[RuntimeError("synthetic failure"), {"stats": True}],
        ) as collect,
        patch("surf.tasks._compute_stats_defaults", return_value={}),
        patch("surf.models.SurfSpotSessionStats.objects.update_or_create") as save,
    ):
        pairs.return_value.distinct.return_value = [(1, 1), (2, 1)]
        result = update_spot_session_stats.apply(throw=False)
    assert result.state == "FAILURE"
    assert isinstance(result.result, RuntimeError)
    assert collect.call_count == 1
    save.assert_not_called()


def test_stats_batch_skips_missing_weather() -> None:
    with (
        patch("surf.models.SurfSession.objects.values_list") as pairs,
        patch("surf.models.SurfSpot.objects.get", return_value=Mock()),
        patch("users.models.CustomUser.objects.get", return_value=Mock()),
        patch("surf.tasks._collect_session_weather_stats", return_value=None),
    ):
        pairs.return_value.distinct.return_value = [(1, 1)]
        result = update_spot_session_stats.apply(throw=False)
    assert result.state == "SUCCESS"
    assert result.result["skipped_count"] == 1


@pytest.mark.parametrize(
    ("boundary", "missing"),
    [
        ("surf.models.SurfSpot.objects.get", SurfSpot.DoesNotExist),
        ("users.models.CustomUser.objects.get", CustomUser.DoesNotExist),
    ],
)
def test_stats_batch_does_not_hide_missing_selected_records(
    boundary: str, missing: type[Exception]
) -> None:
    with (
        patch("surf.models.SurfSession.objects.values_list") as pairs,
        patch("surf.models.SurfSpot.objects.get", return_value=Mock()),
        patch(boundary, side_effect=missing),
    ):
        pairs.return_value.distinct.return_value = [(1, 1)]
        result = update_spot_session_stats.apply(throw=False)
    assert result.state == "FAILURE"
    assert isinstance(result.result, missing)


def test_single_spot_does_not_hide_missing_selected_user() -> None:
    with (
        patch("surf.models.SurfSpot.objects.get", return_value=Mock()),
        patch("surf.models.SurfSession.objects.filter") as sessions,
        patch(
            "users.models.CustomUser.objects.get", side_effect=CustomUser.DoesNotExist
        ),
    ):
        sessions.return_value.values_list.return_value.distinct.return_value = [1]
        result = update_spot_session_stats_single.apply(args=(1,), throw=False)
    assert result.state == "FAILURE"
    assert isinstance(result.result, CustomUser.DoesNotExist)


def test_preference_batch_stops_at_first_failure() -> None:
    failed, successful = Mock(), Mock()
    with (
        patch("surf.models.UserSurfSpotPreferences.objects.filter") as prefs,
        patch(
            "surf.services.analytics.derive_spot_preferences",
            side_effect=[
                RuntimeError("synthetic failure"),
                {"best_swell_size_min": 1.0},
            ],
        ) as derive,
    ):
        prefs.return_value.select_related.return_value = [failed, successful]
        result = derive_all_preferences.apply(throw=False)
    assert result.state == "FAILURE"
    assert isinstance(result.result, RuntimeError)
    assert derive.call_count == 1
    successful.save.assert_not_called()
