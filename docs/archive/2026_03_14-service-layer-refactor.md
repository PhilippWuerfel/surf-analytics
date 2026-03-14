# Service Layer Architecture Refactor

## Problem

`surf/views.py` (1372 lines) mixes HTTP handling with data assembly, timezone conversion, permissions, queryset building, and serialization. Business logic leaks into views — timezone conversion repeated 4x, forecast serialization inline, filter/sort mixed with rendering. This makes views hard to test, hard to reuse (future JSON API would duplicate data assembly), and hard to navigate.

## Solution

Formalize a 3-layer architecture: **Views → Services → Data Access**.

- **Views** (single views.py): HTTP concerns only — authenticate, extract form data, call service, pick template, return response. 5-15 lines per view.
- **Services** (services/ package, split by capability): Data assembly, business rules, orchestration. Returns dicts or model instances. Never sees HTTP objects.
- **Data Access** (models, weather/services.py, utils.py): Already clean, minimal changes.

### Service layer boundary

Services decouple from **Django HTTP**, not from **Django ORM** (following Sentry, HackSoft Django Styleguide patterns).

- Services **never import**: `django.http`, `django.forms`, `django.views`, `django.contrib.messages`
- Services **can import**: `django.db.models`, `django.utils.timezone`, app models, utils
- Views pass `form.cleaned_data` (plain dict) to services, never Form objects

### Service modules (by capability)

| Module | Responsibility |
|--------|---------------|
| `forecast.py` | Forecast data assembly, staleness check + Celery dispatch |
| `weather_context.py` | Session/check hourly weather context |
| `analytics.py` | Chart data, preference derivation (moved from services.py) |
| `queries.py` | Queryset builders, permissions, spot/session filtering |
| `sessions.py` | Create/update helpers, timezone conversion |
| `recommendations.py` | Spot recommendation scoring (stub, moved from services.py) |

### Why capability-based (not entity-based)

Views are composition points (spot_detail calls forecast + analytics + queries). Services are building blocks. Organizing services by what question they answer makes them reusable across views. Views stay organized by URL/resource for findability.

## Migration (4 phases, each independently shippable)

1. Create services/ package, move existing services.py code
2. Extract view helpers (_serialize_day_forecast_json, _get_hourly_weather, etc.) into services
3. Extract context assembly from views into services (views become 5-15 lines)
4. Update tests + add service unit tests
