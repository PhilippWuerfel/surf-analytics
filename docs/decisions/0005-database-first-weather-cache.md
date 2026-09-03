# ADR 005: Database-first weather caching

[Decision index](README.md)

**Date**: 2025
**Status**: Active

**Decision**: Cache all weather data in PostgreSQL via the `WeatherData` model. Views always read from DB, never call APIs directly.

**Rationale**: Decouples the user experience from API availability and latency. Users get instant page loads from cached data. Background Celery tasks handle the slow API fetching asynchronously.

**Trade-off**: Data can be up to 2 hours old. Acceptable for surf forecast use case where conditions don't change minute-to-minute.

