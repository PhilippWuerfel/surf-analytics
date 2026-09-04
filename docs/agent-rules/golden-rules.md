# Golden Rules

Short, portable absolutes that apply across development tasks. Adopting projects
copy applicable baseline bullets verbatim and in order, omit inapplicable bullets
deliberately, and add project-specific absolutes without rewriting the baseline.

- Use the repository's declared toolchain, commands, and sources of truth.
- Never bypass required tests, hooks, branch protection, or security controls to
  obtain a successful result.
- Enforce authentication, authorization, validation, and sensitive decisions at
  a trusted boundary, never only in client-controlled code.
- Keep protected data behind the project's approved data-access boundaries.
- Never expose secrets or sensitive data in source, logs, fixtures, telemetry,
  examples, or tool output.
- Update governing documentation when behavior, contracts, or architecture
  change.

- Store measurements in metric units and timestamps in true UTC; convert only at
  documented boundaries.

Keep this file short. Add an absolute only when violating it creates a material
project risk and the rule applies broadly.
