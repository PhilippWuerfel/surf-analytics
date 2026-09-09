# Runtime Production Rollout

**Date:** 2026-09-09
**Status:** Approved; independent review found no blockers/majors, documentation minor corrected; CI/SSH verification pending

Local combined runtime checks are recorded in the
[dependency-refresh plan](2026-09-07-dependency-refresh.md#latest-stable-runtime-trial).
A separate disposable Redis7 persistence-to-Redis8 rewrite/restart check and
Redis7 archive recovery also passed; these do not establish VPS state.

## PostgreSQL 15 to 18 upgrade

This is a one-time, approved maintenance operation, not an extra deployment
service. Keep the `postgres_data` Compose name; recreate only its physical Docker
volume. PG18 mounts it at `/var/lib/postgresql` and stores data in `18/docker`.
Do not run `down -v`, remove Redis, or push the deployment tag before restoration.
The regular deployment starts all services and runs migrations; it has no restore
pause. A Git checkout alone does not start containers.

Before maintenance, require passing review/CI for the exact new commit, trusted
SSH access as the operator, sufficient disk space, the existing nginx-only public
ingress, and no concurrent deployment. Check installed protected scripts against
the reviewed repository copies; handle any mismatch before stopping services.
Never print environment files, dump contents or private restore error contexts.

### 1. Prepare on the VPS, without starting the deployment

Use a verified SSH connection as `surf`. Replace `NEW_COMMIT` with the exact
reviewed release commit; these commands intentionally reject an unset placeholder.
Run in one Bash session and **stop on any error**. Do not restart this whole
sequence after failure: it contains an intentional database-volume deletion.

```bash
set -euo pipefail
umask 077
REPO=/opt/git/surf-analytics
NEW_COMMIT=REPLACE_WITH_REVIEWED_40_CHARACTER_SHA
[[ "$NEW_COMMIT" =~ ^[0-9a-f]{40}$ ]]
cd "$REPO"
dc() { docker compose -f docker-compose.prod.yml "$@"; }
repo_git() { sudo -u github-actions git -C "$REPO" "$@"; }
dbsql() {
  dc exec -T db-postgres sh -eu -c \
    'exec psql -X -At -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" "$@"' sh "$@"
}

[[ -z "$(repo_git status --porcelain)" ]]
OLD_COMMIT=$(repo_git rev-parse HEAD)
repo_git fetch origin
repo_git cat-file -e "$NEW_COMMIT^{commit}"
for SCRIPT in pre-deploy.sh deploy-production.sh post-deploy.sh; do
  EXPECTED=$(repo_git show "$NEW_COMMIT:scripts/$SCRIPT" | sha256sum | cut -d' ' -f1)
  ACTUAL=$(sha256sum "/opt/deployment-scripts/$SCRIPT" | cut -d' ' -f1)
  [[ "$EXPECTED" == "$ACTUAL" ]]
done
OLD_DB=$(dc ps -q db-postgres)
OLD_REDIS=$(dc ps -q redis)
[[ -n "$OLD_DB" && -n "$OLD_REDIS" ]]
OLD_MAJOR=$(dbsql -c 'SHOW server_version_num')
[[ "$OLD_MAJOR" -ge 150000 && "$OLD_MAJOR" -lt 160000 ]]
DB_VOLUME=$(docker inspect --format '{{range .Mounts}}{{if and (eq .Type "volume") (eq .Destination "/var/lib/postgresql/data")}}{{.Name}}{{end}}{{end}}' "$OLD_DB")
REDIS_VOLUME=$(docker inspect --format '{{range .Mounts}}{{if and (eq .Type "volume") (eq .Destination "/data")}}{{.Name}}{{end}}{{end}}' "$OLD_REDIS")
OLD_REDIS_IMAGE=$(docker inspect --format '{{.Image}}' "$OLD_REDIS")
[[ -n "$DB_VOLUME" && -n "$REDIS_VOLUME" && "$DB_VOLUME" != "$REDIS_VOLUME" ]]
[[ "$(docker volume inspect --format '{{index .Labels "com.docker.compose.volume"}}' "$DB_VOLUME")" == postgres_data ]]

docker pull postgres:18.6-alpine@sha256:d3e1620b530c944afa6e887d22eb899824da68e19c52024bf98f5220c88a65b2
docker pull redis:8.10.1-alpine@sha256:becdda6c7f4b3fb42e42fd7f120bbf5c54c4caaaf16f26da24e4563d2c1f0576
RUN=$(mktemp -d "$HOME/pg18-upgrade-XXXXXX")
BACKUP="$RUN/postgres15.sql.gz"
printf 'OLD_COMMIT=%q\nNEW_COMMIT=%q\nDB_VOLUME=%q\nREDIS_VOLUME=%q\nOLD_REDIS_IMAGE=%q\nBACKUP=%q\n' \
  "$OLD_COMMIT" "$NEW_COMMIT" "$DB_VOLUME" "$REDIS_VOLUME" "$OLD_REDIS_IMAGE" "$BACKUP" > "$RUN/state.sh"
printf 'Private recovery records: %s\n' "$RUN"
```

`state.sh` records identifiers, not credentials. Keep this path for recovery.
Backups are outside Docker volumes and must remain private and available through
checkout/deployment. An off-host copy additionally protects against VPS disk loss.

### 2. Stop writers, back up, then stop the stack

Stop nginx and Beat first, then allow workers and web requests to finish. Ensure
there are no other writers before dumping; PostgreSQL itself remains running.

```bash
dc stop nginx celery-beat
dc stop --timeout 120 celery-worker surfhub flower
COUNTS_SQL='SELECT (SELECT count(*) FROM users_customuser), (SELECT count(*) FROM surf_surfspot), (SELECT count(*) FROM surf_surfsession), (SELECT count(*) FROM surf_surfspotcheck)'
dbsql -c "$COUNTS_SQL" > "$RUN/counts-before.txt"
dc exec -T db-postgres sh -eu -c \
  'exec pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --no-owner --no-privileges --clean --if-exists' \
  | gzip -c > "$BACKUP"
gzip -t "$BACKUP"
sha256sum "$BACKUP" > "$RUN/postgres.sha256"
dc down

# Preserve stopped Redis persistence too: Redis8 -> Redis7 is not assumed safe.
# This reads Redis's volume; it neither deletes nor changes it.
docker run --rm --network none --entrypoint tar \
  --mount "type=volume,src=$REDIS_VOLUME,dst=/data,readonly" \
  --mount "type=bind,src=$RUN,dst=/backup" \
  "$OLD_REDIS_IMAGE" -C /data -czf /backup/redis-volume.tar.gz .
gzip -t "$RUN/redis-volume.tar.gz"
sha256sum "$RUN/redis-volume.tar.gz" > "$RUN/redis.sha256"
```

The dump uses the existing backup flags. Restore below adds strict SQL error
handling rather than trusting the backup script's current success message.

### 3. Recreate only PostgreSQL, restore, and verify

```bash
sha256sum -c "$RUN/postgres.sha256"
# Exact inspected PostgreSQL volume only. No force/prune/down -v.
docker volume rm "$DB_VOLUME"
repo_git checkout --detach "$NEW_COMMIT"
[[ "$(repo_git rev-parse HEAD)" == "$NEW_COMMIT" ]]
dc up -d --no-deps --wait --wait-timeout 120 db-postgres
NEW_DB=$(dc ps -q db-postgres)
[[ "$(docker inspect --format '{{range .Mounts}}{{if and (eq .Type "volume") (eq .Destination "/var/lib/postgresql")}}{{.Name}}{{end}}{{end}}' "$NEW_DB")" == "$DB_VOLUME" ]]
NEW_MAJOR=$(dbsql -c 'SHOW server_version_num')
[[ "$NEW_MAJOR" -ge 180000 && "$NEW_MAJOR" -lt 190000 ]]
[[ "$(dbsql -c 'SHOW data_directory')" == /var/lib/postgresql/18/docker ]]
gzip -dc "$BACKUP" | dbsql --single-transaction -f - > "$RUN/restore.log" 2>&1
dbsql -c "$COUNTS_SQL" > "$RUN/counts-after.txt"
diff -u "$RUN/counts-before.txt" "$RUN/counts-after.txt"
dbsql -c ANALYZE
sha256sum -c "$RUN/postgres.sha256"
[[ "$(dc ps --services --status running)" == db-postgres ]]
```

Keep web/worker/Beat stopped until this succeeds. A failed restore must not be
followed by a release tag. Resolve it or restore PG15 first; do not publish raw
`restore.log`, which can contain database rows in error contexts.

### 4. Trigger normal deployment from the operator's local repository

Only after successful restoration, use the exact same reviewed commit and an
approved, unused release tag. Tag pushes start deployment immediately.

```bash
set -euo pipefail
NEW_COMMIT=REPLACE_WITH_REVIEWED_40_CHARACTER_SHA
RELEASE_TAG=REPLACE_WITH_APPROVED_RELEASE_TAG
[[ "$NEW_COMMIT" =~ ^[0-9a-f]{40}$ ]]
[[ "$RELEASE_TAG" =~ ^v[0-9]+\.[0-9]+\.[0-9]+(-[a-zA-Z0-9]+)?$ ]]
git cat-file -e "$NEW_COMMIT^{commit}"
REMOTE_TAG=$(git ls-remote --tags origin "refs/tags/$RELEASE_TAG")
[[ -z "$REMOTE_TAG" ]]
git tag "$RELEASE_TAG" "$NEW_COMMIT"
git push origin "refs/tags/$RELEASE_TAG"
```

Watch the Actions test/deploy/post-deploy jobs. On the VPS, check Compose health,
strict migration/security checks, public HTTPS/login, worker/Beat/Flower and the
restored records before declaring success. The deployment's ordinary `down`
preserves the restored PG18 volume. Do not automatically rerun a failed release.

### Recovery

Before the tag, Redis8 has not run: keep the stopped Redis volume unchanged. Stop
PG18, remove only its inspected volume, check out the recorded `OLD_COMMIT`, start
only PG15 in the recreated same-name volume, and strictly restore the recorded
PG15 dump. Compare counts before starting the old application. Do not start PG15
against PG18 data or restore a later PG18 dump as an assumed downgrade path.

After a tag attempt, inspect the failure before changing anything: Redis8 may have
changed its persistence format. A full return to Redis7 also needs the preserved
stopped Redis archive, not a blind image downgrade. Restoring either backup loses
subsequent writes. Recovery is an operator decision, not an automatic workflow.
