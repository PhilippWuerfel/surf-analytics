"""Queryset builders and permission checks."""

from django.db.models import Exists, OuterRef, Q

from ..models import SurfSpot, UserSurfSpotPreferences


def visible_spots(user):
    """Return queryset of spots visible to a user (own + public)."""
    return SurfSpot.objects.filter(Q(created_by=user) | Q(visibility="public"))


def can_view_spot(user, spot):
    """Check if user can view a spot."""
    return spot.created_by == user or spot.visibility == "public"


def can_edit_spot(user, spot):
    """Check if user can edit a spot."""
    if spot.visibility == "public":
        return user.is_staff
    return spot.created_by == user


def annotate_favorites(spots_qs, user):
    """Annotate a spot queryset with is_favorite for the given user."""
    return spots_qs.annotate(
        is_favorite=Exists(
            UserSurfSpotPreferences.objects.filter(
                spot=OuterRef("pk"), user=user, is_favorite=True
            )
        )
    )
