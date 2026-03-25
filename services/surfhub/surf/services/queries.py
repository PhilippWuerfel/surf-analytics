"""Queryset builders and permission checks."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from django.db.models import Exists, OuterRef, Q, QuerySet

from ..models import SurfSession, SurfSpot, SurfSpotCheck, UserSurfSpotPreferences

if TYPE_CHECKING:
    from django.contrib.auth.models import AbstractUser


def visible_spots(user: AbstractUser) -> QuerySet:
    """Return queryset of spots visible to a user (own + public)."""
    return SurfSpot.objects.filter(Q(created_by=user) | Q(visibility="public"))


def can_view_spot(user: AbstractUser, spot: SurfSpot) -> bool:
    """Check if user can view a spot."""
    return spot.created_by == user or spot.visibility == "public"


def can_edit_spot(user: AbstractUser, spot: SurfSpot) -> bool:
    """Check if user can edit a spot."""
    if spot.visibility == "public":
        return user.is_staff
    return spot.created_by == user


def annotate_favorites(spots_qs: QuerySet, user: AbstractUser) -> QuerySet:
    """Annotate a spot queryset with is_favorite for the given user."""
    return spots_qs.annotate(
        is_favorite=Exists(
            UserSurfSpotPreferences.objects.filter(
                spot=OuterRef("pk"), user=user, is_favorite=True
            )
        )
    )


_SPOT_SORT_FIELDS = {
    "name",
    "-name",
    "region",
    "-region",
    "country",
    "-country",
    "created_at",
    "-created_at",
}

_SESSION_SORT_FIELDS = {
    "datetime",
    "-datetime",
    "surfspot__name",
    "-surfspot__name",
    "favorite",
    "-favorite",
    "personal_rating",
    "-personal_rating",
    "surf_condition_rating",
    "-surf_condition_rating",
}


def get_filtered_spots(user: AbstractUser, params: dict[str, str]) -> dict[str, Any]:
    """Filter, sort, and annotate spots based on request params.

    Returns dict with spots queryset, filter metadata, and dropdown options.
    """
    spots = visible_spots(user)

    name_filter = params.get("name", "")
    region_filter = params.get("region", "")
    country_filter = params.get("country", "")
    visibility_filter = params.get("visibility", "")
    sort_by = params.get("sort", "name")

    if name_filter:
        spots = spots.filter(name__icontains=name_filter)
    if region_filter:
        spots = spots.filter(region__icontains=region_filter)
    if country_filter:
        spots = spots.filter(country__icontains=country_filter)
    if visibility_filter == "private":
        spots = spots.filter(visibility="private", created_by=user)
    elif visibility_filter == "public":
        spots = spots.filter(visibility="public")

    if sort_by in _SPOT_SORT_FIELDS:
        spots = spots.order_by(sort_by)
    else:
        spots = spots.order_by("name")

    spots = annotate_favorites(spots, user)

    all_visible = visible_spots(user)
    all_regions = (
        all_visible.values_list("region", flat=True).distinct().order_by("region")
    )
    all_countries = (
        all_visible.values_list("country", flat=True).distinct().order_by("country")
    )

    is_filtered = bool(
        name_filter or region_filter or country_filter or visibility_filter
    )
    filtered_count = spots.count()
    total_spots = all_visible.count() if is_filtered else filtered_count

    return {
        "spots": spots,
        "filtered_count": filtered_count,
        "total_spots": total_spots,
        "all_regions": all_regions,
        "all_countries": all_countries,
        "current_filters": {
            "name": name_filter,
            "region": region_filter,
            "country": country_filter,
            "visibility": visibility_filter,
            "sort": sort_by,
        },
    }


def get_filtered_sessions(user: AbstractUser, params: dict[str, str]) -> dict[str, Any]:
    """Filter, sort, and paginate sessions based on request params.

    Returns dict with sessions queryset, filter metadata, and dropdown options.
    """
    sessions = SurfSession.objects.filter(user=user).select_related("surfspot")

    name_filter = params.get("name", "")
    surf_spot_filter = params.get("surf_spot", "")
    favorite_filter = params.get("favorite", "")
    sort_by = params.get("sort", "-datetime")

    if name_filter:
        sessions = sessions.filter(surfspot__name__icontains=name_filter)
    if surf_spot_filter:
        sessions = sessions.filter(surfspot__name__icontains=surf_spot_filter)
    if favorite_filter == "true":
        sessions = sessions.filter(favorite=True)
    elif favorite_filter == "false":
        sessions = sessions.filter(favorite=False)

    if sort_by in _SESSION_SORT_FIELDS:
        sessions = sessions.order_by(sort_by)
    else:
        sessions = sessions.order_by("-datetime")

    user_surf_spots = (
        SurfSpot.objects.filter(sessions__user=user).distinct().order_by("name")
    )

    is_filtered = bool(name_filter or surf_spot_filter or favorite_filter)
    filtered_count = sessions.count()
    total_sessions = (
        SurfSession.objects.filter(user=user).count() if is_filtered else filtered_count
    )

    # Spot check count for conditional section header
    spot_check_qs = SurfSpotCheck.objects.filter(user=user)
    if surf_spot_filter:
        spot_check_qs = spot_check_qs.filter(surfspot__name__icontains=surf_spot_filter)
    spot_check_count = spot_check_qs.count()

    return {
        "sessions": sessions,
        "filtered_count": filtered_count,
        "total_sessions": total_sessions,
        "spot_check_count": spot_check_count,
        "user_surf_spots": user_surf_spots,
        "current_filters": {
            "name": name_filter,
            "surf_spot": surf_spot_filter,
            "favorite": favorite_filter,
            "sort": sort_by,
        },
    }
