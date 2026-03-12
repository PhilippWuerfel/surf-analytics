# SurfSpotCheck Feature

**Date**: 2026-03-12
**Status**: Implementation

## Goal

Add spot checks -- quick observations at a surf spot without surfing. Captures "negative data" for future ML recommendations and enables a smooth check -> session conversion flow.

## Data Model

### `SurfLogBase` (abstract)
Extract shared fields from `SurfSession`: `datetime`, `crowd_rating`, `surf_condition_rating`, `wave_size`, `comment`, `created_at`, `updated_at`. FK fields (`surfspot`, `user`) stay on each child model to preserve existing `related_name` values.

### `SurfSpotCheck(SurfLogBase)`
- `surfspot` FK (related_name=`"checks"`), `user` FK (related_name=`"spot_checks"`)
- UniqueConstraint: `[surfspot, datetime, user]`
- No extra fields beyond base for MVP

### `SurfSession(SurfLogBase)` -- refactored
- Keeps `personal_rating`, all Garmin fields, `favorite`, `title`
- Existing DB table unchanged (abstract base = code-only refactor, zero SQL)

## UX

### Entry points
1. **Home page**: horizontal scrollable spot cards (favorites + recent). Tap -> check_create
2. **Spot detail header**: "Quick Check" button alongside title, always visible

### Check-to-Session conversion
Pre-fill session create form with check data. On save: create session, delete check.

### Log integration
- `session_list`: separate "Spot Checks" section below sessions
- Spot detail Log tab: checks section below sessions
- Visual distinction: amber left border + "Check" badge

### Detail page
Minimal page: check overview + hourly weather timeline + convert/edit/delete actions.

## Shared components (DRY)
- `includes/weather_timeline.html` -- extracted from session_detail
- `includes/ratings_display.html` -- shared rating cards
- `includes/log_entry_row.html` -- shared list row for sessions/checks

## URLs
```
spots/<int:spot_id>/checks/create/
checks/<int:check_id>/
checks/<int:check_id>/edit/
checks/<int:check_id>/delete/
checks/<int:check_id>/convert/
```

## Files
- `surf/models.py` -- SurfLogBase + SurfSpotCheck
- `surf/forms.py` -- SurfSpotCheckForm
- `surf/views.py` -- 5 new views + modify home, session_list
- `surf/urls.py` -- 5 new URL patterns
- `surf/admin.py` -- register SurfSpotCheck
- `surf/templates/surf/includes/` -- 3 new partials
- `surf/templates/surf/check_create.html`, `check_detail.html` -- new
- `surf/templates/surf/home.html`, `spot_detail.html`, `session_list.html`, `session_detail.html` -- modified
