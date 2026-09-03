# DRY & Dead Code

Part of the [hardening initiative](00-overview.md). All paths relative to `services/surfhub/`.
Every dead-code claim was `grep`-verified to have zero references outside its definition (and
tests, where noted). Rollout order is in [`04-implementation-plan.md`](04-implementation-plan.md).

---

## Dead code (remove)

### X1 — Entire `users/tasks.py` module is unwired scaffolding (~223 lines) — 🔴

**Problem.** `users/tasks.py` defines `send_user_notification`, `process_user_analytics`,
`cleanup_inactive_users` and five helpers (`_send_surf_alert`, `_send_system_notification`,
`_get_favorite_spots`, `_calculate_session_frequency`, `_analyze_preferred_conditions`). The
helpers return hardcoded `"Unknown"` placeholders and only log "Would send…".

**Reasoning.** None are registered in `setup_periodic_tasks.py` and none are `.delay()`'d
anywhere (`grep` of the three task names → only the definitions). It's scaffolding that was never
wired up — pure maintenance drag and a false impression of functionality.

**Fix.** Delete the file. (Biggest single dead-code win.)

---

### X2 — `WeatherServiceManager.get_nowcast` calls a method that doesn't exist — 🟠

**Problem.** `weather/services.py:541-553`
```python
def get_nowcast(self, latitude, longitude):
    try:
        return self.forecast_service.get_current_conditions(latitude, longitude)
    except Exception as e:   # ← swallows the AttributeError below
        ...
        return None
```
`get_current_conditions` is defined nowhere (`grep` → only this call site).

**Reasoning.** Any call raises `AttributeError`, silently swallowed by the broad `except` and
returned as `None`. `grep get_nowcast` → zero callers. Dead and broken; the broad except is why it
was never noticed (see also B3 in [`03-best-practices.md`](03-best-practices.md)).

**Fix.** Delete `get_nowcast`.

---

### X3 — `WeatherServiceManager.get_historical` is unused — 🟠

**Problem.** `weather/services.py:571-585`. The real historical path calls
`historical_service.get_raw_data(...)` directly (`weather/tasks.py:303`).

**Reasoning.** `grep '\.get_historical('` → zero callers. Would also crash if
`historical_service is None` (no `STORMGLASS_API_KEY`).

**Fix.** Delete.

---

### X4 — `surf/services/weather.py:get_hourly_weather` is production-dead — 🟡

**Problem.** Exported via `surf/services/__init__.py` and exercised only by tests; no view/
service/task calls it. The detail pages use `_log_entry_detail_context` →
`get_forecast_day_context` instead.

**Reasoning.** `grep` excluding `/tests/` → only the definition + the `__init__` re-export. The
only thing keeping it "alive" is its own tests.

**Fix.** Delete the function, its `__init__` export, and `test_weather_service.py` — **or**
explicitly declare it public API and keep it. (Recommend delete.)

---

### X5 — `surf/services/forecast.py:ensure_forecast_fresh` is unused — 🟡

**Problem.** `forecast.py:255-267`, exported in `__init__.py`, never called. The two real call
sites (`get_spot_detail_forecast_context`, `views.spot_create`) inline their own staleness check +
`fetch_forecast_for_spot.delay(...)`.

**Reasoning.** `grep` → definition + `__init__` only; no callers, no tests.

**Tradeoffs.**
- **Delete** — removes dead code; the inline checks stay duplicated.
- **Adopt** — refactor both call sites to call `ensure_forecast_fresh`, which *also* removes a
  duplicated staleness-check pattern (a DRY win).
- **Recommendation: adopt** — it converts dead code into a deduplication, fixing two issues at
  once. Only delete if the inline checks differ in ways that make a shared helper awkward.

---

### X6 — `weather/schemas.py:WeatherRow` Pydantic model is unused — 🟡

**Problem.** `weather/schemas.py:33-53`. Docstring claims it's "used across scoring, analytics,
and forecast," but those modules pass plain `dict`s. `grep WeatherRow` → only the class.

**Reasoning.** Dead, and its absence is itself an ADR-029 gap (the service layer passes untyped
dicts where a typed model is the documented convention).

**Tradeoffs.**
- **Delete** — smallest change; leaves the untyped-dict ADR-029 gap.
- **Adopt** — thread `WeatherRow` through the scoring/forecast dict-passing, closing the typing
  gap. Larger change touching multiple modules.
- **Recommendation: delete now**, and track "type the weather row pipeline" as a separate
  ADR-029 cleanup so this doc stays focused on removal.

---

### X7 — `users/models.py:is_email_verified()` is a redundant, test-only method — 🟡

