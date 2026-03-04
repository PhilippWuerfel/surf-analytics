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

## PR 2: Navigation Restructure -- IN PROGRESS

**Goal**: Replace Home/Spots/Sessions nav with Home/Spots/Log/Plan. Remove redundant page headers. Keep it simple -- no skeleton code for unbuilt features.

### New Navigation (4 items with emoji icons)

| Nav Item | Icon | URL | Purpose |
|----------|------|-----|---------|
| Home | 🏠 | `/` | Recent activity + placeholder text for upcoming features |
| Spots | 📍 | `/spots/` | Spot management (list, detail, CRUD, map) |
| Log | 📓 | `/sessions/` | Session journal + analysis |
| Plan | 🗓️ | `/plan/` | Surf planning (placeholder) |

### Home Page

Simple layout, no skeleton backend code:
- Placeholder text sections describing upcoming features (top spots today, best windows next 3 days, personalized recommendations)
- Real data: recent 3 sessions with spot name, date, wave_size badge, ratings
- No page heading (self-explanatory from nav)

Condition scoring and recommendation logic will be built when the recommendation system is implemented (Phase 2 roadmap). Until then, placeholders describe what's planned.

### Nav Changes
- `sm:` breakpoint for desktop nav (visible at 640px+, works at 150% zoom)
- Mobile hamburger menu via Alpine.js for < sm breakpoint
- Active state highlighting via `nav_active` context variable on all views
- Removed redundant page headers (spot count on Spots, session count on Log)

### Plan Page
Simple placeholder: heading, feature description, link to spots.

### Files

| File | Change |
|------|--------|
| `templates/base.html` | 4-item nav with icons, mobile hamburger, active state, sm: breakpoint |
| `surf/urls.py` | Add `plan` URL |
| `surf/views.py` | Simplify `home()` (recent sessions only), add `plan()`, add `nav_active` to all views |
| `surf/templates/surf/home.html` | Placeholder sections + recent activity |
| `surf/templates/surf/plan.html` | New placeholder template |
| `surf/templates/surf/session_list.html` | Rename title to "Log", remove header |
| `surf/templates/surf/spot_list.html` | Remove header, keep action buttons |
| `surf/tests.py` | Test home view, plan view, nav_active |

---

## PR 3: UX Polish + Mobile

**Goal**: Fix remaining UX issues from walkthrough. No model changes.

### Breadcrumbs
- Add `{% block breadcrumbs %}` to base.html
- Spot detail: `Spots > Biscarrosse Plage`
- Session detail: `Log > Biscarrosse Plage - Apr 25, 2025`
- Edit/create pages: `Spots > Biscarrosse Plage > Edit`

### Spot Detail Tabs
- Show data counts on tabs: "Personal (3 sessions)", "History" greyed if empty

### Spot Create Form
- Collapse "Condition Preferences" section behind Alpine.js toggle (default collapsed)
- Change lat/lng to `type="text" inputmode="decimal"` for negative number support on mobile

### Mobile Fixes
- Session detail: stack title + buttons vertically
- Session list filters: collapsible filter drawer on mobile (Alpine.js)
- Spot detail forecast cards: tighter spacing on mobile

### Direction Clarity
- Add "from" label to swell/wind directions in forecast display (e.g. "from 295 NW")

### Files

| File | Change |
|------|--------|
| `templates/base.html` | Breadcrumb block |
| `surf/templates/surf/spot_detail.html` | Breadcrumb, tab badges, direction labels |
| `surf/templates/surf/session_detail.html` | Breadcrumb, mobile layout |
| `surf/templates/surf/session_list.html` | Collapsible filters on mobile |
| `surf/templates/surf/spot_create.html` | Collapsible conditions, lat/lng input type |
| `surf/tests.py` | Breadcrumb rendering tests |

---

## PR Sequence

```
PR 1 (Session Improvements)  -- DONE
  ↓
PR 2 (Nav Restructure)       -- IN PROGRESS
  ↓
PR 3 (UX Polish)             -- pending
```

## Verification

After each PR:
1. `cd services/surfhub && uv run ruff format . && uv run ruff check .`
2. `pytest .` (or `docker compose exec surfhub pytest .`)
3. Manual browser check of affected views (desktop + mobile viewport)

## Open Questions

1. **Alerts in Feed**: Defer to Phase 3 (roadmap). Home page structure supports adding an "Alerts" section later.
2. **Distance unit**: Need to verify whether `session.distance` values from Garmin CSV are in meters or km.
