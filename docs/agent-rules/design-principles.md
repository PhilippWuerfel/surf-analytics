# Design Principles

- Preserve the server-rendered Django monolith unless an accepted decision
  changes that architecture.
- Keep HTTP, domain, persistence, task, and external-provider concerns distinct.
- Keep entrypoints thin: validate input, establish identity and authority, then
  delegate to capability-oriented services.
- Make dependencies and data flow explicit; prefer navigable code over hidden
  indirection.
- Keep abstractions near their first use and extract them only for demonstrated
  reuse or a stable boundary.
- Favor reversible choices while product requirements remain uncertain.
- Design important behavior so developers and agents can observe and verify it.
- Keep core development paths usable without unnecessary production
  dependencies when practical.
