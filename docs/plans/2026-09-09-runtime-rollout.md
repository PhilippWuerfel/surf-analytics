# Runtime Production Rollout

**Date:** 2026-09-09
**Status:** Operator-led rollout pending. The worker explains; the operator executes.

Use your own verified SSH session as `surf`. Run commands individually, replace
placeholders, and stop on errors. Before downtime, confirm passing review/CI for
the release commit, the correct production backup configuration, no concurrent
deployment and the [deployment prerequisites](../production-deployment-guide.md).
Keep backups and restore logs private. Do not repeat the deletion step.

## 1. Prepare and stop writers

Check that the checkout is clean and the new commit is available; record the old
HEAD for recovery. Fetch only downloads Git data, it does not deploy anything.

```bash
cd /opt/git/surf-analytics
set -o pipefail
sudo -u github-actions git status --short
sudo -u github-actions git fetch origin
sudo -u github-actions git show -s --oneline REVIEWED_COMMIT_SHA
sudo -u github-actions git rev-parse HEAD
docker compose -f docker-compose.prod.yml stop nginx celery-beat
docker compose -f docker-compose.prod.yml stop --timeout 120 celery-worker surfhub flower
```

## 2. Back up while PostgreSQL is still running

Set `BACKUP` to the exact file reported by the existing backup command, outside
the database volume. Note the session count for comparison after restoration.

```bash
umask 077
COMPOSE_FILE=docker-compose.prod.yml ./scripts/backup-database.sh
BACKUP=/absolute/path/to/the/new-backup.sql.gz
gzip -t "$BACKUP"
sha256sum "$BACKUP" > "$BACKUP.sha256"
docker exec surfhub_db_prod sh -c 'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT count(*) FROM surf_surfsession;"'
```

## 3. Stop Compose and remove only PostgreSQL's volume

Read the volume **Name** mounted at `/var/lib/postgresql/data` from the inspection
output and substitute it below. Keep the backup. **Never use `down -v` or pruning.**

```bash
docker inspect surfhub_db_prod --format '{{json .Mounts}}'
docker compose -f docker-compose.prod.yml down
sha256sum -c "$BACKUP.sha256"
docker volume rm ACTUAL_POSTGRES_VOLUME_NAME
```

## 4. Check out the reviewed commit and start only PG18

Use the CI-passing commit shown in the PR. The same Compose volume name is reused;
expect PostgreSQL 18.6. Keep all other services stopped.

```bash
sudo -u github-actions git checkout --detach REVIEWED_COMMIT_SHA
docker compose -f docker-compose.prod.yml up -d --no-deps --wait --wait-timeout 120 db-postgres
docker exec surfhub_db_prod postgres --version
```

## 5. Restore and compare the session count

This restore stops on SQL errors, unlike the backup script's current restore mode.
Require a successful restore and the original count before continuing.

```bash
gzip -dc "$BACKUP" | docker compose -f docker-compose.prod.yml exec -T db-postgres \
  sh -c 'psql -X -v ON_ERROR_STOP=1 --single-transaction -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f -' \
  > "$BACKUP.restore.log" 2>&1
docker exec surfhub_db_prod sh -c 'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT count(*) FROM surf_surfsession;"'
```

On failure, stop and inspect the private log; do not deploy or publish raw logs.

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
commit, start only PG15 and strictly restore the original dump. Never start PG15
against PG18 data. Restoring the backup loses subsequent writes.

Redis is neither deleted nor backed up by this PostgreSQL procedure. After Redis8
has run, do not blindly downgrade it to Redis7: the PostgreSQL backup does not
restore Redis persistence. Discuss recovery rather than repeating these steps.
