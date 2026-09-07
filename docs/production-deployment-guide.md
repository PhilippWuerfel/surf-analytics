# Production Deployment Guide

## Release Boundary

The repository defines a single-VPS Docker Compose deployment. The accepted
[platform decision](decisions/production-platform.md) remains unchanged.
Repository script changes take effect only after an operator installs their
reviewed versions under `/opt/deployment-scripts/`. Do not assume the running VPS
already uses the version in the checkout.

`deploy-production.yml` accepts version-tag pushes and manual dispatch **on a
version tag**. Branch dispatch fails before validation/deployment credentials
are used. The release gate resolves the remote tag to an immutable commit SHA
and tag object ID, and requires that commit to be an ancestor of freshly fetched
remote `main`. Annotated and lightweight tags are supported. A replaced tag
object is rejected even if its commit is unchanged.

The release reuses `ci.yml` at that exact SHA: lint/fast tests, PostgreSQL 15 real
migrations/tests, the production image build, and isolated release failure paths
must all pass before the deployment job can start. PR validation has read-only
permissions and receives no production secrets. It cannot call deployment.
Manual reruns revalidate the tag against current remote refs on the VPS.

GitHub concurrency serializes production runs without cancelling an active run.
GitHub may replace an older pending run when another queues; this is not a FIFO
release queue. A non-blocking host `flock` covers checkout, build, migration and
internal verification, including manual invocations of the protected entry
point. A concurrent invocation fails before checkout. Public HTTPS verification
runs afterward on the GitHub runner, still under workflow concurrency.

## Operator Prerequisites

Before the first release using this workflow:

- Review/merge the change separately; authorize the specific release/tag.
- Independently authenticate the VPS SSH host key, for example by reading
  `/etc/ssh/ssh_host_ed25519_key.pub` and its `ssh-keygen -lf` fingerprint through
  an authenticated provider console. Store the resulting known_hosts line as
  `VPS_KNOWN_HOSTS`. For a non-default port use `[hostname]:port`. Do not trust
  unauthenticated `ssh-keyscan` output as the source of truth.
- Configure existing secrets `VPS_HOST`, `VPS_USER`, `VPS_PORT` and `VPS_SSH_KEY`.
  Set repository variable `PUBLIC_HEALTH_URL=https://surfpulse.eu/health/`.
  The SSH client uses strict host checking and no ambient SSH configuration.
- Inventory live OS, Docker/Compose, image digests/architectures and PostgreSQL
  version; verify Compose supports `up --wait --wait-timeout`. Check free disk
  and current backup freshness, off-host copy and restore evidence. Never print
  full container inspection or environment files to CI logs.
- Install **all four** reviewed protected scripts as described below and update
  sudoers to the single entry point. The host needs `flock`, `runuser`, Git and
  Docker Compose. The `github-actions` account needs authenticated Git read
  access to `origin`, with a trusted GitHub SSH host key.
- Choose a maintenance window. This is a stop/migrate/start release, not a
  zero-downtime rollout. Confirm a recovery plan for the actual migrations.

Environment approvals/branch protection are not assumed to be available on the
repository's GitHub plan. Repository checks do not replace operator approval.
Old tags can contain the former workflow; only release commits containing the
new workflow. The new protected entry point refuses legacy one-argument calls.

## Host Layout And Permissions

```text
/opt/git/surf-analytics/          # github-actions-owned source checkout
  .envs/.app.prod                # surf:github-actions, 0640
  .envs/.postgres.prod           # surf:github-actions, 0640
  data/                         # preserved tide data and other local data
/opt/deployment-scripts/         # root-owned, not writable by github-actions
  deploy-production.sh           # only sudo entry point
  pre-deploy.sh                  # Git validation/checkout, run as github-actions
  verify-release.sh              # shared remote identity/ancestry validation
  post-deploy.sh                 # internal verification, called by entry point
/run/lock/surf-analytics-deploy.lock  # root-owned deployment lock
```

The `github-actions` account has no Docker group membership. The protected
entry point invokes Git operations through `runuser -u github-actions`, then
runs Docker as root. Keep the directory and every protected script root-owned.
Replace the old multi-script sudo rule with:

```sudoers
github-actions ALL=(root) NOPASSWD: /opt/deployment-scripts/deploy-production.sh
```

Validate the candidate sudoers file with `visudo -cf` before installation and
verify `sudo -l` afterward. Do not grant sudo access to an arbitrary shell,
`runuser`, Docker, or a script in the writable repository.

The Compose inputs and Dockerfile remain in a checkout writable by
`github-actions`. This pragmatic single-operator boundary still permits
root-equivalent influence through those inputs; it is not a hardened
multi-tenant isolation model. Do not mutate the host checkout concurrently with
a release or run old/manual Compose startup commands around the host lock.

## Installing Protected Scripts

