# Architecture

Current system map for developers and agents. Stable product and domain contracts
live in [`specs/`](specs/), rationale in [`decisions/`](decisions/), and future
work in [`ROADMAP.md`](ROADMAP.md).

## System Context

Surf Analytics is a containerized Django monolith. Django renders the web UI,
PostgreSQL stores application and weather data, and Celery performs background
work through Redis.

```text
Browser
  -> nginx (production)
    -> Django views -> templates
      -> capability services -> Django ORM -> PostgreSQL
      -> Celery tasks -> Redis -> workers
        -> Open-Meteo / StormGlass
        -> local FES2022b tide data
```

There is no separate SPA or public API application.

## Runtime Components

| Component | Responsibility | Source |
|---|---|---|
| Django / Gunicorn | HTTP, authentication, server rendering, domain orchestration | `services/surfhub/` |
| PostgreSQL 18 | Users, surf records, preferences, schedules, and cached environmental data | `docker-compose*.yml` |
| Celery worker | Forecast, history, tide, analytics, and notification jobs | `surf/tasks.py`, `weather/tasks.py`, `users/tasks.py` |
| Celery Beat | Database-backed periodic scheduling | `django-celery-beat`, configured in Django settings |
| Redis 8 | Celery broker and result backend | `docker-compose*.yml` |
| nginx | Production TLS termination and reverse proxy | `nginx/prod/` |
| Flower | Celery task inspection | Compose service in development (host port 5555 by default) |

Development and production use separate Compose files. Production runs the
same Django image for Gunicorn, Celery workers, Beat, and Flower on one host.

In development, every checkout is its own Compose project named after its
directory; services reach each other by service name, and host ports come from
`WEB_PORT`, `POSTGRES_HOST_PORT`, and `FLOWER_PORT` (Redis is not published).
A Git worktree gets its own database, Redis, and images from
`scripts/worktree-setup.sh` and loses them with `scripts/worktree-teardown.sh`.
The read-only FES2022b files stay in the primary checkout and reach a
worktree's worker through `FES2022B_DIR`. Development containers bind-mount
`services/surfhub` at `/app` and use the image's virtual environment at
`/opt/venv`, outside that mount, so they write no files into the checkout.

## Code Map

| Path | Owns |
|---|---|
| `services/surfhub/surf/` | Spots, sessions, spot checks, preferences, analytics, scoring, and recommendations |
| `services/surfhub/surf/services/` | Capability-oriented domain, query, import, forecast, and presentation services |
| `services/surfhub/weather/` | Provider clients, environmental data, sun calculations, tides, and related tasks |
| `services/surfhub/users/` | Email-based identity, verification, settings, and user tasks |
| `services/surfhub/surfhub/` | Settings, root URLs, Celery configuration, units, and error reporting |
| `services/surfhub/templates/` | Shared templates, include components, and Django Cotton components under `cotton/ui/` |
| `services/surfhub/theme/static_src/` | Tailwind source, first-party JavaScript, and downloaded browser dependencies |
| `prototypes/` | Disposable analysis and provider experiments; not production code |
| `scripts/` | Backup, production deployment, and worktree setup/teardown operations |
| `docs/` | Current product, architecture, rationale, and plans |

## Boundaries

- Views validate requests, establish permissions, call services, and return
  responses.
- Services are organized by capability. They may use the ORM but do not depend
  on HTTP, forms, views, or Django messages.
- PostgreSQL is the source of truth for application data and the weather cache.
  Request paths read cached data; external fetches run as Celery tasks.
- `SurfSpot` contains shareable location data. Preferences, statistics,
  sessions, and checks remain scoped to a user where required.
- Django templates own server-rendered markup. HTMX handles server interaction,
  Alpine.js local browser state, and Tailwind CSS styling. Django Cotton composes
  reusable components; Basecoat supplies standard component styles.
- Generated static output and downloaded vendor assets are derived from
  `theme/static_src/` and its build/download scripts.

## Web UI

Cotton components use explicit inputs and `only` context isolation. Bound Django
widgets retain validation and field values; forms pass CSRF tokens explicitly
across isolated component boundaries. Basecoat supplies CSS, while Alpine.js,
HTMX and native HTML controls handle interaction. Components use the `c-ui.*`
namespace; no additional base template or page-specific stylesheet is required.

### Shared component contract

Paths below are under `services/surfhub/templates/cotton/ui/`. Every caller uses
`only`, including nested component calls. Presentation primitives accept `class`
and forward unconsumed attributes to their root (including Alpine `@click`,
escaped `::` bindings and HTMX attributes); slot content is evaluated in the
caller's context. The spot `favorite` adapter has its own narrower contract below.

- `button` takes `type` (default `button`) and `variant` (default `primary`).
  `link` takes `href` and `variant` (default `outline`). `badge` defaults to
  `secondary`; `card` wraps its slot in a section. Variants use Basecoat names.
- `icon` takes `name`; `empty` takes `heading`, `description` and an optional
  action slot. Icons are decorative; icon-only controls supply accessible labels.
- `field` takes a Django BoundField. It renders the existing widget unchanged,
  its label, help and errors; checkboxes use checkbox-first layout and hidden
  fields render without a label. Wrapper attributes do not replace widget
  attributes. Pass `:country-search="True"` for the existing searchable country
  widget. Forms retain ownership of multipart encoding, non-field/hidden-field
  error summaries and CSRF. Grouped radio/multi-widget layouts remain with their
  page templates until their conversion requires an extension.
