# UX Improvement Plan

## Context

Full UX walkthrough revealed critical gaps: no manual session creation, hidden CSV upload, stub homepage, redundant nav, poor mobile layouts. Phased delivery across 3 PRs.

Screenshots + detailed observations: `data/screens/UX-OBSERVATIONS.md`

---

## PR 1: Session Improvements (Data Model + Access) -- DONE

**Goal**: Add wave_size field, surface hidden session create form, make CSV upload discoverable, fix session display.

**Status**: Committed (`00ffcaf`)

### What was done
- Added `wave_size` CharField to SurfSession (body-relative scale: knee-waist, waist-chest, chest-head, overhead+)
- Surfaced "Log Session" + "Upload CSV" buttons on spot detail Personal tab
- Fixed session list display: `spot_name + date` primary, `title` as subtitle
- wave_size badge in session list and detail views
- Mobile layout fix for session detail
- Tests for wave_size model, views, and form

---

## PR 2: Navigation Restructure -- DONE

**Goal**: Replace Home/Spots/Sessions nav with Home/Spots/Log/Plan. Remove redundant page headers. Keep it simple -- no skeleton code for unbuilt features.

**Status**: Committed (6 commits: `2840aa9` through `41f8e2c`)

### What was done
- 4-item nav with emoji icons: 🏠 Home, 📍 Spots, 📓 Log, 🗓️ Plan
- Desktop: inline tabs at sm: breakpoint (640px+)
- Mobile: fixed bottom tab bar (replaced hamburger menu, see ADR-012)
- Active state highlighting via `nav_active` context variable on all views
- Home page: placeholder text sections + real recent activity (no skeleton backend code)
- Plan placeholder page
- Removed redundant page headers from Spots and Log
- Updated SPEC.md, DECISIONS.md (ADR-012), tests

---

## PR 3: UX Polish -- pending

**Goal**: Spot detail restructure, account access improvements, spot list UX, form fixes. No model changes.

### Spot Detail Tab Restructure

Rename and reorganize tabs:

| Current | New | Content |
|---------|-----|---------|
| Today's Forecast | Today's Forecast | Current Conditions card (wave, primary swell, secondary swell, wind wave, wind, environment) + hourly forecast. Spot Information card removed from here. |
| 7-Day Forecast | 7-Day Forecast | No change |
| History | Insights | Spot Information (location, description, map) + Session Condition Stats + placeholder for historical analysis |
| Personal | Log | Sessions at this spot + Log Session / Upload CSV buttons |

**Current Conditions card**: reads existing nowcast `WeatherData` for current hour. Sections: Wave Conditions, Primary Swell, Secondary Swell, Wind Waves, Wind, Environment. Template-only change — data already available.

**Insights tab layout**: Spot Information card, then Session Condition Stats, then placeholder: "📊 Historical analysis coming soon — Features planned: date picker, best surf days, condition correlation"

### Account Access

- **Mobile**: add account icon (👤) as 5th item in bottom tab bar. Tapping opens settings/logout options.
- **Desktop**: keep existing top-right dropdown (no change)

### Spot List Actions

Replace floating + and Map buttons with:
- **List/Map toggle** above spot cards (switch between list view and map view)
- **FAB (floating action button)** for "Add Spot" in bottom-right corner
- Restore map emoji icon (🗺️) that went missing

Remove "Click spots to view details" text (self-explanatory).

### Spot Create Form
- Collapse "Condition Preferences" section behind Alpine.js toggle (default collapsed)
- Change lat/lng to `type="text" inputmode="decimal"` for negative number support on iOS

### Mobile Fixes
- Session list filters: collapsible filter drawer on mobile (Alpine.js)
- Spot detail forecast cards: tighter spacing on mobile

### Files

| File | Change |
|------|--------|
| `templates/base.html` | Account icon in mobile tab bar |
| `surf/templates/surf/spot_detail.html` | Tab rename + restructure, Current Conditions card, move Spot Info to Insights |
| `surf/templates/surf/spot_list.html` | List/Map toggle, FAB for add, remove help text |
| `surf/templates/surf/spot_create.html` | Collapsible conditions, lat/lng inputmode |
| `surf/templates/surf/session_list.html` | Collapsible filters on mobile |
| `surf/tests.py` | Test tab labels, current conditions rendering |

---

## PR Sequence

```
PR 1 (Session Improvements)  -- DONE
  ↓
PR 2 (Nav Restructure)       -- DONE
  ↓
PR 3 (UX Polish)             -- pending
```

## Verification

After each PR:
1. `cd services/surfhub && uv run ruff format . && uv run ruff check .`
2. `pytest .` (or `docker compose exec surfhub pytest .`)
3. Manual browser check of affected views (desktop + mobile viewport)

## Open Questions

1. **Alerts in Home**: Defer to Phase 3 (roadmap). Home page structure supports adding an "Alerts" section later.
2. **Distance unit**: Need to verify whether `session.distance` values from Garmin CSV are in meters or km.