Installation is a separate, explicitly approved operator action, performed
before creating/pushing the release tag. Use the full reviewed commit SHA, not
a moving branch. For each of `deploy-production.sh`, `pre-deploy.sh`,
`verify-release.sh`, and `post-deploy.sh`:

```bash
set -euo pipefail
RELEASE_SHA='<full-reviewed-commit-sha>'
SCRIPT=deploy-production.sh  # repeat for all four files
LOCAL_SCRIPT=$(mktemp)
trap 'rm -f "$LOCAL_SCRIPT"' EXIT
git show "$RELEASE_SHA:scripts/$SCRIPT" > "$LOCAL_SCRIPT"
chmod 600 "$LOCAL_SCRIPT"

# Use independently authenticated SSH known_hosts for operator access too.
REMOTE_SCRIPT=$(ssh -o StrictHostKeyChecking=yes surf@vps "umask 077 && mktemp \"\$HOME/${SCRIPT}.XXXXXX\"")
scp -o StrictHostKeyChecking=yes "$LOCAL_SCRIPT" "surf@vps:$REMOTE_SCRIPT"
ssh -o StrictHostKeyChecking=yes surf@vps "sudo install -o root -g root -m 0755 \
  '$REMOTE_SCRIPT' /opt/deployment-scripts/$SCRIPT && \
  sudo cmp '$REMOTE_SCRIPT' /opt/deployment-scripts/$SCRIPT && \
  rm -f '$REMOTE_SCRIPT'"
```

Use a private staging file, never a predictable shared `/tmp` path. Pause
release activity during installation of the set. Before Docker operations the
entry point compares all four installed files against the validated checkout;
a partial or stale installation fails. The workflow cannot install its own
protected scripts. Never push a tag just to test installation.

## Deployment Sequence And Failure Semantics

One authenticated SSH command invokes:

```bash
sudo -n /opt/deployment-scripts/deploy-production.sh <tag> <tested-sha> <tag-object-id>
```

1. Acquire the host lock; reject concurrent deployment.
2. Require a clean checkout, fetch only the requested remote tag and current
   main, reject a changed tag/SHA or foreign commit, and checkout the tested SHA
   detached. Preserve ignored environment files, data and volumes.
3. Verify the installed script set and build production images while the
   previous containers still run. A build failure leaves them running.
4. Stop nginx, web, worker, Beat and Flower. Start only PostgreSQL and Redis and
   wait for their healthchecks. No fallback ignores a failed stop/start.
5. Run a one-off application container with `--no-deps` for real `migrate
   --noinput`, `migrate --check`, periodic-task setup and deploy security checks
   (warnings fail). Each must complete successfully before application startup.
6. Start web, worker, Beat, Flower and nginx; wait for Compose readiness.
7. Require exactly one container for each of the seven required roles. Database,
   Redis, web and nginx must be exactly `running healthy`; worker, Beat and
   Flower must be exactly `running none` (they have no Docker healthcheck).
   Require a ping from this specific Celery worker (bounded startup retries)
   and exact HTTP 200 on the
   internal web health endpoint. Internal probes supply the trusted proxy HTTPS
   signal so a redirect cannot masquerade as readiness. Beat's running state does not prove that a
   scheduled task has executed; real async smoke remains a separate check.
8. On the runner, require public `/health/` to return exactly HTTP 200 over
   certificate-verified HTTPS without redirects. TLS/connection/HTTP failures
   fail the release. Only then is the entire workflow successful.

Migration/setup failure leaves ingress and consumers stopped, with DB/Redis
available for diagnosis. A later readiness/public-check failure may leave some
new services running; workflow failure does not imply automatic shutdown or
rollback. Console output is in GitHub Actions; inspect only targeted host logs
when diagnosing errors. Scripts do not dump application logs or environment
values automatically.

## Recovery

Recovery requires a separately approved operator action. Before releasing,
record the previous commit/tag, installed script versions, image IDs and backup
identifier. Keep a verified off-host backup and test restore procedure from the
[backup runbook](../scripts/BACKUP.md).

After failure, first inspect migration state and targeted service status. For a
build failure, the old running containers are still available. For a migration
failure, keep consumers stopped while deciding whether to finish the migration
or restore. Reverting code does not undo schema/data changes. If migrations are
backward compatible, reinstall the protected script set for a reviewed recovery
release and rerun validation/deployment. Otherwise restore the matching backup
in the maintenance window before starting compatible code. Never automatically
force-move a tag or discard production volumes. Retain the previous images until
recovery is no longer needed; this workflow does not prune them.

## Validation And Troubleshooting

`make test-release` exercises temporary Git remotes, command fixtures and a real
local OpenSSH host-key handshake. It requires Python 3, Git, Bash, `flock`,
OpenSSH client/server and standard Unix tools. Fixtures live under ignored
`data/release-tests/`; they never contact production. They cover moved/replaced
and missing tags, foreign main ancestry, dirty checkouts, lock contention,
migration/setup failure, incorrect or missing role states and HTTP/TLS errors.
A container build plus isolated production-shaped smoke is also required when
changing deployment behavior; mocks alone do not establish Compose semantics.