- `control` opts a custom-widget slot into component styling without rendering
  or replacing a widget. Callers own labels, IDs, values, help/errors and Alpine
  state; use Basecoat's `field` child layout or explicit `input`/`select`/`textarea`
  classes. Inline spot ranges and CSV radio/drop-zone compositions use it.
- `alert` takes `variant` (`info`, `warning`, `success`, `danger`; default `info`) and optional
  `border="left"`; content is a slot, with no implicit title/icon or live-region
  role. Callers supply `role="alert"` for validation errors.
- `hint` takes `text` and owns compact pointer/click/keyboard help, viewport-bounded
  tooltip placement, Escape dismissal and accessible expanded/described-by state.
  `spinner` takes optional `label` and `size` (`sm`, `md`, `lg`), preserving the
  centered loading indicator with a status role and fallback accessible label.
- `delete-dialog` takes a page-unique `dialog-id`, `title`, `description`,
  `delete-url`, explicit `csrf-token`, and optional `trigger-label`/`confirm-label`
  (both default to `Delete`). It owns a compact trash trigger, a native modal,
  autofocus Cancel form and separate POST form. Escape/backdrop dismissal and
  opener focus restoration are retained. Do not override its `x-data` state.
- `favorite` is the spot-specific HTMX adapter, not a generic session favorite:
  pass `spot` and `is-favorite`; the enclosing Alpine state supplies
  `syncFavorite(wrapper)`. Its existing star partial and cookie-based CSRF
  integration survive outerHTML swaps, retaining yellow/gray filled/outline stars.

Basecoat styling opts in at explicit `.ui` components, not page/body wrappers.
`components.css` starts each scope at the component's parent and excludes its
non-`.ui` siblings: Basecoat's bare selectors must match component elements as
descendants, not as scope roots. It also excludes `[data-ui-visualization]`,
`.leaflet-container` and `.js-plotly-plot` interiors. Keep specialized visualization wrappers outside
component roots or mark them `data-ui-visualization` when nesting in a card.
The weather visualization already marks its boundary. Do not import Basecoat's
base reset or replace the chart color/geometry implementations. Semantic tokens
remain in `src/styles.css`; the existing action/accent colors and Tailwind radii
remain authoritative outside components.

The spot list, detail header/actions/tab controls, create/edit/upload forms and
Insights/Log standard controls use these components. Personal spot preferences
are edited inline in Insights; there is no standalone preferences page. The notes
and preferences HTMX partials retain their swap roots and interaction state.
Session and spot-check list/create/edit/detail surfaces and their log/list rows
also use shared components, including native deletion dialogs. Home, Map and Plan
standard controls/cards, shared navigation/messages, user settings and browser
account flows use the same namespace. Informational pages remain prose documents;
their copy and structure do not require component wrappers. Email templates and
Django admin are outside this browser-component conversion.

Superseded button, form-field, alert, hint, badge, delete-modal and spinner
includes are removed. `components/infinite_scroll_trigger.html` remains a
legitimate HTMX partial using the Cotton spinner; `components/spot_info_box.html`
remains spot-domain presentation. Leaflet maps, direction pickers, chart panels
and surf/weather chart interiors remain specialized visualization components.

## Main Data Flows

### Page request

1. A Django view validates input and permissions.
2. The view composes capability services.
3. Services query or update models through the ORM.
4. The view returns a full template or HTMX partial.

### Forecast and history

1. Celery Beat or a user action queues per-spot work.
2. Workers fetch Open-Meteo forecasts or StormGlass historical conditions.
3. Normalized UTC, metric records are stored in `WeatherData`.
4. Pages read the database without waiting on a provider request.

### Tides

1. A worker extracts per-spot harmonic constituents from read-only FES2022b
   files when those files are available.
2. Daily tasks calculate ten-minute tide predictions from stored constituents.
   Re-extracting a spot replaces all of its stored predictions; the daily
   backfill restores past session and spot-check dates.
3. Forecast and log views combine predictions with spot-local presentation.

### Static assets

1. npm builds Tailwind CSS from `theme/static_src/src/styles.css`, importing
   `components.css` for shared Basecoat styles, plus `spots.css`, `logs.css`,
   `home-map-plan.css` and `shell-accounts.css` for domain/shell composition.
   Both `npm run dev` and `npm run build` use this entry and produce
   `theme/static/css/dist/styles.css`, loaded once by `templates/base.html`.
   Basecoat is an npm build dependency; its JavaScript runtime is not loaded.
2. `fetch-vendor-js.sh` downloads pinned browser libraries and verifies hashes.
3. Django `collectstatic` assembles production output served through the
   production web stack.

## Cross-Cutting Invariants

- Store measurements in metric units and convert for display through
  `surfhub/units.py`.
- Store timestamps in true UTC. Render spot-related detail in the spot timezone
  and label UTC list views explicitly.
- Enforce visibility, ownership, and user scope on the server.
- Production must fail on missing required secrets and preserve its HTTPS/HSTS
  boundary.
- Sentry is optional and privacy-conservative; Docker logs and `/health/` are
  the default operational surface.

## External Dependencies

- Open-Meteo: forecast wind and marine conditions, without an API key.
- StormGlass: historical conditions, when its key is configured.
- FES2022b via pyTMD: local tide-constituent extraction and prediction.
- SMTP: account verification and password-reset email.
- Sentry: optional production error reporting.

## Current Decisions

The concise index in [`decisions/README.md`](decisions/README.md) routes readers
to the rationale for these boundaries. Load only records relevant to a change.
