# Tide Phase Interpolation Fix

**Date:** 2026-11-11
**Status:** Implemented in the PR for #146; production correction pending owner approval

## Outcome

Stored tide constituents are correct for spots whose surrounding FES2022b
grid points straddle the 359°/0° phase wrap. After the operator re-extracts the
constituents, every stored tide prediction comes from the corrected constants
(issue #146).

## Context

`extract_constituents` in `services/surfhub/weather/tide.py` interpolates
`amplitude` and `phase` separately and then builds the complex constant. At a
phase wrap the interpolated phase lands near 180° instead of near 0°. In the
2026-09-06 backup this affects 16 of 128 spots, with errors of up to 22.9 cm
(Playa de Laredo). pyTMD interpolates the complex constant instead, and where no
wrap occurs the app already matches pyTMD exactly.

Stored predictions do not heal when the constituents change:

- `extract_tide_for_spot` stores new constants and dispatches
  `compute_tide_for_spot`, which upserts only the next 8 days.
- `backfill_tide_predictions` (daily 02:15 UTC) skips session and spot-check
  dates that already have predictions, so past dates keep wrong heights.
- Upserts match on the exact timestamp. Refined 1-minute extreme rows from the
  old constants are left next to the new ones and still carry `is_high` or
  `is_low`.

PR #61 was closed on 2026-11-11 without its validation layer. The owner decided
that partial datasets and spots without coverage need no handling now.

## Scope

- Interpolate the real and imaginary parts of `amplitude * exp(-i * phase)` in
  `extract_constituents`. Keep the per-file 1° crop and the current NaN
  behavior (a constituent without coverage is skipped).
- When `extract_tide_for_spot` stores constants, delete that spot's existing
  `TidePrediction` rows in the same transaction, then dispatch
  `compute_tide_for_spot` as today. The next nightly backfill recomputes past
  session and spot-check dates.
- Record the extraction rationale in `docs/decisions/weather-data.md`:
  - complex interpolation;
  - why a per-file 1° crop is used instead of pyTMD's reader (memory, 512 MB
    worker; rationale previously only in the deleted
    `docs/archive/2026_03_17-tide-predictions.md`, see d36e3eb);
  - that `corrections="OTIS"` and no minor-constituent inference are the
    current choice.
- Add one line to the tide flow in `docs/architecture.md`: re-extraction
  replaces a spot's stored predictions.

## Non-Goals

- Validating the FES inventory, a deployment gate, or VPS scripts (closed #61).
- Switching to `corrections="FES"` or `infer_minor`. At Ericeira the difference
  is at most 7.8 cm; this needs a separate evaluation.
- Handling spots without FES coverage or partial datasets.

## Work

1. Regression test first: in `weather/tests/test_tide.py`, write small
   synthetic `*_fes2022.nc` files to `tmp_path`. Use a 2×2 grid whose phases are
   359° and 1° at equal amplitude, and place the point halfway. Assert that the
   stored constant is close to `[amplitude, 0]`, i.e. phase ≈ 0°, not ≈ 180°.
   Add a non-wrap case to show that results are unchanged away from the wrap.
   Verification: the new wrap test fails on main and passes after step 2.
2. Change `extract_constituents` to interpolate the complex constant's real and
   imaginary parts.
   Verification: `make check`. Rerun the read-only comparison script from the
   #146 reproduction against the local FES files. Playa de Laredo, Laredo and
   Bunkers must then match pyTMD-style extraction (0.0 cm), and Praia de Ribeira
   d'Ilhas must stay unchanged.
3. Replace stored predictions on re-extraction in `extract_tide_for_spot`, with
   a task test. Old future and past rows, including stale extreme rows, are gone
   after extraction. Fresh 8-day predictions are dispatched, and the backfill
   refills a session date.
   Verification: `make check`, `make test-postgres`.
4. Update `docs/decisions/weather-data.md` and `docs/architecture.md`, then
   delete this plan in the same PR, unless operator steps are still open.
   Verification: documentation review.
5. After the owner merges and deploys, the operator runs the reusable
   procedure "Correcting stored tide data" in
   `docs/production-deployment-guide.md` (production; needs approval):
   note the start time, `extract_tide_constituents --all` (locally about two
   hours for 137 spots), run `backfill_tide_predictions` once
   `verify_tide_predictions` lists no spot as extracted before the start time,
   then `verify_tide_predictions --extracted-since <start time>` must report
   `OK`. Spot check: the stored real parts of `mn4` and `ms4` for Playa de
   Laredo and Laredo turn negative (locally from about +1.6 to -1.0 to -1.3
   cm); Praia de Ribeira d'Ilhas keeps its values to 0.01 cm.
   Then delete this plan and close #146.

## Risks And Open Questions

- Deleting a spot's predictions leaves past session and spot-check dates
  without tide data until the next backfill run, at most about one day. The
  alternative is a one-off operator command to recompute everything right away.
  The current proposal accepts the gap; the owner confirms this.
- Spots added in production after the 2026-09-06 backup were not checked. The
  fix and the `--all` re-extraction cover them anyway.
- A synthetic netCDF in tests relies on `netCDF4`/`xarray`, which are already
  dependencies. No new dependency.

## Completion Criteria

- [x] Constituents at a 359°/0° wrap are interpolated correctly (regression
  test).
- [x] Re-extraction leaves no predictions from old constants.
- [x] `docs/decisions/weather-data.md` and `docs/architecture.md` are updated.
- [x] `make check` and `make test-postgres` pass.
- [ ] Production re-extraction is done after approval, and #146 is closed.
