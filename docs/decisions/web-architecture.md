# Web Architecture

**Last reviewed:** 2026-09-03
**Status:** Accepted

## Context

Surf Analytics is a small server-driven product whose interactions do not
justify a separate frontend application and deployment pipeline.

## Decision

Render HTML with Django templates, use HTMX for server interactions, Alpine.js
for local browser state, and Tailwind CSS v4 for styling. Keep semantic design
tokens in CSS and reusable UI primitives as Django template components.

Treat a responsive PWA as the first mobile path. Add an API only for a concrete
cross-platform consumer.

## Consequences

- The browser layer shares the Django release and authorization boundary.
- JavaScript stays focused on progressive interaction and visualization.
- Design tokens and shared components are preferred over one-off styling.

## Alternatives

- React, Vue, Next.js, or another SPA would add a second application boundary
  without solving a current requirement.
- Custom Django component machinery is unnecessary while template includes
  cover the component needs.
