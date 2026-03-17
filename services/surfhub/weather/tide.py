import cmath
import glob
import logging
import os
from datetime import UTC, datetime, timedelta

import numpy as np
import pyTMD.predict
import xarray as xr
from scipy.interpolate import RegularGridInterpolator

logger = logging.getLogger(__name__)

_EPOCH_1992 = datetime(1992, 1, 1, 0, 0, 0, tzinfo=UTC)
_CROP_BUFFER = 1.0  # degrees around spot for geographic subsetting


def extract_constituents(lat, lon, model_dir):
    """Extract FES2022b harmonic constants for a single lat/lon.

    Loads each constituent file individually with geographic subsetting
    to keep memory under 5 MB. Returns dict for JSON serialization.

    Returns: {constituent_name: [real_part, imag_part], ...}
    """
    lon_360 = lon % 360

    files = sorted(glob.glob(os.path.join(model_dir, "*_fes2022.nc")))
    if not files:
        raise FileNotFoundError(f"No FES2022b files found in {model_dir}")

    constants = {}
    for f in files:
        cons_name = os.path.basename(f).replace("_fes2022.nc", "")

        ds = xr.open_dataset(f)
        subset = ds.sel(
            lat=slice(lat - _CROP_BUFFER, lat + _CROP_BUFFER),
            lon=slice(lon_360 - _CROP_BUFFER, lon_360 + _CROP_BUFFER),
        ).load()
        ds.close()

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

        if np.isnan(a) or np.isnan(p):
            continue

        c = a * cmath.exp(-1j * p * cmath.pi / 180)
        constants[cons_name] = [c.real, c.imag]

    logger.info("Extracted %d constituents for (%.4f, %.4f)", len(constants), lat, lon)
    return constants


def predict_tide_heights(constituents_dict, start_utc, days=8, resolution_min=10):
    """Predict tide heights from pre-extracted harmonic constants.

    Pure math — no file I/O, no netCDF. Uses pyTMD.predict.time_series().

    Returns: list of dicts [{datetime, height, is_high, is_low}, ...]
    """
    total_minutes = days * 24 * 60
    n_points = total_minutes // resolution_min + 1
    times = [start_utc + timedelta(minutes=i * resolution_min) for i in range(n_points)]

    # Build xr.Dataset from stored constants
    data_vars = {}
    for c, (real_part, imag_part) in constituents_dict.items():
        data_vars[c] = xr.DataArray(
            complex(real_part, imag_part),
            attrs={"units": "cm"},
        )
    ds = xr.Dataset(data_vars)
    ds.attrs["constituents"] = list(constituents_dict.keys())

    # Time as days since 1992-01-01 (pyTMD epoch)
    delta_time = np.array([(t - _EPOCH_1992).total_seconds() / 86400.0 for t in times])

    # Predict in centimeters, convert to meters
    tide_cm = pyTMD.predict.time_series(delta_time, ds, corrections="OTIS")
    heights = (tide_cm / 100.0).values.flatten()

    # Mark extremes
    extreme_indices = _mark_extremes(heights)
    high_indices = {idx for idx, etype in extreme_indices if etype == "high"}
    low_indices = {idx for idx, etype in extreme_indices if etype == "low"}

    results = []
    for i, (t, h) in enumerate(zip(times, heights, strict=True)):
        results.append(
            {
                "datetime": t,
                "height": float(h),
                "is_high": i in high_indices,
                "is_low": i in low_indices,
            }
        )

    return results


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
