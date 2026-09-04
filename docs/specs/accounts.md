# Accounts

**Last reviewed:** 2026-09-04

## Scope

Identity, account activation, password management, and user-level presentation
preferences.

## Behavior

- Email is the unique login identifier; accounts do not have Django usernames.
- Self-service signup creates an inactive, unverified account. Successful email
  verification marks the email verified and activates the account.
- Password reset and password changes use Django's password-management flows.
- Each user chooses metric or imperial presentation. An optional wind-speed unit
  overrides the measurement-system default for wind and gust values only.
- Display preferences change presentation, not the stored measurement values.

## Related Documentation

- [Authentication decision](../decisions/authentication.md)
- [Data conventions decision](../decisions/data-conventions.md)
