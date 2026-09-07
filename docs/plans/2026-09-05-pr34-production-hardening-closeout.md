# PR 34 Production Hardening Closeout

**Date:** 2026-09-05
**Status:** In progress

## Outcome

PR 34 contains only current production correctness and security fixes, applies
cleanly after PR 33, and reports incomplete deployment state as a failure without
adding rollout infrastructure.

## Context

PR 34 was created from the pre-PR-33 `main` and now conflicts with the current
documentation layout and test package. Its production fixes remain relevant,
but resolving the branch mechanically could restore deleted documentation or
remove PR 33's Sentry integration.

The selected deployment policy is intentionally small: required post-deploy
steps fail the workflow and recovery remains a manual operator action. This
accepts downtime risk appropriate to the current early stage while avoiding a
false successful deployment.

## Scope

- Update `chore/production-hardening` from the latest `main` without restoring
  files removed by PR 33.
- Prevent production `uv run` commands from synchronizing dependencies.
- Reject blank required secrets and invalid boolean configuration.
- Make nginx authoritative for externally visible HSTS and nosniff headers.
- Correct the password-length guidance shown to users.
- Make migrations, periodic-task setup, health validation, and Django's deploy
  check fail the deployment when they fail. Treat deploy-check warnings as
  failures.
- Remove runtime `collectstatic`; the production image already collects static
  files during its build.
- Document and perform the manual installation of the repository script into
  the root-owned `/opt/deployment-scripts/` boundary before release.
- Add focused regression coverage and update the production decision and
  deployment guide where behavior changes.

## Non-Goals

- Automatic rollback, blue-green deployment, zero-downtime deployment, or a new
  deployment platform.
- PR CI, branch protection, SSH policy, or unrelated workflow-adoption findings.
- Explicit copies of Django's default security values in development and test
  settings.
- Dependency upgrades or unrelated hardening-plan phases.

## Work

1. Merge the latest `main` into `chore/production-hardening` locally and resolve
   only the two known semantic conflicts.
   Verification: the branch keeps PR 33's `docs/decisions/` structure, empty
   `surfhub/tests/__init__.py`, Sentry setup, and all current-main files.

2. Keep the production `--no-sync` changes in the Dockerfile, all production
   Compose service commands, post-deploy management commands, and documented
   operator commands.
   Verification: build the production image and boot its default command without
   network access or dependency synchronization.

3. Keep strict `_envbool` parsing, blank `SECRET_KEY` rejection, explicit email
   boolean examples, and corrected twelve-character password guidance. Preserve
   `configure_sentry()` and clear `SENTRY_DSN` from settings subprocess tests.
   Verification: run focused settings and password-view tests.

4. Keep one externally visible HSTS/nosniff header per TLS virtual host. Port
   only the durable ownership rationale from deleted `docs/DECISIONS.md` into
   `docs/decisions/production-platform.md`.
   Verification: validate nginx syntax and inspect responses from both TLS
   virtual hosts with conflicting upstream headers.

5. Simplify `scripts/post-deploy.sh`: run migrations and periodic-task setup as
   required commands, retain the required health check, run
   `python manage.py check --deploy --fail-level WARNING` as one required
   command, and remove runtime `collectstatic`.
   Verification: `bash -n scripts/post-deploy.sh`; confirm each required-command
   failure and a deploy-check warning produce a nonzero script result in a
   disposable or stubbed run.

6. Update
   [`docs/production-deployment-guide.md`](../production-deployment-guide.md#updating-protected-deployment-scripts)
   with the root-operated procedure that installs the reviewed
   `post-deploy.sh` as `/opt/deployment-scripts/post-deploy.sh`. Extract it from
   the local release tag, transfer it through private unique staging files, and
   install and compare it before pushing the tag that triggers deployment.
   Verification: confirm `TAG` resolves to the reviewed commit and `cmp` exits
   successfully before the final tag-push command.

7. Add the smallest regression assertions needed for strict settings, production
   command construction, the unsplit deploy check, header ownership, and user
   password guidance. Drop tests for redundant development/testing overrides.
   Verification: focused tests pass, followed by `make check` and `make smoke`.

8. Review the resolved merge in the index with `git diff --cached main`, obtain
   explicit commit approval, complete the merge commit, and then review
   `main...HEAD`. Update PR 34 only after explicit approval to push.
   Verification: `git diff --check main...HEAD` and a pre-land review find no
   stale PR-33 reversions or unrelated files.

9. After explicit merge approval, merge PR 34, verify remote `main` contains the
   reviewed result, and install the protected script before the next production
   release. Remove this completed plan and its index row as part of closeout.
   Verification: GitHub reports PR 34 merged, the new `main` tip contains its
   merge, and the installed script matches the reviewed tag.

## Risks And Open Questions

- A required post-deploy failure leaves the newly started containers in place;
  the workflow turns red and recovery is manual. This is accepted for now.
- Periodic-task setup can fail after some idempotent updates have completed. A
  rerun is the recovery path; transactional redesign is not part of this work.
- Production Compose validation needs the intentionally unversioned production
  environment file or an equivalent safe fixture.

## Completion Criteria

- [ ] PR 34 applies cleanly to the latest `main` without reversing PR 33.
- [ ] Production commands cannot implicitly install development dependencies.
- [ ] Invalid production configuration fails loudly.
- [ ] Required post-deploy failures cannot be reported as success.
- [ ] Deploy-check warnings fail unless a specific warning is reviewed and
  documented as accepted.
- [ ] The protected VPS script is installed from and verified against the
  reviewed release tag.
- [ ] Production emits one aligned HSTS and nosniff header per TLS virtual host.
- [ ] Focused tests, `make check`, production build, and `make smoke` pass.
- [ ] Current production documentation and decision rationale are accurate.
