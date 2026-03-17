"""Compare pyTMD tide predictions vs Open-Meteo sea level data for 3 spots."""

import cmath
import glob
import json
import os
from datetime import datetime, timedelta, timezone

import numpy as np
import xarray as xr
from scipy.interpolate import RegularGridInterpolator

import pyTMD.predict

MODEL_DIR = "/data/ocean/fes2022b/ocean_tide_extrapolated"
CROP_BUFFER = 1.0
_EPOCH_1992 = datetime(1992, 1, 1, 0, 0, 0, tzinfo=timezone.utc)

SPOTS = [
    {"name": "Playa de Berria", "lat": 43.466282, "lon": -3.456960},
    {"name": "Praia do Barranco", "lat": 37.041596, "lon": -8.894141},
    {"name": "Salinas y Espartal", "lat": 43.585240, "lon": -5.953388},
]

# Open-Meteo hourly sea level data for 2026-03-17 (from DB)
OPEN_METEO = {
    "Playa de Berria": [0.47, 0.91, 1.06, 0.86, 0.31, -0.45, -1.21, -1.77, -2.00, -1.83, -1.30, -0.56, 0.18, 0.76, 1.05, 0.97, 0.52, -0.20, -0.98, -1.61, -1.91, -1.80, -1.29, -0.51],
    "Praia do Barranco": [0.79, 0.84, 0.59, 0.09, -0.53, -1.09, -1.47, -1.57, -1.38, -0.92, -0.33, 0.24, 0.67, 0.84, 0.69, 0.26, -0.34, -0.92, -1.35, -1.50, -1.34, -0.89, -0.26, 0.39],
    "Salinas y Espartal": [0.44, 0.87, 1.01, 0.79, 0.25, -0.49, -1.22, -1.75, -1.96, -1.79, -1.28, -0.56, 0.16, 0.72, 0.99, 0.90, 0.46, -0.24, -0.99, -1.58, -1.86, -1.73, -1.23, -0.47],
}

START = datetime(2026, 3, 17, 0, 0, 0, tzinfo=timezone.utc)


def extract_constituents(lat, lon):
    lon_360 = lon % 360
    files = sorted(glob.glob(os.path.join(MODEL_DIR, "*_fes2022.nc")))
    constants = {}
    for f in files:
        cons_name = os.path.basename(f).replace("_fes2022.nc", "")
        ds = xr.open_dataset(f)
        subset = ds.sel(
            lat=slice(lat - CROP_BUFFER, lat + CROP_BUFFER),
            lon=slice(lon_360 - CROP_BUFFER, lon_360 + CROP_BUFFER),
        ).load()
        ds.close()
        amp_interp = RegularGridInterpolator(
            (subset.lat.values, subset.lon.values),
            subset["amplitude"].values, bounds_error=False, fill_value=np.nan,
        )
        phase_interp = RegularGridInterpolator(
            (subset.lat.values, subset.lon.values),
            subset["phase"].values, bounds_error=False, fill_value=np.nan,
        )
        a = float(amp_interp(np.array([[lat, lon_360]]))[0])
        p = float(phase_interp(np.array([[lat, lon_360]]))[0])
        if np.isnan(a) or np.isnan(p):
            continue
        c = a * cmath.exp(-1j * p * cmath.pi / 180)
        constants[cons_name] = [c.real, c.imag]
    return constants


def predict(constants_dict, times):
    data_vars = {}
    for c, (r, i) in constants_dict.items():
        data_vars[c] = xr.DataArray(complex(r, i), attrs={"units": "cm"})
    ds = xr.Dataset(data_vars)
    ds.attrs["constituents"] = list(constants_dict.keys())
    delta_time = np.array([(t - _EPOCH_1992).total_seconds() / 86400.0 for t in times])
    tide_cm = pyTMD.predict.time_series(delta_time, ds, corrections="OTIS")
    return (tide_cm / 100.0).values.flatten()


def find_extremes(times, heights):
    extremes = []
    for i in range(1, len(heights) - 1):
        if heights[i] > heights[i - 1] and heights[i] > heights[i + 1]:
            extremes.append(("HIGH", times[i], heights[i]))
        elif heights[i] < heights[i - 1] and heights[i] < heights[i + 1]:
            extremes.append(("LOW", times[i], heights[i]))
    return extremes


def main():
    times_10min = [START + timedelta(minutes=i * 10) for i in range(145)]
    times_hourly = [START + timedelta(hours=i) for i in range(24)]

    for spot in SPOTS:
        name = spot["name"]
        print(f"\n{'=' * 70}")
        print(f"  {name} ({spot['lat']:.4f}, {spot['lon']:.4f})")
        print(f"{'=' * 70}")

        # Extract + predict
        constants = extract_constituents(spot["lat"], spot["lon"])
        heights_10min = predict(constants, times_10min)

        # Get hourly pyTMD values (every 6th point)
        pytmd_hourly = [heights_10min[i * 6] for i in range(24)]
        om_hourly = OPEN_METEO[name]

        # --- 10-min resolution table ---
        print(f"\n--- 10-min Resolution (pyTMD only) ---")
        print(f"{'Time':>6s}  {'pyTMD (m)':>10s}")
        for i, (t, h) in enumerate(zip(times_10min, heights_10min)):
            if i % 3 == 0:  # every 30 min
                print(f"{t.strftime('%H:%M'):>6s}  {h:+10.4f}")

        # --- Hourly comparison table ---
        print(f"\n--- Hourly Comparison: pyTMD vs Open-Meteo ---")
        print(f"{'Time':>6s}  {'pyTMD (m)':>10s}  {'O-Meteo (m)':>12s}  {'Diff (m)':>9s}")
        for i in range(24):
            diff = pytmd_hourly[i] - om_hourly[i]
            print(f"{i:02d}:00   {pytmd_hourly[i]:+10.4f}  {om_hourly[i]:+12.4f}  {diff:+9.4f}")

        # --- Extremes comparison ---
        print(f"\n--- Extremes: pyTMD (10-min) vs Open-Meteo (hourly) ---")

        # pyTMD extremes
        pytmd_extremes = find_extremes(times_10min, heights_10min)
        print(f"  pyTMD extremes:")
        for etype, t, h in pytmd_extremes:
            print(f"    {etype:4s}  {t.strftime('%H:%M')}  {h:+.4f} m")

        # Open-Meteo extremes (from hourly data)
        om_extremes = find_extremes(times_hourly, om_hourly)
        print(f"  Open-Meteo extremes (hourly approximation):")
        for etype, t, h in om_extremes:
            print(f"    {etype:4s}  {t.strftime('%H:%M')}  {h:+.4f} m")

        # --- Stats ---
        diffs = [pytmd_hourly[i] - om_hourly[i] for i in range(24)]
        print(f"\n  Stats:")
        print(f"    Mean diff: {np.mean(diffs):+.4f} m")
        print(f"    Max abs diff: {np.max(np.abs(diffs)):.4f} m")
        print(f"    Correlation: {np.corrcoef(pytmd_hourly, om_hourly)[0, 1]:.4f}")

    # --- Summary ---
    print(f"\n{'=' * 70}")
    print("SUMMARY")
    print(f"{'=' * 70}")
    print("pyTMD predicts pure astronomical tides (harmonic model).")
    print("Open-Meteo includes meteorological effects (wind, pressure).")
    print("Small systematic offsets are expected.")
    print("Key question: do the curves have the same shape and timing?")
    print("High correlation (>0.95) = pyTMD is working correctly.")


if __name__ == "__main__":
    main()
