# ADR 009: Celery Beat with database scheduler

[Decision index](README.md)

**Date**: 2025
**Status**: Active

**Decision**: Use django-celery-beat with `DatabaseScheduler` for periodic tasks instead of file-based or static schedules.

**Rationale**: Schedules are stored in PostgreSQL, manageable via Django Admin. Tasks can be added, modified, or disabled without code deployment.

