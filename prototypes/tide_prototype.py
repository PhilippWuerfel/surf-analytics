"""
Prototype: pyTMD + FES2022b tide prediction (two-phase architecture).

VALIDATED RESULTS:
- Phase A (extraction): 34 constituents, 1.6s, 4.6 MB, 2.2KB JSON per spot
- Phase B (prediction): 145 points (24h @ 10min), 0.09s, 0.5 MB
- Tidal range: 2.66m at Ericeira (correct for Atlantic semi-diurnal tides)
- Extremes: 4 per day with exact times (HIGH 01:30, LOW 07:40, HIGH 13:50, LOW 19:50)

Key findings:
- pyTMD's compute.tide_elevations() loads all 34 global grids → OOM
- Manual file loading with xarray subsetting: 4.6 MB total for all 34 files
- FES2022b uses lon 0-360 (not -180 to 180) → must convert
- FES2022b units: centimeters → divide by 100 for meters
- pyTMD.predict.time_series() works with xr.Dataset of complex constants (no file I/O)

Usage (Docker — safe, won't crash host):
    cd <project-root>
    docker build -t tide-prototype prototypes/tide/
    docker run --memory=20g --rm \
      -v ./data/ocean:/data/ocean:ro \
      -v ./prototypes:/prototypes:ro \
      tide-prototype python /prototypes/tide_prototype.py
"""

import cmath
import glob
import json
import os
import time
import tracemalloc
from datetime import datetime, timedelta, timezone

import numpy as np
import xarray as xr
from scipy.interpolate import RegularGridInterpolator

import pyTMD.predict

# --- Configuration ---
MODEL_DIR = "/data/ocean/fes2022b/ocean_tide_extrapolated"
RESOLUTION_MINUTES = 10
CROP_BUFFER = 1.0  # degrees around spot for subsetting

# Test spot: Ericeira, Portugal
TEST_LAT = 38.9626
TEST_LON = -9.4195
TEST_SPOT_NAME = "Ericeira, Portugal"

START = datetime(2026, 3, 17, 0, 0, 0, tzinfo=timezone.utc)
DAYS = 1

# pyTMD epoch
_EPOCH_1992 = datetime(1992, 1, 1, 0, 0, 0, tzinfo=timezone.utc)


def generate_times(start_utc, days, resolution_min):
    total_minutes = days * 24 * 60
    n_points = total_minutes // resolution_min + 1
    return [start_utc + timedelta(minutes=i * resolution_min) for i in range(n_points)]


def times_to_delta_days(times):
    return np.array([(t - _EPOCH_1992).total_seconds() / 86400.0 for t in times])


def mark_extremes(heights):
    extremes = []
    for i in range(1, len(heights) - 1):
        if heights[i] > heights[i - 1] and heights[i] > heights[i + 1]:
            extremes.append((i, "high"))
        elif heights[i] < heights[i - 1] and heights[i] < heights[i + 1]:
            extremes.append((i, "low"))
    return extremes


# ============================================================
# PHASE A: Extract harmonic constants (loads netCDF files)
# ============================================================


def extract_constituents(lat, lon, model_dir=MODEL_DIR, buffer=CROP_BUFFER):
    """Extract harmonic constants from FES2022b for a single lat/lon.

    Loads each constituent file individually with geographic subsetting
    to keep memory under 5 MB. Returns dict for JSON serialization.

    Returns: {constituent_name: [real_part, imag_part], ...}
    """
    # FES2022b uses longitude 0-360
    lon_360 = lon % 360

    files = sorted(glob.glob(os.path.join(model_dir, "*_fes2022.nc")))
    if not files:
        raise FileNotFoundError(f"No FES2022b files found in {model_dir}")

    constants = {}
    for f in files:
        cons_name = os.path.basename(f).replace("_fes2022.nc", "")

        ds = xr.open_dataset(f)
        subset = ds.sel(
            lat=slice(lat - buffer, lat + buffer),
            lon=slice(lon_360 - buffer, lon_360 + buffer),
        ).load()
        ds.close()

        lat_vals = subset.lat.values
        lon_vals = subset.lon.values
        amp_grid = subset["amplitude"].values
        phase_grid = subset["phase"].values

        amp_interp = RegularGridInterpolator(
            (lat_vals, lon_vals), amp_grid, bounds_error=False, fill_value=np.nan
        )
        phase_interp = RegularGridInterpolator(
            (lat_vals, lon_vals), phase_grid, bounds_error=False, fill_value=np.nan
        )

        a = float(amp_interp(np.array([[lat, lon_360]]))[0])
        p = float(phase_interp(np.array([[lat, lon_360]]))[0])

        if np.isnan(a) or np.isnan(p):
            print(f"  {cons_name}: MASKED (no data at this location)")
            continue

        c = a * cmath.exp(-1j * p * cmath.pi / 180)
        constants[cons_name] = [c.real, c.imag]

    return constants


