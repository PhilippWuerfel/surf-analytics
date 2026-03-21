import logging
import os

from django.conf import settings
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver

logger = logging.getLogger(__name__)


def _tide_model_dir_exists():
    """Check if FES2022b model directory is available."""
    model_dir = getattr(settings, "TIDE_MODEL_DIR", "/data/fes2022b")
    return os.path.isdir(model_dir)


@receiver(pre_save, sender="surf.SurfSpot")
def track_coordinate_change(sender, instance, **kwargs):
    """Track whether coordinates changed before save commits."""
    if not instance.pk:
        return

    try:
        from surf.models import SurfSpot

        old = SurfSpot.objects.only("latitude", "longitude").get(pk=instance.pk)
        instance._coordinates_changed = float(old.latitude) != float(
            instance.latitude
        ) or float(old.longitude) != float(instance.longitude)
    except SurfSpot.DoesNotExist:
        instance._coordinates_changed = False


@receiver(post_save, sender="surf.SurfSpot")
def trigger_tide_extraction(sender, instance, created, **kwargs):
    """Extract tide constituents when a spot is created or coordinates change."""
    if not _tide_model_dir_exists():
        return

    from weather.tasks import extract_tide_for_spot

    if created:
        logger.info("New spot %s — dispatching tide extraction", instance.name)
        extract_tide_for_spot.delay(instance.id)
        return

    if getattr(instance, "_coordinates_changed", False):
        logger.info(
            "Coordinates changed for %s — dispatching tide extraction",
            instance.name,
        )
        extract_tide_for_spot.delay(instance.id)


@receiver(post_save, sender="surf.SurfSession")
@receiver(post_save, sender="surf.SurfSpotCheck")
def backfill_tide_on_log_save(sender, instance, **kwargs):
    """Compute historical tide data when a session or check is saved."""
    from weather.models import TideConstituent

    if not TideConstituent.objects.filter(surfspot_id=instance.surfspot_id).exists():
        return

    from weather.tasks import compute_tide_for_date

    date_str = instance.datetime.date().isoformat()
    compute_tide_for_date.delay(instance.surfspot_id, date_str)