For live inventory, record only selected fields: `/etc/os-release`,
`docker version --format`, `docker compose version`, container image IDs and
`docker image inspect --format '{{json .RepoDigests}} {{.Architecture}}'`,
`postgres --version`, and backup timestamps/restore evidence. Full inspect and
`docker compose config` output can contain secrets. Use authenticated SSH and
read-only commands; do not install scripts or start/stop production to measure.

### Database Backups

**Script:** `scripts/backup-database.sh` — runs `pg_dump` inside the container via `docker compose exec`. No port exposure or host tools needed.

**Log file setup (one-time):**
```bash
sudo touch /var/log/db-backup.log && sudo chown surf:surf /var/log/db-backup.log
```

**Cron (surf user):**
```cron
0 3 * * * /opt/git/surf-analytics/scripts/backup-database.sh --sync >> /var/log/db-backup.log 2>&1
```

**Logrotate** (`/etc/logrotate.d/db-backup`):
```
/var/log/db-backup.log {
    weekly
    rotate 4
    compress
    missingok
    notifempty
}
```

**Manual commands:**
```bash
./scripts/backup-database.sh              # create backup
./scripts/backup-database.sh --list       # list backups
./scripts/backup-database.sh --restore latest   # restore (interactive confirm)
```

Backups stored in `/opt/git/surf-analytics/backups/`, auto-pruned after 30 days.

**Off-host sync (rclone → Nextcloud):**

Backups are synced to Nextcloud via WebDAV after each backup using rclone.

```bash
# Setup (one-time, as surf user)
sudo apt install rclone
rclone config   # create "nextcloud" remote with WebDAV URL + app password

# Add to .envs/.backup
echo 'RCLONE_REMOTE=nextcloud:backups/surfpulse' >> /opt/git/surf-analytics/.envs/.backup

# Update cron to include --sync (see cron entry above)
crontab -e
```

See `scripts/BACKUP.md` for full docs.

### FES2022b Tide Model Data

Tide predictions require FES2022b ocean tide constituent files mounted into the celery-worker container.

**Data setup (one-time, as surf user):**
```bash
# Create directory
sudo mkdir -p /opt/git/surf-analytics/data/ocean/fes2022b/ocean_tide_extrapolated

# Download FES2022b ocean_tide_extrapolated via SFTP from AVISO+
# Register at: https://www.aviso.altimetry.fr/en/data/products/auxiliary-products/global-tide-fes.html
# Enable product: "FES (Finite Element Solution - Oceanic Tides Heights)" in My Products
# 34 constituent .nc files, ~11GB total

# sftp (interactive)
sftp://ftp-access.aviso.altimetry.fr:2221/auxiliary/tide_model
sftp -P 2221 YOUR_USERNAME@ftp-access.aviso.altimetry.fr
# cd /auxiliary/tide_model/fes2022b/ocean_tide_extrapolated
# lcd /opt/git/surf-analytics/data/ocean/fes2022b/ocean_tide_extrapolated
# mget *
# quit

# Verify: should have 34 .nc files + 1 mask file
ls *_fes2022.nc | wc -l  # expect 34
ls mask_fes2022B.nc       # mask file
```

**Docker volume mount** (already in `docker-compose.prod.yml`):
```yaml
celery-worker:
  deploy:
    resources:
      limits:
        memory: 512M    # OOM protection for tide extraction
  volumes:
    - ./data/ocean/fes2022b/ocean_tide_extrapolated:/data/fes2022b:ro
```

**Environment variable** (already in `.envs/.app.prod`):
```
TIDE_MODEL_DIR=/data/fes2022b
```

**After data is in place:**
```bash
# Run initial extraction for all spots
sudo docker compose -f docker-compose.prod.yml exec surfhub \
  uv run --no-sync python manage.py extract_tide_constituents --all

# Register periodic tasks (if not already done)
sudo docker compose -f docker-compose.prod.yml exec surfhub \
  uv run --no-sync python manage.py setup_periodic_tasks

# Verify extraction worked
sudo docker compose -f docker-compose.prod.yml exec surfhub \
  uv run --no-sync python manage.py shell -c "
from weather.models import TideConstituent
print(f'{TideConstituent.objects.count()} spots have tide constants')
"
```

**Ongoing**: `update_tide_predictions` runs daily at 2:00 UTC via Celery Beat. `cleanup_old_tide_predictions` runs at 2:30 UTC. No manual intervention needed after initial setup.

### Swap

2GB swap configured as OOM safety net for PostgreSQL + Django running together:

```bash
# Setup (one-time)
sudo fallocate -l 2G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab

# Verify
free -h
```

---

## Summary

This setup supports the current small production service with tagged releases,
immutable-release validation, migration gating and explicit health verification.
It intentionally uses manual protected-script installation and manual recovery
instead of zero-downtime or automatic rollback machinery.
