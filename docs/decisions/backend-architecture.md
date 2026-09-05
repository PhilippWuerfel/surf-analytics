# Backend Architecture

**Last reviewed:** 2026-09-03
**Status:** Accepted

## Context

The application needs reusable domain behavior without adding layers that hide
Django or make a small monolith harder to navigate.

## Decision

Keep one Django application boundary with thin views and capability-oriented
services. Views own HTTP validation and response composition; services may use
the ORM directly but do not depend on HTTP, forms, views, or messages.

Use Pydantic selectively for structured service outputs that cross boundaries.
Keep natural model, queryset, Celery metadata, and template-context results in
their native shapes.

## Consequences

- `services/surfhub/surf/services/` is organized by questions and capabilities,
  not entity repositories.
- Business behavior is reusable by tasks and future transports without
  abstracting away the ORM.
- Typed DTOs are introduced only where they clarify a real data contract.

## Alternatives

- Logic-heavy views make behavior difficult to test and reuse.
- A repository layer and universal DTOs add indirection without a current
  database or transport migration need.
