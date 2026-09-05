# Authentication

**Last reviewed:** 2026-09-03
**Status:** Accepted

## Context

Surf Analytics needs private, user-scoped data but not public identities or
social profiles. Email is already required for account communication.

## Decision

Use email as the unique login identifier and omit Django usernames. New accounts
remain inactive until application-managed email verification succeeds; Django's
built-in password flows handle password management.

## Consequences

- Account and authorization tests must use the custom user model and email.
- Token expiry, replay resistance, and account-enumeration hardening remain
  tracked in the [active hardening plan](../plans/2026-06-13-hardening.md).
- Social login is not maintained without a demonstrated product need.

## Alternatives

- Django usernames duplicate identity without helping this personal product.
- OAuth adds providers and account-linking complexity without a current need.
