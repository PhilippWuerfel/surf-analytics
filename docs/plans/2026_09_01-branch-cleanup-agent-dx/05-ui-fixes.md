# PRs 5 and 6 - Focused UI Fixes

These fixes are independent of the agent and test-infrastructure sequence. They should remain separate because they affect different components and require different verification.

## PR 5 - Button Icon Context

**Status:** [In review (#35)](https://github.com/PhilippWuerfel/surf-analytics/pull/35)
**Branch:** `fix/button-icon-context`
**Base:** latest `main`
**Source material:** `34bc635`

### Goal

Prevent inherited Django template context variables from causing buttons to render unintended icons.

### Scope

- Make icon arguments explicit at button component call sites.
- Preserve existing button labels, hierarchy, location, styling, and behavior.
- Do not refactor forms or relocate UI components.

### Tests

- Render the button component with no icon.
- Render it with an explicit icon.
- Render representative pages whose context contains unrelated `icon`-like variables.
- Confirm delete modal and auth forms retain their intended appearance.

### Verification

- Run focused template/render tests.
- Run `make check`.
- Browser-smoke the affected forms at desktop and mobile widths.

### Acceptance Criteria

- Buttons render an icon only when explicitly requested.
- No page layout or interaction changes beyond the erroneous icon removal.
- No visual-regression infrastructure or baseline update is included.

## PR 6 - Cross-Midnight Chart Highlights

**Status:** [In review (#36)](https://github.com/PhilippWuerfel/surf-analytics/pull/36)
**Branch:** `fix/chart-midnight-highlights`
**Base:** latest `main`
**Source material:** `e49187e`

### Goal

Keep sessions that cross midnight inside the chart while aligning all data points, markers, highlights, ticks, daylight regions, and cursor positions to one time coordinate system.

### Required Design

- Define one x-coordinate domain for the complete chart.
- Prefer a continuous 0-24-hour domain for both points and intervals, with explicit handling for the final boundary.
- Do not map points with `/23` and highlights with `/24`.
- Clip cross-midnight intervals server-side or client-side once, with documented semantics.
- Preserve spot-check point markers and zero-duration behavior.
- Keep slider/cursor interpolation consistent with rendered points.

### Test Cases

- Ordinary same-day session.
- Session ending exactly at midnight.
- Session crossing midnight.
- Session beginning before the displayed day.
- Session ending after the displayed day.
- Spot-check marker at 00:00, midday, and 23:00.
- Weather/tide point alignment with hour ticks and highlight boundaries.
- No negative-width or out-of-bounds SVG elements.

### Verification

- Run focused weather-service tests.
- Add deterministic JavaScript/SVG geometry coverage or inspect rendered SVG values through a browser test.
- Browser-check desktop and mobile chart interaction.
- Run `make check`.

### Acceptance Criteria

- Cross-midnight bands stay within chart bounds.
- Highlights align with the same hour represented by weather and tide points.
- Spot-check markers are not shifted.
- The test exercises the changed JavaScript geometry, not only backend clipping.
- No unrelated baseline refresh is included.
