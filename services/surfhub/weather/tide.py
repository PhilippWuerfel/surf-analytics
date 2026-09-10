import cmath
import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pyTMD.predict
import xarray as xr
from scipy.interpolate import RegularGridInterpolator

logger = logging.getLogger(__name__)

_EPOCH_1992 = datetime(1992, 1, 1, 0, 0, 0, tzinfo=UTC)
_CROP_BUFFER = 1.0  # degrees around spot for geographic subsetting


FES_CONSTITUENTS = frozenset(
    "2n2 eps2 j1 k1 k2 l2 lambda2 m2 m3 m4 m6 m8 mf mks2 mm mn4 ms4 msf "
    "msqm mtm mu2 n2 n4 nu2 o1 p1 q1 r2 s1 s2 s4 sa ssa t2".split()
)


class TideModelError(ValueError):
    """The configured FES dataset is incomplete, unreadable or invalid."""


class TideNoCoverageError(ValueError):
    """All constituents lack coverage at this location; not a dataset failure."""


def extract_constituents(
    lat: float, lon: float, model_dir: str | Path
) -> dict[str, list[float]]:
    """Extract FES2022b harmonic constants for a single lat/lon.

    Loads each constituent file individually with geographic subsetting
    to keep memory under 5 MB. Returns dict for JSON serialization.

    Returns all 34 constants: {constituent_name: [real_part, imag_part], ...}.
    Raises TideModelError rather than returning a partial/invalid result.
    Fully masked locations raise TideNoCoverageError for per-spot handling.
    """
    lon_360 = lon % 360
    directory = Path(model_dir)
    expected = {f"{name}_fes2022.nc" for name in FES_CONSTITUENTS}
    if not directory.is_dir():
        raise TideModelError(
            f"FES2022b directory unavailable: {directory}. Check TIDE_MODEL_DIR and the read-only mount."
        )
    actual = {path.name for path in directory.glob("*_fes2022.nc")}
    if actual != expected:
        raise TideModelError(
            f"FES2022b file inventory invalid in {directory}: "
            f"missing={sorted(expected - actual)}, unexpected={sorted(actual - expected)}. "
            "Install all 34 ocean_tide_extrapolated constituent files."
        )

    constants = {}
    for cons_name in sorted(FES_CONSTITUENTS):
        path = directory / f"{cons_name}_fes2022.nc"
        try:
            with xr.open_dataset(path) as ds:
                if (
                    ds["amplitude"].attrs.get("units") != "cm"
                    or ds["phase"].attrs.get("units") != "degrees"
                ):
                    raise ValueError("expected amplitude in cm and phase in degrees")
                subset = ds.sel(
                    lat=slice(lat - _CROP_BUFFER, lat + _CROP_BUFFER),
                    lon=slice(lon_360 - _CROP_BUFFER, lon_360 + _CROP_BUFFER),
                ).load()

            if not subset.lat.size or not subset.lon.size:
                continue
            amp_interp = RegularGridInterpolator(
                (subset.lat.values, subset.lon.values),
                subset["amplitude"].values,
                bounds_error=False,
                fill_value=np.nan,
            )
            phase_interp = RegularGridInterpolator(
                (subset.lat.values, subset.lon.values),
                subset["phase"].values,
                bounds_error=False,
                fill_value=np.nan,
            )

            a = float(amp_interp(np.array([[lat, lon_360]]))[0])
            p = float(phase_interp(np.array([[lat, lon_360]]))[0])

            if np.isnan(a) and np.isnan(p):
                continue
            # FES includes signed phase angles; only finiteness is required.
            if not np.isfinite(a) or not np.isfinite(p) or a < 0:
                raise ValueError(
                    "expected finite phase and finite nonnegative amplitude"
                )

            c = a * cmath.exp(-1j * p * cmath.pi / 180)
            if not np.isfinite(c.real) or not np.isfinite(c.imag):
                raise ValueError("derived harmonic constant is not finite")
            constants[cons_name] = [c.real, c.imag]
        except (OSError, ValueError, KeyError) as exc:
            raise TideModelError(
                f"FES2022b constituent {path.name} could not be extracted: {exc}. "
                "Check file readability and dataset contents."
            ) from exc

    if not constants:
        raise TideNoCoverageError(f"No FES2022b coverage at ({lat:.4f}, {lon:.4f})")
    if constants.keys() != FES_CONSTITUENTS:
        raise TideModelError(
            "FES2022b extraction has partial coverage; missing valid values for "
            f"{sorted(FES_CONSTITUENTS - constants.keys())} at ({lat:.4f}, {lon:.4f}). "
            "Check dataset coverage; no constants were stored."
        )

    logger.info("Extracted %d constituents for (%.4f, %.4f)", len(constants), lat, lon)
    return constants


