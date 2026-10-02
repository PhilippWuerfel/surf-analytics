# Security

## Assessing Security Findings

- Verify assumptions against code, configuration, and existing evidence.
  Scanner severity and version numbers alone do not establish a need for action.
- Distinguish concrete attack paths, relevant operational risks, and findings
  with no identified application path. State uncertainty without automatically
  turning it into additional work.
- Propose proportionate measures. If essential information is missing, identify
  the specific question and the smallest check needed to answer it.
- Discuss additional investigations or changes before proceeding. Avoid broad
  audits, precautionary redesigns, or repeated checks without a concrete reason.

## Trust Boundaries

- Treat client input, files, network responses, webhooks, and model output as
  untrusted until validated.
- Authenticate and authorize at a trusted boundary before protected reads,
  writes, or side effects.
- Verify resource ownership or tenant access where authentication alone is not
  sufficient.
- Treat client-side session and permission state as presentation, not security
  enforcement.

## Data And Secrets

- Minimize access to sensitive data and keep deliberately public access separate
  from private paths.
- Do not commit, log, expose, or include secrets and personal data in fixtures or
  examples.
- Sanitize external errors before returning them to users or telemetry.
- Validate uploads and binary input by supported type and size; retain them only
  when the product requires it.

## External Systems

- Use least-privilege credentials and permissions.
- Do not execute unverified network content or weaken host, certificate, or
  signature verification for convenience.
- Validate AI-generated output before using it in trusted operations or
  persistence. Do not grant autonomous side effects implicitly.

## Project Secrets

- Keep development secrets in ignored `.envs/` files and production secrets in
  the approved deployment environment.

## Production Security

- Preserve the fail-loud production configuration and HTTPS/HSTS boundary in
  [`production-platform.md`](../decisions/production-platform.md).
- Keep Sentry optional and privacy-conservative; do not enable PII, request-body,
  local-variable, or log capture without a reviewed need.
