# Surf Logs

**Last reviewed:** 2026-11-12

## Scope

User-owned surf sessions, quick spot observations, Garmin imports, and overlap
handling.

## Behavior

- Sessions and spot checks are separate user-owned records. Each kind is unique
  for a user, spot, and timestamp.
- A spot check requires a condition rating; other ratings and notes remain
  optional.
- Users can view, edit, and delete only their own sessions and spot checks.
- Deleting a spot check returns to its associated spot, not the deleted check's
  detail page.
- A spot check can prefill a new session. The check is deleted only after the
  replacement session has been saved successfully.
- Manual timestamps and Garmin timestamps are interpreted in the selected spot's
  timezone and stored as UTC.
- Garmin upload accepts UTF-8 CSV files up to 5 MB and imports only surfing
  activities.
- An imported activity within five minutes of, or overlapping, an untracked
  manual session adds tracking data to that session. A near-duplicate that
  already has tracking data is updated only when update mode is selected.
- Only the Garmin import enriches existing sessions. Manual session create,
  edit, and spot-check conversion never merge: a session that overlaps an
  existing one, or starts at the same time, is rejected with a form error that
  keeps the entered values and links the existing session. A session without a
  duration overlaps only by identical start time or by falling inside another
  session's duration.

## Related Documentation

- [Domain data model decision](../decisions/domain-data-model.md)
- [Data conventions decision](../decisions/data-conventions.md)
