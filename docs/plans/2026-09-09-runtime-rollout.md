# Runtime Production Rollout

**Date:** 2026-09-09
**Status:** Completed — the operator confirmed a successful rollout on 2026-09-09.

Release `v0.5.4-updatepg18redis8` deployed commit `cc8de34`;
[CI and deployment passed](https://github.com/PhilippWuerfel/surf-analytics/actions/runs/34354168302).
The agreed procedure below is retained as a record of the one-time PG15-to-PG18
migration, not active guidance. Do not repeat it on the upgraded VPS.

Use your own verified SSH session as `surf`. Run commands individually, replace
placeholders, and stop on errors. Before downtime, confirm passing review/CI for
the release commit, the correct production backup configuration, no concurrent
deployment and the [deployment prerequisites](../production-deployment-guide.md).
Keep the backup private and outside the database volume. Do not repeat deletion.
The owner confirms there are no active users: back up the running database, then
stop Compose, without a separate writer-stop phase. Background changes after the
dump snapshot are not retained after restoration.

## 1. Prepare

Check that the checkout is clean; fetch the reviewed release commit, including
the backup script's SQL error-stop fix. Record the old HEAD for recovery.
Fetching does not deploy anything.

```bash
cd /opt/git/surf-analytics
sudo -u github-actions git status --short
sudo -u github-actions git fetch origin
sudo -u github-actions git rev-parse HEAD
```

## 2. Create the backup, then stop Compose

Use the existing [backup script](../../scripts/BACKUP.md). Note the exact filename
it reports and use that file for the gzip check. This checks archive integrity,
not database contents.

```bash
./scripts/backup-database.sh
gzip -t /absolute/path/to/the/new-backup.sql.gz
docker compose -f docker-compose.prod.yml down
```

## 3. Select and remove only PostgreSQL's volume

List the volumes, or use your Docker UI. Identify this project's PostgreSQL
volume and substitute its actual name below. If unsure, ask before deleting.
Keep the backup and Redis volume. **Never use `down -v` or pruning.**

```bash
docker volume ls
docker volume rm ACTUAL_POSTGRES_VOLUME_NAME
```

## 4. Check out the reviewed commit and start only PG18

Use the CI-passing release commit. The same Compose volume name is reused for
an empty PostgreSQL 18 volume. Keep all other services stopped: the normal tag
workflow starts the whole stack and has no pause for restoration.

```bash
sudo -u github-actions git checkout --detach REVIEWED_COMMIT_SHA
docker compose -f docker-compose.prod.yml up -d --wait db-postgres
```

## 5. Restore with the same script

Replace `BACKUP_TIMESTAMP` with the full timestamp from step 2's filename
(`db_2026-09-09_140000.sql.gz` means `2026-09-09_140000`). Confirm that the script
shows the intended backup and target, then type `yes`.

```bash
./scripts/backup-database.sh --restore BACKUP_TIMESTAMP
```

The updated script stops on SQL errors. Review its output; on failure, stop and
discuss recovery rather than deploying or blindly repeating the restore.

## 6. Trigger deployment from your local repository

After restoration, use the **same reviewed commit** and an approved, unused tag:

```bash
git tag RELEASE_TAG REVIEWED_COMMIT_SHA
git push origin refs/tags/RELEASE_TAG
```

Watch CI/deploy/post-deploy, then check HTTPS/login, restored data and worker/Beat/
Flower health. Deployment runs migrations and preserves volumes. Keep the backup.

## Recovery boundary

Before the tag: stop PG18, recreate only its volume, check out the recorded old
commit, start only PG15 and restore the original dump with the backup script,
reviewing its output. Never start PG15 against PG18 data. Restoring the backup
loses subsequent writes.

Redis is neither deleted nor backed up by this PostgreSQL procedure. After Redis8
has run, do not blindly downgrade it to Redis7: the PostgreSQL backup does not
restore Redis persistence. Discuss recovery rather than repeating these steps.
