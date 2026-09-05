# Web Development

- Use server-rendered Django templates with HTMX for server communication,
  Alpine.js for local state, and Tailwind CSS v4 for styling.
- Do not introduce React, Next.js, Vue, or a separate SPA without changing the
  accepted web-architecture decision.
- Design mobile-first and preserve semantic markup, keyboard access, focus
  behavior, and readable error states.
- Render spot and session detail times in `spot_tz` with Django's
  `{% timezone %}` tag. Render list-view times in UTC with an explicit label.
- Edit JavaScript under `services/surfhub/theme/static_src/js/` and CSS under
  `services/surfhub/theme/static_src/src/`; never edit collected
  `services/surfhub/static/` output.
- Treat `theme/static_src/vendor/` as downloaded output managed by
  `scripts/fetch-vendor-js.sh` and its checksum manifest.
- Read `theme/static_src/src/styles.css` for design tokens. Prefer semantic
  tokens and reuse templates under `services/surfhub/templates/components/`.
- Use the `WC.*` globals from `chart-colors.js` for chart colors.
- Rebuild frontend output with `make assets`; use the browser workflow for
  user-visible changes.
