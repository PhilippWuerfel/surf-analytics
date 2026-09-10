"""Numerical regression references, not independent geophysical validation.

Public Ericeira (38.9626, -9.4195) constants in complex cm from FES2022b
 ocean_tide_extrapolated. Heights/extremes were captured and reviewed against
main 134dde21001f149eac86bab8d6571d54254fc5df during the PR #50 comparison:
pyTMD 3.0.4, numpy 2.4.2, scipy 1.17.1, xarray 2026.2.0, timescale 0.1.1.
The unchanged OTIS-correction prediction formula is intentionally pinned here;
this does not establish a tide datum or agreement with observed gauge heights.
No FES files, ORM or provider calls are used at test runtime.
"""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from weather.tide import predict_tide_heights

# All 34 stored constants; do not regenerate expected output in the test.
ERICEIRA_CONSTANTS = {
    "2n2": [2.6883670962827004, -1.5582134337202405],
    "eps2": [0.9107952087069008, -0.26103913202783996],
    "j1": [0.03844111868500677, -0.2661828866443952],
    "k1": [4.4175331763527, -5.815485903235271],
    "k2": [-0.06545906109407096, -10.115259231926064],
    "l2": [0.46926872212033005, -2.2093218293255013],
    "lambda2": [0.20715968155184047, -0.4895106246523294],
    "m2": [42.18466992592366, -92.61337646746904],
    "m3": [0.0034439485188843956, 0.009838766246147112],
    "m4": [-1.0179989975474661, -0.028527438126542234],
    "m6": [0.1069053372636466, -0.11558862963360231],
    "m8": [-0.0024873395060717985, -0.0024965295249231956],
    "mf": [-0.1311128923499771, 0.017516545839502327],
    "mks2": [0.04385154285503364, -0.06508034554641562],
    "mm": [-0.16216931823342307, 0.058274350596970254],
    "mn4": [0.05355240118981943, -0.3847141189149622],
    "ms4": [-0.3197665194383028, 0.1826209772097452],
    "msf": [-0.03484475044099008, 0.009870109348118642],
    "msqm": [-0.0011684055335929482, -0.0060578762941127],
    "mtm": [-0.014450025274356343, -0.031102377641980615],
    "mu2": [3.551672564751609, -1.6281366350772932],
    "n2": [14.619960776148954, -16.31585754252194],
    "n4": [0.08981584434693617, -0.03491047216242992],
    "nu2": [2.56110527159899, -3.2337631496274137],
    "o1": [4.033946579562718, 4.239312558651229],
    "p1": [1.5263764332743068, -1.588056938506875],
    "q1": [-0.29059710362271346, 1.744640916961856],
    "r2": [0.027446047942593893, -0.32085293363714845],
    "s1": [0.25276045854397033, -0.30024129411723527],
    "s2": [-1.666160655800017, -35.987498129118364],
    "s4": [0.015974673369327716, 0.028725131027126698],
    "sa": [-0.028078756966920283, -0.012872441660957797],
    "ssa": [-0.1964082924236743, 0.01440162293278969],
    "t2": [0.2250067592576194, -2.195614884557365],
}

# Samples every six UTC hours, including endpoints. Heights are metres.
REFERENCES = [
    (
        "2026-03-17T00:00:00+00:00",
        1,
        [0.9834158968, -0.8770950822, 0.7214865684, -0.7582048216, 0.8369434823],
        [
            ("2026-03-17T01:23:00+00:00", 1.2651682431, "high"),
            ("2026-03-17T07:36:00+00:00", -1.2661231908, "low"),
            ("2026-03-17T13:46:00+00:00", 1.1989178225, "high"),
            ("2026-03-17T19:45:00+00:00", -1.2348900663, "low"),
        ],
    ),
    (
        "2024-02-28T00:00:00+00:00",
        2,
        [
            -0.7612860871,
            0.9371161634,
            -0.9185226366,
            0.9016640675,
            -0.8851188075,
            1.0017346096,
            -0.9633742157,
            0.9369238021,
            -0.8982932884,
        ],
        [
            ("2024-02-28T04:31:00+00:00", 1.2694546350, "high"),
            ("2024-02-28T10:39:00+00:00", -1.1833946544, "low"),
            ("2024-02-28T16:48:00+00:00", 1.1069382726, "high"),
            ("2024-02-28T22:49:00+00:00", -1.0838876808, "low"),
            ("2024-02-29T05:00:00+00:00", 1.1414142950, "high"),
            ("2024-02-29T11:09:00+00:00", -1.0643149415, "low"),
            ("2024-02-29T17:18:00+00:00", 1.0005363783, "high"),
            ("2024-02-29T23:21:00+00:00", -0.9532647392, "low"),
        ],
    ),
]


@pytest.mark.parametrize(("start", "days", "samples", "extremes"), REFERENCES)
def test_numerical_reference(
    start: str, days: int, samples: list[float], extremes: list[tuple[str, float, str]]
) -> None:
    start_utc = datetime.fromisoformat(start)
    predictions = predict_tide_heights(ERICEIRA_CONSTANTS, start_utc, days=days)
    by_time = {p["datetime"]: p["height"] for p in predictions}
    for i, expected in enumerate(samples):
        assert by_time[start_utc + timedelta(hours=i * 6)] == pytest.approx(
            expected,
            abs=1e-6,
            rel=0,  # One micrometre; allows harmless library rounding.
        )
    actual_extremes = [p for p in predictions if p["is_high"] or p["is_low"]]
    assert len(actual_extremes) == len(extremes)
    for actual, (time, height, kind) in zip(actual_extremes, extremes, strict=True):
        # Existing refinement is minute-resolution; tolerate at most one minute.
        assert (
            abs((actual["datetime"] - datetime.fromisoformat(time)).total_seconds())
            <= 60
        )
        assert actual["height"] == pytest.approx(height, abs=1e-6, rel=0)
        assert actual["is_high"] == (kind == "high")
        assert actual["is_low"] == (kind == "low")
