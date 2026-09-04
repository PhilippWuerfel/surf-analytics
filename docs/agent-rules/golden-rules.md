# Golden Rules

- Use the repository's declared uv, npm, Django, and Docker toolchains and
  sources of truth.
- Never bypass required tests, hooks, deployment checks, branch protection, or
  security controls.
- Enforce authentication, authorization, ownership, validation, and sensitive
  decisions on the Django server, never only in browser-controlled code.
- Keep private spots, sessions, checks, preferences, and analytics behind their
  approved access boundaries.
- Store measurements in metric units and timestamps in true UTC; convert only at
  documented boundaries.
- Never expose secrets or personal data in source, logs, fixtures, telemetry,
  examples, or tool output.
- Change source assets rather than generated or downloaded output.
- Update governing documentation when behavior, contracts, or architecture
  change.

Keep this file short. Add an absolute only for a broad, material project risk.
