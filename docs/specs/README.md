# Specifications

Specifications are an optional source of truth for stable, currently
implemented product and domain behavior that is useful to understand before a
change. The complete boundary between document types is defined in the
[knowledge ownership section](../../AGENTS.md#knowledge-ownership).

## Current Specifications

| Topic | Contract |
|---|---|
| [Accounts](accounts.md) | Identity, activation, and user-level display preferences |
| [Spots](spots.md) | Location identity, visibility, ownership, and personal preferences |
| [Surf logs](surf-logs.md) | Sessions, spot checks, imports, and overlap handling |
| [Conditions and recommendations](conditions-and-recommendations.md) | Environmental data, time and units, condition scoring, and current recommendation limits |

## Lifecycle

- Keep one short record per stable topic.
- Name each record after the enduring topic, not a feature version or
  implementation choice.
- Verify every claim against the current code and tests before adding or
  changing it.
- Update a specification in place when its implemented behavior changes.
- Name the test that guards each behavior. Behavior without a guarding test
  does not belong in a specification.
- Agree with the owner before adding a new specification or a new sentence to
  an existing one. For a planned change, its docs impact is that agreement.
- Do not change a specification for an accepted but unimplemented decision;
  update it only when the behavior is current.
- Keep rationale in decisions, system structure in architecture, and future work
  in a plan or issue.
- Investigate contradictions between a specification, code, and tests. Escalate
  when the intended product or domain behavior is unclear.
- Use Git for history and remove a specification when it no longer adds useful
  information beyond code and tests.

[`_template.md`](_template.md) is an authoring template, not a current
specification. Copy it to a stable topic name and add that file, never the
template itself, to the index. Projects without a demonstrated need for
specifications should omit this directory.