# ============================================================
# PHASE B: Predict from stored constants (no file I/O)
# ============================================================


def predict_from_constants(constants_dict, times):
    """Predict tide heights from pre-extracted harmonic constants.

    Pure math — no file I/O, no netCDF. Uses pyTMD.predict.time_series().

    Returns: numpy array of heights in meters.
    """
    data_vars = {}
    for c, (real_part, imag_part) in constants_dict.items():
        data_vars[c] = xr.DataArray(
            complex(real_part, imag_part),
            attrs={"units": "cm"},
        )
    ds = xr.Dataset(data_vars)
    ds.attrs["constituents"] = list(constants_dict.keys())

    delta_time = times_to_delta_days(times)
    tide_cm = pyTMD.predict.time_series(delta_time, ds, corrections="OTIS")

    # FES2022b units: centimeters → meters
    return (tide_cm / 100.0).values.flatten()


# ============================================================
# MAIN
# ============================================================


def main():
    print(f"Spot: {TEST_SPOT_NAME} ({TEST_LAT}, {TEST_LON})")
    print(f"Date: {START.date()}, Resolution: {RESOLUTION_MINUTES}min")
    print()

    times = generate_times(START, DAYS, RESOLUTION_MINUTES)
    print(f"Time points: {len(times)}")

    # --- Phase A ---
    print(f"\n{'=' * 60}")
    print("PHASE A: Extracting harmonic constants from FES2022b")
    print(f"{'=' * 60}")

    tracemalloc.start()
    t0 = time.perf_counter()
    constants = extract_constituents(TEST_LAT, TEST_LON)
    elapsed_a = time.perf_counter() - t0
    peak_a = tracemalloc.get_traced_memory()[1] / 1024 / 1024
    tracemalloc.stop()

    print(f"\nExtracted {len(constants)} constituents in {elapsed_a:.2f}s")
    print(f"Peak memory: {peak_a:.1f} MB")
    for name in ["m2", "s2", "k1", "o1", "n2"]:
        if name in constants:
            r, i = constants[name]
            amp = abs(complex(r, i))
            print(f"  {name}: amplitude={amp:.2f} cm")

    # --- Phase B ---
    print(f"\n{'=' * 60}")
    print("PHASE B: Predicting from stored constants (no file I/O)")
    print(f"{'=' * 60}")

    tracemalloc.start()
    t0 = time.perf_counter()
    heights = predict_from_constants(constants, times)
    elapsed_b = time.perf_counter() - t0
    peak_b = tracemalloc.get_traced_memory()[1] / 1024 / 1024
    tracemalloc.stop()

    print(f"Prediction time: {elapsed_b:.4f}s")
    print(f"Peak memory: {peak_b:.1f} MB")

    # --- Results ---
    print(f"\n{'=' * 60}")
    print("RESULTS")
    print(f"{'=' * 60}")
    print(f"Min:   {heights.min():+.4f} m")
    print(f"Max:   {heights.max():+.4f} m")
    print(f"Range: {heights.max() - heights.min():.4f} m")

    tidal_range = heights.max() - heights.min()
    if 0.5 < tidal_range < 6.0:
        print(f"[OK] Tidal range {tidal_range:.2f}m reasonable for Atlantic coast")
    else:
        print(f"[WARN] Tidal range {tidal_range:.2f}m unusual — verify location")

    # Hourly values
    print(f"\n--- Hourly Values ---")
    for i in range(0, len(times), 6):
        print(f"  {times[i].strftime('%H:%M')}  {heights[i]:+.4f} m")

    # Extremes
    extremes = mark_extremes(heights)
    print(f"\n--- Tide Extremes ---")
    for idx, etype in extremes:
        print(f"  {etype.upper():4s}  {times[idx].strftime('%H:%M')}  {heights[idx]:+.4f} m")

    # Serialized constants
    json_str = json.dumps(constants, indent=2)
    print(f"\n--- Serialized Constants ({len(json_str)} bytes) ---")
    print(json_str[:400])


if __name__ == "__main__":
    main()
