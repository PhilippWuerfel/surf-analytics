# Accounts

**Last reviewed:** 2026-12-10

## Scope

Identity, account activation, and user-level presentation preferences.

## Behavior

- Email is the unique login identifier; accounts do not have Django usernames.
  Test: `services/surfhub/users/tests.py::CustomUserModelTest::test_email_is_unique`,
  `services/surfhub/users/tests.py::CustomUserModelTest::test_has_no_username_field`,
  `services/surfhub/users/test_ui_shell_accounts.py::test_login_errors_success_and_csrf`
- Self-service signup creates an inactive, unverified account. Successful email
  verification marks the email verified and activates the account. Test:
  `services/surfhub/users/test_ui_shell_accounts.py::test_signup_bound_errors_verification_and_inactive_login`
- Each user chooses metric or imperial presentation. An optional wind-speed unit
  overrides the measurement-system default for wind and gust values only.
  Test: `services/surfhub/users/tests.py::UserSettingsViewTest::test_settings_post_updates_units`,
  `services/surfhub/users/test_ui_shell_accounts.py::test_settings_shell_errors_save_and_logout`,
  `services/surfhub/users/tests.py::UserSettingsViewTest::test_wind_speed_unit_choice_reaches_display_units`,
  `services/surfhub/surf/tests/test_existing.py::CentralizedUnitsTest::test_get_units_for_fields_with_wind_speed_unit`,
  `services/surfhub/surf/tests/test_existing.py::CentralizedUnitsTest::test_convert_value_wind_speed_unit_does_not_affect_non_speed`
- Display preferences change presentation, not the stored measurement values.
  Test: `services/surfhub/users/tests.py::UserSettingsViewTest::test_unit_change_converts_display_not_stored_values`

## Related Documentation

- [Authentication decision](../decisions/authentication.md)
- [Data conventions decision](../decisions/data-conventions.md)
