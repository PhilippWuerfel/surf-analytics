# ADR 024: Service layer as capability-based package

[Decision index](README.md)

**Date**: 2026-03-14
**Status**: Active (supersedes ADR-006)

**Decision**: Split monolithic `services.py` into a `services/` package organized by capability: `forecast.py`, `analytics.py`, `queries.py`, `weather.py`, `recommendations.py`. Services decouple from Django HTTP (never import `django.http`, `django.forms`, `django.views`, `django.contrib.messages`) but use Django ORM freely. Views pass `form.cleaned_data` to services, never Form objects.

**Rationale**: 3-layer architecture (Views → Services → Data Access) following Sentry / HackSoft Django Styleguide patterns. Decoupling from HTTP (not ORM) is the practical professional consensus — wrapping ORM in pure Python adds boilerplate without enabling a realistic migration path. Capability-based organization (what question does this answer?) makes services reusable across views. Views stay organized by URL/resource.

**Alternatives considered**:
- Entity-based services (spot_service.py, session_service.py): Creates god-objects that grow unbounded as features cross entities
- Full ORM decoupling (repository pattern): Adds abstraction layer with no realistic migration benefit for a Django monolith
- Split views by capability too: Views are composition points (spot_detail calls forecast + analytics + queries) — splitting them fragments the HTTP layer unnecessarily

