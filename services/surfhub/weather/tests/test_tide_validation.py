"""Tiny real NetCDF boundaries; never substitute a partial successful extraction."""

from __future__ import annotations

import math
from datetime import UTC, datetime
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest
import xarray as xr
from django.core.management import call_command
from django.core.management.base import CommandError

from surf.models import SurfSpot
from weather.models import TideConstituent, TidePrediction
from weather.tasks import extract_tide_for_spot
from weather.tide import TideModelError, extract_constituents

# FES2022b ocean_tide_extrapolated inventory, not generated from production code.
CONSTITUENTS = """
2n2 eps2 j1 k1 k2 l2 lambda2 m2 m3 m4 m6 m8 mf mks2 mm mn4 ms4 msf
msqm mtm mu2 n2 n4 nu2 o1 p1 q1 r2 s1 s2 s4 sa ssa t2
""".split()
LAT, LON = 38.9626, -9.4195


def write_constituent(
    path: Path, amplitude: float = 0.0, phase: float = 0.0, units: str = "cm"
) -> None:
    ds = xr.Dataset(
        {
            "amplitude": (("lat", "lon"), np.full((3, 3), amplitude), {"units": units}),
            "phase": (("lat", "lon"), np.full((3, 3), phase), {"units": "degrees"}),
        },
        coords={"lat": [38.5, 39.0, 39.5], "lon": [350.0, 350.5, 351.0]},
    )
    ds.to_netcdf(path)


@pytest.fixture
def model_dir(tmp_path: Path, settings) -> Path:
    for name in CONSTITUENTS:
        write_constituent(
            tmp_path / f"{name}_fes2022.nc", amplitude=100.0 if name == "m2" else 0.0
        )
    settings.TIDE_MODEL_DIR = str(tmp_path)
    return tmp_path


def test_extract_complete_dataset(model_dir: Path) -> None:
    constants = extract_constituents(LAT, LON, model_dir)
    assert set(constants) == set(CONSTITUENTS)
    assert constants["m2"] == pytest.approx([100.0, 0.0])


def test_signed_phase_is_valid(model_dir: Path) -> None:
    write_constituent(model_dir / "m3_fes2022.nc", 1.0, -90.0)
    constants = extract_constituents(LAT, LON, model_dir)
    assert constants["m3"] == pytest.approx([0.0, 1.0], abs=1e-12)


def test_missing_m2_rejected_before_opening_files(model_dir: Path) -> None:
    (model_dir / "m2_fes2022.nc").unlink()
    with patch("weather.tide.xr.open_dataset") as opened:
        with pytest.raises(TideModelError, match="m2_fes2022.nc"):
            extract_constituents(LAT, LON, model_dir)
    opened.assert_not_called()


def test_wrong_name_is_not_a_complete_dataset(model_dir: Path) -> None:
    (model_dir / "m2_fes2022.nc").rename(model_dir / "unknown_fes2022.nc")
    with pytest.raises(TideModelError, match="m2_fes2022.nc"):
        extract_constituents(LAT, LON, model_dir)


@pytest.mark.parametrize(
    ("amplitude", "phase", "units"),
    [
        (math.inf, 0.0, "cm"),
        (-1.0, 0.0, "cm"),
        (1.0, math.inf, "cm"),
        (1.0, math.nan, "cm"),
        (1.0, 0.0, "m"),
        (math.nan, math.nan, "cm"),
    ],
)
def test_invalid_or_partial_extraction_rejected(
    model_dir: Path, amplitude: float, phase: float, units: str
) -> None:
    write_constituent(model_dir / "m2_fes2022.nc", amplitude, phase, units)
    with pytest.raises(TideModelError, match="m2"):
        extract_constituents(LAT, LON, model_dir)


@pytest.fixture
def stored_spot(db) -> SurfSpot:
    # Isolate the creation signal, not the task/extractor exercised below.
    with patch("weather.tasks.extract_tide_for_spot.delay"):
        spot = SurfSpot.objects.create(
            name="Public reference fixture", country="PT", latitude=LAT, longitude=LON
        )
    TideConstituent.objects.create(
        surfspot=spot,
        data={name: [100.0 if name == "m2" else 0.0, 0.0] for name in CONSTITUENTS},
    )
    TidePrediction.objects.create(
        surfspot=spot, datetime=datetime(2026, 3, 17, tzinfo=UTC), height=1.0
    )
    return spot


