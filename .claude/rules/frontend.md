---
paths:
  - "**/templates/**"
  - "**/theme/**"
---

# Frontend Rules

- Stack: **HTMX + Alpine.js + Tailwind CSS v4** with server-rendered Django templates
- Do NOT suggest React, Next.js, Vue, or SPA patterns
- Mobile-first responsive design using Tailwind utility classes
- HTMX for server communication (partial page updates), Alpine.js for client-side state

## Dev CSS Rebuild
Docker dev mounts `./services/surfhub:/app`, overriding container-built CSS. When adding new Tailwind classes:
- Option 1: `cd services/surfhub/theme/static_src && npm run build` (one-off) or `npm run dev` (watch)
- Option 2: `docker compose down && docker compose up -d --build` (remove volume mount temporarily)

## Static Files — Source vs Build Output
Two directories look similar but serve different purposes. **Always verify the path before editing.**

| Path | Role | Editable? |
|------|------|-----------|
| `theme/static_src/src/styles.css` | CSS source (Tailwind) | **Yes** |
| `theme/static_src/js/` | App JS source (chart-colors, conditions-viz) | **Yes** |
| `theme/static_src/vendor/` | Vendored libs (HTMX, Alpine, Leaflet) | No — use `make vendor` |
| `theme/static/css/dist/` | Compiled CSS output | **Never** — auto-generated |
| `static/js/`, `static/css/` | collectstatic output | **Never** — auto-generated |

## Design System
- **Design tokens** defined in `theme/static_src/src/styles.css` — read it for available colors, fonts, spacing
- **Use semantic tokens** (`bg-primary`, `text-danger`) not raw Tailwind colors (`bg-blue-600`)
- **JS chart colors**: use `WC.*` global from `chart-colors.js`, not hardcoded hex values

## Components
- Reuse existing components in `templates/components/` — read the template files for available variants, sizes, and parameters
- **Hints** (`hint.html`): keep text under ~25 words. Constants must be passed via context, never hardcoded in templates