**Problem.** Returns `self.email_verified` (a plain `BooleanField`). Production reads the field
directly (`users/views.py:124,129`); `grep` excluding tests → only the definition.

**Fix.** Delete the method; have tests assert the field directly.

---

### X8 — `surfhub/units.py:_is_speed_field` is unused — ⚪

**Problem.** `units.py:121-123`, never referenced (`grep` → definition only).

**Fix.** Delete.

---

### X9 — `UserSurfSpotPreferences.is_*_in_range()` methods are obsolete — ⚪

**Problem.** `surf/models.py:212-251`: `_is_in_range` + five `is_*_in_range` methods. Scoring uses
`scoring.py:direction_score`/`range_score` instead.

**Reasoning.** `grep` excluding `surf/models.py`: four have **zero** references; the fifth
(`is_swell_wave_period_in_range`) appears only in `test_existing.py`.

**Fix.** Delete the whole block and the one orphaned test.

---

### X10 — Leftover commented `print` — ⚪

**Problem.** `weather/tasks.py:173` `# print(i, curr_missing_date)`.

**Fix.** Delete.

---

### X11 — `weather/views.py` is an empty placeholder — ⚪

**Problem.** The file is just `# Create your views here.`.

**Fix.** Leave or delete (harmless).

---

### X12 — `best_sea_level_any` field — likely vestigial, **needs confirmation** — 🟡 (UI)

**Problem.** `surf/models.py:119`. Rendered in `spot_preferences_edit.html` and
`_partial.html` (display-only label) but gates nothing in scoring — the sea-level gate
(`scoring.py:230-243`) keys off `best_tide` / `best_sea_level_min/max`.

**Reasoning.** Appears to be a vestigial preference with a UI surface but no behavioral effect.

**Fix.** Confirm with the maintainer first — per `AGENTS.md`, *"removing UI components requires
explicit confirmation."* If confirmed unused, remove the field, its form/template surface, and add
a migration.

---

### X13 — `SpotRecommendationService` is an unconsumed TODO stub — track, don't delete

**Problem.** `surf/services/recommendations.py` — `get_recommended_spots_for_user` is a
`TODO: implement actual scoring` stub; `recommendation_service` is instantiated at import but
consumed by no view/task.

**Reasoning.** It's on the roadmap (`docs/ROADMAP.md`), so it's intentional placeholder, not dead.

**Fix.** Leave; track as roadmap work, not hardening.

---

## DRY violations (refactor)

### R1 — Tailwind input-class string hardcoded 21× — 🟠

**Problem.** `surf/forms.py:7` defines `_FORM_INPUT`; `:328` defines an **identical** `_PREF_INPUT`;
the literal string is then hardcoded 21 more times across the form widgets, plus once in
`surf/widgets.py:23`. The checkbox class string repeats ~4×.

**Reasoning.** Any styling change requires 23 edits and risks drift.

**Fix.** One module-level constant shared by `forms.py` and `widgets.py`:
```python
# forms.py
FORM_INPUT_CLASS = "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500"
CHECKBOX_CLASS = "rounded border-gray-300 text-blue-600 focus:ring-blue-500"
```
Collapse `_FORM_INPUT`/`_PREF_INPUT` into `FORM_INPUT_CLASS`; import it in `widgets.py`.

---

### R2 — Near-identical create/edit templates — 🟡 (UI; confirm)

**Problem.**
- `surf/templates/surf/session_create.html` ≈ `session_edit.html` (~90% identical).
- `spot_check_create.html` == `spot_check_edit.html` byte-for-byte except title/headings/URLs.
- `spot_create.html` / `spot_edit.html` share all field blocks.

**Reasoning.** Triplicated form markup; edits must be mirrored across pairs.

**Fix.** Extract shared partials parameterized by `action_url`/`submit_label`/`title`:
`surf/includes/_session_form.html`, `_spot_check_form.html`, `_spot_form_fields.html`.

**Tradeoffs.** Big DRY win, but it touches user-facing templates → per `AGENTS.md` needs maintainer
confirmation, and the parameterization adds a small amount of include indirection. Rely on existing
view tests + `make smoke` to confirm no rendering regression. Recommend doing this after the
lower-risk dedups (R1, R3, R4) land.

---

### R3 — `session_edit.html` re-implements the `spot_info_box` component inline — 🟡

**Problem.** `session_edit.html:16-30` hand-codes a blue info banner (classes + inline SVG) that
duplicates `templates/components/spot_info_box.html`. The other create/edit templates correctly
`{% include %}` it.

**Fix.** Replace the inline block with `{% include "components/spot_info_box.html" %}` (extend the
component with an optional datetime slot if needed).