@pytest.mark.parametrize(
    "failure", ["missing", "empty", "invalid", "corrupt", "partial"]
)
def test_failed_extraction_preserves_stored_data(
    model_dir: Path, stored_spot: SurfSpot, failure: str
) -> None:
    before = TideConstituent.objects.values().get(surfspot=stored_spot)
    predictions = list(TidePrediction.objects.values())
    m2 = model_dir / "m2_fes2022.nc"
    if failure == "missing":
        m2.unlink()
    elif failure == "empty":
        for path in model_dir.iterdir():
            path.unlink()
    elif failure == "invalid":
        write_constituent(m2, -1.0)
    elif failure == "partial":
        write_constituent(m2, math.nan, math.nan)
    else:
        m2.write_text("not a NetCDF file")

    with patch("weather.tasks.compute_tide_for_spot.delay") as compute:
        with pytest.raises(TideModelError, match="FES2022b"):
            extract_tide_for_spot(stored_spot.pk)
    assert TideConstituent.objects.values().get(surfspot=stored_spot) == before
    assert list(TidePrediction.objects.values()) == predictions
    compute.assert_not_called()


def test_invalid_dataset_is_a_task_failure_without_retry(
    model_dir: Path, stored_spot: SurfSpot
) -> None:
    (model_dir / "m2_fes2022.nc").unlink()
    with patch("weather.tasks.extract_tide_for_spot.retry") as retry:
        result = extract_tide_for_spot.apply(args=[stored_spot.pk], throw=False)
    assert result.state == "FAILURE"
    assert isinstance(result.result, TideModelError)
    assert "m2_fes2022.nc" in str(result.result)
    retry.assert_not_called()


def test_no_geographic_coverage_skips_without_overwrite(
    model_dir: Path, stored_spot: SurfSpot
) -> None:
    for name in CONSTITUENTS:
        write_constituent(model_dir / f"{name}_fes2022.nc", math.nan, math.nan)
    before = TideConstituent.objects.values().get(surfspot=stored_spot)
    with patch("weather.tasks.compute_tide_for_spot.delay") as compute:
        result = extract_tide_for_spot(stored_spot.pk)
    assert result["status"] == "skipped"
    assert result["reason"] == "no_coverage"
    assert TideConstituent.objects.values().get(surfspot=stored_spot) == before
    compute.assert_not_called()


def test_valid_extraction_stores_and_dispatches(
    model_dir: Path, stored_spot: SurfSpot
) -> None:
    write_constituent(model_dir / "m2_fes2022.nc", 90.0)
    with patch("weather.tasks.compute_tide_for_spot.delay") as compute:
        result = extract_tide_for_spot(stored_spot.pk)
    assert result["status"] == "success"
    assert result["constituents"] == 34
    assert TideConstituent.objects.get(surfspot=stored_spot).data["m2"] == [90.0, 0.0]
    compute.assert_called_once_with(stored_spot.pk)


def test_check_tide_model_runs_real_extraction_and_prediction_without_db(
    model_dir: Path,
) -> None:
    # No db marker: pytest-django rejects ANY DB access, including setup checks.
    output = StringIO()
    call_command("check_tide_model", stdout=output)
    assert "34 constituents" in output.getvalue()
    assert "passed" in output.getvalue()


def test_check_tide_model_fails_on_missing_dataset(tmp_path: Path, settings) -> None:
    settings.TIDE_MODEL_DIR = str(tmp_path / "absent")
    with pytest.raises(CommandError, match="FES2022b"):
        call_command("check_tide_model")


def test_check_tide_model_fails_on_unreadable_file(model_dir: Path) -> None:
    # Simulate an OS permission denial without depending on the test user's UID.
    with patch("weather.tide.xr.open_dataset", side_effect=PermissionError("denied")):
        with pytest.raises(CommandError, match="readability"):
            call_command("check_tide_model")


def test_check_tide_model_fails_without_coverage(model_dir: Path) -> None:
    for name in CONSTITUENTS:
        write_constituent(model_dir / f"{name}_fes2022.nc", math.nan, math.nan)
    with pytest.raises(CommandError, match="coverage"):
        call_command("check_tide_model")


@pytest.mark.parametrize("height", [math.nan, math.inf, 50.0, 0.0])
def test_check_tide_model_rejects_bad_predictions(
    model_dir: Path, height: float
) -> None:
    # Explicit faulty predictor boundary: constant output must not pass either.
    with patch(
        "weather.management.commands.check_tide_model.predict_tide_heights"
    ) as predict:
        predict.return_value = [{"height": height}] * 145
        with pytest.raises(CommandError, match="prediction"):
            call_command("check_tide_model")
