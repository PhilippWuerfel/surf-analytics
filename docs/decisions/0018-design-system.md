# ADR 018: Design token system and component library

[Decision index](README.md)

**Date**: 2026-03-12
**Status**: Active

**Decision**: Establish a design system using Tailwind v4 `@theme` tokens in CSS (not JS config) and Django template includes as reusable components (`button.html`, `badge.html`). Define semantic color tokens (primary, danger, accent, success), text hierarchy tokens (text, text-secondary, text-muted), and font tokens. Use Heroicons (inline SVG) as the standard icon set.

**Rationale**: The frontend had grown organically with inconsistent button styles (10+ variations), duplicated inline `<style>` blocks across 6 auth templates, mixed icon approaches (emoji, inline SVG, text), and hardcoded color values. Before building new features (recommendations, alerts, trip planner), the frontend needed a unified foundation. Django template includes provide a lightweight component system without custom template tags or JS framework overhead.

**Key decisions**:
- Tailwind v4 `@theme` in CSS over v3 JS config: v4's CSS-first approach keeps tokens alongside base styles in one file
- Template includes over custom template tags: Simpler, no Python code, `{% include with %}` handles all current needs
- Heroicons over emoji: Consistent sizing, proper accessibility attributes, works at all display densities
- `form:not(.toolbar)` CSS scoping: Form inputs get `block w-full` by default; filter toolbar forms opt out with `class="toolbar"`
- Alpine.js modals over `confirm()`: Richer UX for destructive actions, consistent pattern across spot/session/check delete

**Alternatives considered**:
- CSS custom properties without Tailwind: Would lose utility-first workflow and require manual class authoring
- Django custom template tags for components: More powerful but heavier — includes cover current needs
- React/Vue component library: Violates the server-rendered architecture decision (ADR-002)
- Icon font (Font Awesome): Larger bundle, less flexible than inline SVG

**Scope**: Phase 1 (tokens + components) and Phase 2 (navigation + action bars) complete. Text color token adoption is incremental — templates switch to `text-text-*` as they're touched in future work.

