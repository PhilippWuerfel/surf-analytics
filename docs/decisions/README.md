# Living Decisions

These records explain the few consequential choices that still shape Surf
Analytics. Current behavior lives in [`../SPEC.md`](../SPEC.md), system shape in
[`../architecture.md`](../architecture.md), and implementation guidance in
[`../agent-rules/`](../agent-rules/).

## Current Decisions

| Topic | Decision |
|---|---|
| [Authentication](authentication.md) | Email identity with application-managed verification |
| [Backend architecture](backend-architecture.md) | Django monolith with capability-oriented services |
| [Web architecture](web-architecture.md) | Server-rendered Django with HTMX, Alpine.js, and Tailwind |
| [Domain data model](domain-data-model.md) | Shared spots with user-scoped preferences and separate log types |
| [Data conventions](data-conventions.md) | Metric storage, centralized conversion, and true UTC |
| [Weather data](weather-data.md) | Database-first asynchronous weather and local tide pipeline |
| [Recommendation scoring](recommendation-scoring.md) | Explainable weighted condition scoring |
| [Production platform](production-platform.md) | Single-host Compose with fail-loud security and optional Sentry |
| [Repository workflow](repository-workflow.md) | Repository-native guidance with progressive disclosure |

## Lifecycle

- Keep one short record per stable topic and name it after that topic.
- Add a record only when a maintainer could reasonably reverse an important
  choice without understanding its trade-offs.
- Update the existing record when its choice or rationale changes. Use Git for
  ordinary history.
- Keep only current consequences and alternatives; remove obsolete chronology.
- Delete a record when the decision no longer matters to the current project.
- Use `Proposed` while a new topic is undecided and `Accepted` once adopted.
- Update architecture, specification, rules, and code in the same change when
  they are affected.

Start new records from [`decision.md`](decision.md). Discuss changes to accepted
decisions in a plan or review before rewriting the record.