def predict_tide_heights(constituents_dict, start_utc, days=8, resolution_min=10):
    """Predict tide heights from pre-extracted harmonic constants.

    Pure math — no file I/O, no netCDF. Uses pyTMD.predict.time_series().
    Extremes are refined to 1-min precision via a second pass.

    Returns: list of dicts [{datetime, height, is_high, is_low}, ...]
             sorted by datetime. Includes 10-min grid points plus
             injected 1-min refined extreme points.
    """
    total_minutes = days * 24 * 60
    n_points = total_minutes // resolution_min + 1
    times = [start_utc + timedelta(minutes=i * resolution_min) for i in range(n_points)]

    # Build xr.Dataset from stored constants
    ds = _build_dataset(constituents_dict)

    # Time as days since 1992-01-01 (pyTMD epoch)
    delta_time = np.array([(t - _EPOCH_1992).total_seconds() / 86400.0 for t in times])

    # Predict in centimeters, convert to meters
    tide_cm = pyTMD.predict.time_series(delta_time, ds, corrections="OTIS")
    heights = (tide_cm / 100.0).values.flatten()

    # Detect approximate extremes on coarse grid, then refine to 1-min
    coarse_extremes = _mark_extremes(heights)
    refined = _refine_extremes(ds, times, coarse_extremes)
    refined_by_coarse_idx = {r[0]: r for r in refined}

    # Build results: 10-min grid + injected refined extreme points
    results = []
    for i, (t, h) in enumerate(zip(times, heights, strict=True)):
        entry = {"datetime": t, "height": float(h), "is_high": False, "is_low": False}
        if i in refined_by_coarse_idx:
            _, ref_dt, ref_h, etype = refined_by_coarse_idx[i]
            extreme = {
                "datetime": ref_dt,
                "height": ref_h,
                "is_high": etype == "high",
                "is_low": etype == "low",
            }
            if ref_dt == t:
                entry = extreme  # refined coincides with grid point
            else:
                results.append(entry)
                entry = extreme  # inject refined between grid points
        results.append(entry)

    results.sort(key=lambda r: r["datetime"])
    return results


def _build_dataset(constituents_dict):
    """Build xr.Dataset from stored harmonic constants."""
    data_vars = {}
    for c, (real_part, imag_part) in constituents_dict.items():
        data_vars[c] = xr.DataArray(
            complex(real_part, imag_part),
            attrs={"units": "cm"},
        )
    ds = xr.Dataset(data_vars)
    ds.attrs["constituents"] = list(constituents_dict.keys())
    return ds


def _mark_extremes(heights):
    """Find local extremes (high/low) by comparing neighbors.

    Returns: list of (index, "high"|"low") tuples
    """
    extremes = []
    for i in range(1, len(heights) - 1):
        if heights[i] > heights[i - 1] and heights[i] > heights[i + 1]:
            extremes.append((i, "high"))
        elif heights[i] < heights[i - 1] and heights[i] < heights[i + 1]:
            extremes.append((i, "low"))
    return extremes


def _refine_extremes(ds, coarse_times, coarse_extremes, window_min=15):
    """Refine coarse extremes to 1-min precision in a single batch.

    For each detected extreme, creates a +-window_min minute window at 1-min
    resolution. All windows are batched into one pyTMD.predict.time_series()
    call, then split back to find the true peak/trough per extreme.

    Returns: list of (coarse_index, refined_datetime, refined_height, type)
    """
    if not coarse_extremes:
        return []

    window_size = 2 * window_min + 1  # e.g. 31 points for +-15min

    # Collect all 1-min time points across all extreme windows
    all_fine_times = []
    for idx, _etype in coarse_extremes:
        center = coarse_times[idx]
        window_start = center - timedelta(minutes=window_min)
        for m in range(window_size):
            all_fine_times.append(window_start + timedelta(minutes=m))

    # Single batched prediction
    delta_time = np.array(
        [(t - _EPOCH_1992).total_seconds() / 86400.0 for t in all_fine_times]
    )
    tide_cm = pyTMD.predict.time_series(delta_time, ds, corrections="OTIS")
    fine_heights = (tide_cm / 100.0).values.flatten()

    # Split back per extreme and find true peak/trough
    refined = []
    for i, (coarse_idx, etype) in enumerate(coarse_extremes):
        start = i * window_size
        window_h = fine_heights[start : start + window_size]
        window_t = all_fine_times[start : start + window_size]

        if etype == "high":
            best = int(np.argmax(window_h))
        else:
            best = int(np.argmin(window_h))

        refined.append((coarse_idx, window_t[best], float(window_h[best]), etype))

    return refined