---

### R4 — `spot_create.html`/`spot_edit.html` bypass the `form_field` component — 🟡

**Problem.** These two templates manually emit `{{ field.label_tag }}{{ field }}{help_text}{errors}`
— exactly the pattern `components/form_field.html` exists to encapsulate and every other form
template uses.

**Fix.** Replace the hand-rolled blocks with `{% include "components/form_field.html" %}`.

---

### R5 — `DEFAULT_WEIGHTS` values duplicated as model field defaults — 🟡

**Problem.** `scoring.py:42-49` defines `DEFAULT_WEIGHTS` (e.g. `wind_direction: 0.27`);
`models.py:182-187` re-encodes the same numbers as `weight_*` field `default=27` etc. They drifted
once already — migration `0029_align_weight_defaults` exists to fix that drift.

**Reasoning.** Two hand-synced sources of truth for the same constants.

**Tradeoffs.**
- **Derive** the model defaults from `DEFAULT_WEIGHTS` (callable default) — true single source, but
  callable defaults + migrations can be fiddly and the percentage-vs-fraction representation
  differs (27 vs 0.27).
- **Keep both, add a sync test** asserting `model_default == round(DEFAULT_WEIGHTS[k] * 100)` —
  minimal change, catches drift in CI.
- **Recommendation: sync test** — lowest risk, directly prevents the recurrence that `0029` fixed.

---

### R6 — `range_fields` / `weight_fields` lists hand-listed in the view — 🟡

**Problem.** `surf/views.py:715-746` hand-lists 12 `range_fields` and 6 `weight_fields` names that
duplicate model fields, `DEFAULT_WEIGHTS` keys, and `scoring._DIMENSIONS`.

**Fix.** Derive from `DEFAULT_WEIGHTS` / model `_meta` (e.g. `weight_fields = [f"weight_{k}" for k
in DEFAULT_WEIGHTS]`, already computed elsewhere at `tasks.py:271`).

---

### R7 — Open-Meteo API↔DB field map defined three times — 🟡

**Problem.** `weather/models.py:140-165` (`_MARINE_FIELD_MAP` + `_WEATHER_FIELD_MAP`),
`weather/services.py:82-141` (`get_api_field_mapping` + `get_marine_parameters` +
`get_weather_parameters`), and a separate overlapping `surf/tasks.py:11-17`.

**Reasoning.** The marine/weather parameter lists are just the keys of those maps re-typed — three
places to update when the API surface changes.

**Fix.** Define the mapping once (in `weather/services.py`); derive the parameter lists and the
model's update-field lists from it.

---

### R8 — Copy-pasted Plotly chart blocks — ⚪

**Problem.** `theme/static_src/js/condition-charts.js`: the `best_rect` shape block
(278-310 ≈ 446-477), the circular x-axis setup (312-322 ≈ 479-489), and the rating-bucket array
(54-61 ≈ 147-153) are duplicated.

**Fix.** Extract `_bestRectShapes(data, opts)`, `_circularXAxis(xaxis)`, and a module-level
`RATING_BUCKETS` constant.

> Reminder (`feedback_tailwind_static_dirs` memory): edit only `theme/static_src/`, never
> `theme/static/`.

---

## Over-long functions (extract)

### O1 — `analytics.py:get_session_condition_chart_data` (~270 lines) — 🟡

**Problem.** `surf/services/analytics.py:253-520` — one function with seven nested closures and
~100 lines of repetitive per-dimension assembly, including four near-duplicate `best_pref_fields`
dicts.

**Fix.** Hoist the builders to module level and drive the final assembly from a config table
mirroring `scoring._DIMENSIONS`.

---

### O2 — `weather/tasks.py:analyze_historical_data_gaps` (~130 lines) — 🟡

**Problem.** `weather/tasks.py:105-236` — session grouping + per-date coverage checks + hand-rolled
14-day batching + dispatch in one body. Also a redundant `from weather.models import WeatherData`
re-import at `:309` (already imported at `:260`).

**Fix.** Extract `_batch_missing_dates(dates, max_gap)`; remove the redundant import. (See also
P-ORM1/P-ORM2 in [`03-best-practices.md`](03-best-practices.md) — this function has perf issues too.)

---

### O3 — `weather/services.py:get_forecast_from_db` (~90 lines) — 🟡

**Problem.** `weather/services.py:587-676` — dedup + three near-identical direction-display blocks
(`:646-668`) + unit conversion in one function.

**Fix.** Collapse the three `if hasattr(data, "X_direction"): data.X_direction_display = ...` blocks
into a loop over a field list.
