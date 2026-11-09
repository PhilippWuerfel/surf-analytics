# Web Architecture

**Last reviewed:** 2026-10-03
**Status:** Accepted

## Context

Surf Analytics is a small server-driven product whose interactions do not
justify a separate frontend application and deployment pipeline.

## Decision

Render HTML with Django templates, use HTMX for server interactions, Alpine.js
for local browser state, and Tailwind CSS v4 for styling. Keep semantic design
tokens in CSS and reusable UI primitives as Django template components.

Use Django Cotton for reusable template composition and Basecoat for standard
component styles across the application. This changes the component technology,
not the existing content, layout or server-rendered interaction model.

Treat a responsive PWA as the first mobile path. Add an API only for a concrete
cross-platform consumer.

## Consequences

- The browser layer shares the Django release and authorization boundary.
- JavaScript stays focused on progressive interaction and visualization.
- Retain HTMX 1.9.12: a newer major needs separate CSRF/event integration work,
  not just a vendor version bump. This is a compatibility choice, not a claim
  of indefinite upstream support. Reviewed URLs and hashes live in
  [`fetch-vendor-js.sh`](../../services/surfhub/scripts/fetch-vendor-js.sh) and
  [`vendor.sha256`](../../services/surfhub/scripts/vendor.sha256).
- Design tokens and shared components are preferred over one-off styling.
- Cotton provides inputs, slots and attribute forwarding, not automatic context
  isolation or accessibility. Components use explicit inputs and isolated
  context; forms retain Django validation and CSRF protection.
- Maps and surf/weather visualizations keep their specialized implementations.

## Alternatives

- React, Vue, Next.js, or another SPA would add a second application boundary
  without solving a current requirement.
- Extending a bespoke include-based component API would duplicate composition
  features already provided by Cotton. Plain includes remain useful for
  page-specific partials.
- shadcn/ui would require React integration; Basecoat offers HTML/Tailwind
  primitives compatible with the existing server-rendered boundary.
