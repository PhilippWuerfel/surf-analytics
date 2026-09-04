# Security

## Trust Boundaries

- Treat request data, uploaded CSV files, network responses, task payloads, and
  generated output as untrusted until validated.
- Authenticate and authorize before protected reads, writes, redirects, or
  queued side effects.
- Verify spot visibility, ownership, and user scope where authentication alone
  is insufficient.
- Treat HTMX, Alpine.js, hidden fields, and other client state as presentation,
  not security enforcement.

## Data And Secrets

- Keep deliberately public spot data separate from private and user-specific
  data.
- Keep development secrets in ignored `.envs/` files and production secrets in
  the approved deployment environment.
- Sanitize external and internal errors before returning them to users or
  telemetry.
- Validate uploads by expected structure and size; retain them only when the
  product requires it.

## External Systems And Production

- Use least-privilege credentials and do not weaken host, certificate,
  checksum, or signature verification for convenience.
- Preserve the fail-loud production configuration and HTTPS/HSTS boundary in
  [`production-platform.md`](../decisions/production-platform.md).
- Keep Sentry optional and privacy-conservative; do not enable PII, request-body,
  local-variable, or log capture without a reviewed need.
