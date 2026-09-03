# ADR 002: HTMX + Alpine.js + Tailwind CSS over SPA framework

[Decision index](README.md)

**Date**: Project inception
**Status**: Active

**Decision**: Use server-rendered Django templates with HTMX for partial updates, Alpine.js for client-side state, and Tailwind CSS for styling.

**Rationale**: This stack keeps the architecture simple (one language, one deployment), avoids the complexity of a separate frontend build/deploy pipeline, and is fast to iterate on. Django templates with HTMX handle 95% of interactivity needs for this app (form submissions, partial page updates, filtering).

**Alternatives considered**:
- React + Django REST Framework: Much more complex, separate frontend deployment, overkill for server-driven UI. Would make sense only if native mobile apps are needed.
- Vue.js / Svelte: Same drawbacks as React, slightly simpler but still a separate build pipeline.
- Next.js: Would require moving entirely out of Django ecosystem.

**Future note**: If cross-platform mobile apps are needed, add an API layer (DRF/Django Ninja) alongside the existing Django views. The business logic in `services.py` is already decoupled from views, making this straightforward. PWA is the recommended first step toward mobile.

