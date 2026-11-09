# Decisions

Decision records explain consequential, non-obvious choices whose current
rationale helps maintainers avoid reopening the same question. The complete
boundary between document types is defined in the
[documentation ownership table](../agent-rules/documentation.md#ownership).

## Current Decisions

| Topic | Decision | Status |
|---|---|---|
| [Authentication](authentication.md) | Email identity with application-managed verification | Accepted |
| [Backend architecture](backend-architecture.md) | Django monolith with capability-oriented services | Accepted |
| [Web architecture](web-architecture.md) | Server-rendered Django with HTMX, Alpine.js, Tailwind, Basecoat and Cotton | Accepted |
| [Domain data model](domain-data-model.md) | Shared spots with user-scoped preferences and separate log types | Accepted |
| [Data conventions](data-conventions.md) | Metric storage, centralized conversion, and true UTC | Accepted |
| [Weather data](weather-data.md) | Database-first asynchronous weather and local tide pipeline | Accepted |
| [Recommendation scoring](recommendation-scoring.md) | Explainable weighted condition scoring | Accepted |
| [Production platform](production-platform.md) | Single-host Compose with fail-loud security and optional Sentry | Accepted |
| [Repository workflow](repository-workflow.md) | Locally operative adoption of the portable upstream baseline | Accepted |

## Lifecycle

- Add a record only when a maintainer could reasonably revisit a consequential
  choice without understanding its tradeoffs.
- Keep one short record per independently changeable topic and use a stable,
  lowercase, dash-separated topic name without a sequence number.
- Use `Proposed` while a new topic has no accepted choice and `Accepted` once the
  choice is adopted.
- Update the topic in place when its context, choice, or rationale changes.
- Keep earlier rationale only while it explains a current constraint,
  compatibility requirement, migration, or recurring question.
- Use Git for ordinary history and delete obsolete records.
- Create a new file only for a distinct topic that can change independently, not
  because an existing choice was revised.

[`_template.md`](_template.md) is an authoring template, not a current decision.
Copy it to a stable topic name and add that file, never the template itself, to
the index. Keep current system facts in architecture or specifications and
active work in a plan or issue.
