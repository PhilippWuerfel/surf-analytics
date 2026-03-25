---
description: Review code against project rules -- architecture, DRY, conventions
---

# Code Review Mode

Review the specified code (files, diff, or PR) against project standards. Be critical.

## Setup
1. Read `.claude/rules/backend.md`, `.claude/rules/frontend.md`, and the Rules section of `CLAUDE.md`
2. Read the code under review

## Process
1. Check the code against every rule in those files
2. For each violation: state the rule, quote the offending code, suggest a fix
3. Flag DRY issues -- duplicated logic, missed existing utilities
4. Flag scope creep -- features beyond what was requested
5. Check if docs or ADRs need updating for medium/large changes

## Output
End with a summary: blocking issues vs advisory notes, and an overall assessment.
