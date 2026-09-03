# Frontend Rules

- Use server-rendered Django templates with HTMX, Alpine.js, and Tailwind CSS v4.
- Do not introduce React, Next.js, Vue, or SPA patterns.
- Design mobile-first and verify desktop and mobile layouts.
- Use HTMX for server communication and Alpine.js for local client state.
- Render spot and session detail times in `spot_tz` with Django's `{% timezone %}` tag.
- Render list-view times in UTC with an explicit timezone label.

## Static Sources

- Edit JavaScript only under `services/surfhub/theme/static_src/js/` when a source file exists.
- Never edit generated `services/surfhub/static/js/` collectstatic output.
- Docker development mounts may override image-built CSS. Rebuild source CSS with
  `cd services/surfhub/theme/static_src && npm run build`, or rebuild the stack.

## Design System

- Read `services/surfhub/theme/static_src/src/styles.css` for available design tokens.
- Prefer semantic tokens such as `bg-primary` and `text-danger` over raw palette colors.
- Use the `WC.*` globals from `chart-colors.js` for chart colors.
- Reuse components from `services/surfhub/templates/components/` and inspect their supported arguments first.
- Keep hint copy concise. Pass constants through context rather than hardcoding them in templates.
