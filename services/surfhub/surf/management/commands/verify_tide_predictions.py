from collections import defaultdict
from datetime import UTC, datetime, timedelta

from django.core.management.base import BaseCommand, CommandError

from surf.models import SurfSpot
from weather.models import TideConstituent, TidePrediction
from weather.tasks import _get_log_spot_dates, has_full_tide_day
from weather.tide import predict_tide_heights

HEIGHT_TOLERANCE_M = 1e-6  # recomputation is deterministic; any real drift is larger


def _date_runs(dates):
    """Group sorted dates into runs of consecutive days."""
    runs = []
    for d in sorted(dates):
        if runs and d - runs[-1][-1] == timedelta(days=1):
            runs[-1].append(d)
        else:
            runs.append([d])
    return runs


def _expected_predictions(constituents, dates):
    """Predict {datetime: (height, is_high, is_low)} covering ``dates``.

    Each run of consecutive dates is predicted with one day of padding on both
    sides, so extremes near midnight are detected as in any stored run.
    """
    expected = {}
    for run in _date_runs(dates):
        start = datetime(run[0].year, run[0].month, run[0].day, tzinfo=UTC)
        for p in predict_tide_heights(
            constituents, start - timedelta(days=1), days=len(run) + 2
        ):
            expected[p["datetime"]] = (p["height"], p["is_high"], p["is_low"])
    return expected


def _stale_rows(spot, constituents):
    """Return stored predictions that the current constants do not produce."""
    rows = list(
        TidePrediction.objects.filter(surfspot=spot).values_list(
            "datetime", "height", "is_high", "is_low"
        )
    )
    if not rows:
        return []

    expected = _expected_predictions(constituents, {r[0].date() for r in rows})
    stale = []
    for dt, height, is_high, is_low in rows:
        exp = expected.get(dt)
        if exp is None or abs(exp[0] - height) > HEIGHT_TOLERANCE_M:
            stale.append(dt)
        # A one-day run cannot detect an extreme on its edge grid point, so a
        # grid row may lack a flag; a flag the constants do not produce is stale.
        elif (is_high and not exp[1]) or (is_low and not exp[2]):
            stale.append(dt)
    return stale


class Command(BaseCommand):
    """Verify stored tide predictions against the current constituents."""

    help = (
        "Check that every stored tide prediction is reproduced by the spot's "
        "current constituents and that session and spot-check dates have a "
        "full day of predictions. Exits non-zero if anything is stale or missing."
    )

    def add_arguments(self, parser):
        """Add command arguments."""
        parser.add_argument("--spot-id", type=int, help="Verify a single spot")
        parser.add_argument(
            "--extracted-since",
            type=datetime.fromisoformat,
            help=(
                "ISO timestamp with offset, e.g. 2026-11-13T10:00+00:00; "
                "report constituents extracted before it as stale"
            ),
        )

    def handle(self, *args, **options):
        """Report stale constituents, stale predictions and missing dates."""
        since = options["extracted_since"]
        if since is not None and since.tzinfo is None:
            raise CommandError("--extracted-since needs an explicit UTC offset")

        constants = TideConstituent.objects.select_related("surfspot")
        if options["spot_id"]:
            if not SurfSpot.objects.filter(id=options["spot_id"]).exists():
                raise CommandError(f"Spot {options['spot_id']} not found")
            constants = constants.filter(surfspot_id=options["spot_id"])

        log_dates = defaultdict(set)
        for spot_id, d in _get_log_spot_dates():
            log_dates[spot_id].add(d)

        problems = 0
        checked = 0
        for tc in constants.order_by("surfspot_id"):
            spot = tc.surfspot
            checked += 1
            label = f"{spot.name} (id={spot.id})"

            if since is not None and tc.extracted_at < since:
                problems += 1
                self.stdout.write(
                    f"{label}: constituents extracted {tc.extracted_at:%Y-%m-%d %H:%M} "
                    "UTC, before --extracted-since"
                )

            stale = _stale_rows(spot, tc.data)
            if stale:
                problems += 1
                self.stdout.write(
                    f"{label}: {len(stale)} stale predictions "
                    f"({min(stale):%Y-%m-%d %H:%M} to {max(stale):%Y-%m-%d %H:%M} UTC)"
                )

            missing = sorted(
                d for d in log_dates[spot.id] if not has_full_tide_day(spot.id, d)
            )
            if missing:
                problems += 1
                self.stdout.write(
                    f"{label}: {len(missing)} session/check dates without a "
                    f"full day of predictions (first {missing[0]}, last {missing[-1]})"
                )

        if problems:
            raise CommandError(
                f"{problems} tide problems across {checked} spots with constituents"
            )
        self.stdout.write(f"OK: {checked} spots with constituents verified")
