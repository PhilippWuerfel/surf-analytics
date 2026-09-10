# Production Deployment Guide

## Current Production Setup

This runbook describes the repository's intended single-VPS deployment and the
operator-managed host setup. Host users, permissions, installed script copies,
backup jobs and swap must be checked on the VPS; repository configuration or a
successful Actions run alone does not establish their current state.

### Architecture Overview

```
GitHub Actions → SSH → VPS → Sudo → Protected Scripts → Docker Operations
```

**Security Model:**
- **github-actions user**: SSH access and sudo access to named deployment scripts
- **Protected scripts**: Root-owned deployment entry points
- **Limited sudo**: Only specific deployment scripts allowed
- **Docker isolation**: No direct docker group access

### File Structure

```
/opt/git/surf-analytics/          # Source repository (github-actions owns)
├── .git/                         # Git operations (github-actions access)
├── services/                     # Application code
├── docker-compose.prod.yml       # Production compose file
└── .envs/                        # Environment files (surf owns)
    ├── .app.prod                 # Django + Redis + API keys (640)
    └── .postgres.prod            # PostgreSQL container credentials (640)

/opt/deployment-scripts/          # Protected scripts (root owns)
├── pre-deploy.sh                 # Git operations (runs as github-actions)
├── deploy-production.sh          # Docker operations (runs as root via sudo)
└── post-deploy.sh                # App setup (runs as root via sudo)
```

### User Permissions

| User | Groups | Access | Purpose |
|------|--------|--------|---------|
| **github-actions** | `github-actions` | SSH, limited sudo | CI/CD execution |
| **surf** | `surf`, `sudo`, `github-actions`, `docker` | Full project access | Development & management |
| **root** | - | System administration | Script execution via sudo |

### Sudoers Configuration

```text
# /etc/sudoers.d/github-actions
github-actions ALL=(root) NOPASSWD: /opt/deployment-scripts/deploy-production.sh, /opt/deployment-scripts/pre-deploy.sh, /opt/deployment-scripts/post-deploy.sh
```

### Deployment Pipeline

**GitHub Actions Workflow ([`deploy-production.yml`](../.github/workflows/deploy-production.yml)):**

Version-tag pushes and manual dispatch run the test job before deployment.
Use an existing release tag for manual dispatch; refs must match
`vMAJOR.MINOR.PATCH` with an optional alphanumeric suffix such as `-rc1`.
Ordinary PR/main verification is separate in [`ci.yml`](../.github/workflows/ci.yml)
and cannot deploy.

1. **Pre-Deploy Stage** - Runs as `github-actions` user
   ```bash
   ssh github-actions@vps '/opt/deployment-scripts/pre-deploy.sh v1.0.0'
   ```
   - Git fetch operations
   - Checks out the requested tag and verifies required deployment files exist
   - Logs the previous commit for reference; does not enforce a clean checkout
   - Uses github-actions SSH keys for GitHub access

2. **Deploy Stage** - Runs as `root` via sudo
   ```bash
   ssh github-actions@vps 'sudo /opt/deployment-scripts/deploy-production.sh v1.0.0'
   ```
   - Stops the current stack, then builds and starts its replacement
   - Requires the `surfhub` container to report exactly `running healthy`
   - Full Docker socket access; no automatic rollback

3. **Post-Deploy Stage** - Runs as `root` via sudo
   ```bash
   ssh github-actions@vps 'sudo /opt/deployment-scripts/post-deploy.sh v1.0.0'
   ```
   - Required `check_tide_model` in `celery-worker`, before post-deploy DB writes
   - Database migrations
   - Periodic task setup
   - Internal `/health/` request must succeed with exactly HTTP 200
   - `check --deploy --fail-level WARNING` (warnings fail deployment)
   - Any failed required step stops the deployment workflow

Static assets are built and collected in the production Docker image; the
post-deploy script does not run `collectstatic` again.

### GitHub Actions SSH Host Verification

The repository Actions secret `VPS_KNOWN_HOSTS` authenticates the VPS to the
workflow. It contains the server's **public** host-key entry in OpenSSH
`known_hosts` format, not a fingerprint or a private key. The separate
`VPS_SSH_KEY` authenticates the deployment user and remains unchanged.

#### 1. Establish the trusted fingerprint

Use your existing SSH access to the VPS, with host checking enabled. This is a
trusted source only if the connection's hostkey was previously verified
independently. An existing connection alone, a newly accepted unverified key,
or `StrictHostKeyChecking=no` does not establish that trust.

If that prerequisite is not established, use an independent channel instead.
For an IONOS VPS, the browser console is an alternative: **Server & Cloud >
Infrastructure > Servers > Actions > Open remote console**, then log in to Linux.
See the [IONOS console instructions](https://www.ionos.com/help/server-cloud-infrastructure/first-steps-vps/using-the-remote-console-for-server-access-vps-vps-linux-vps-windows-and-migrated-cloud-servers/).

In the trusted SSH session (or the alternative console), read the public ED25519
host-key fingerprint:

```bash
sudo ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub -E sha256
```

Record the complete `SHA256:...` value. This command does not generate keys or
restart SSH. If the public-key file is absent, stop and identify the server's
configured host-key type; do not generate or rotate keys to follow this example.

#### 2. Retrieve and compare the public key

On the operator's **local computer**, use exactly the hostname/IP and SSH port
configured as `VPS_HOST` and `VPS_PORT` in GitHub. The workflow defaults to port
22 when `VPS_PORT` is unset. Replace these example values:

```bash
HOST='vps.example.com'
PORT='22'
KNOWN_HOSTS=$(mktemp)
ssh-keyscan -p "$PORT" -t ed25519 "$HOST" > "$KNOWN_HOSTS"
ssh-keygen -lf "$KNOWN_HOSTS" -E sha256
```

The scan is untrusted until its full fingerprint matches step 1. If scanning
fails, returns no keys, or any returned key has an unexpected fingerprint, stop
and investigate. Never disable host checking or accept a changed key just to
make deployment pass.

After an exact match, display the entry:

```bash
cat "$KNOWN_HOSTS"
```

Copy the complete `host ssh-ed25519 AAAA...` line with the actual full key. For a
nonstandard port, `ssh-keyscan` produces `[host]:port ssh-ed25519 AAAA...`.
Do not copy the `# ... SSH-2.0-...` banner, ellipsis placeholders, or the
`SHA256:...` fingerprint instead of the key.

#### 3. Store the verified entry in GitHub

In the repository, open **Settings > Secrets and variables > Actions**. Under
**Repository secrets**, choose **New repository secret** (or update the existing
secret), name it `VPS_KNOWN_HOSTS`, paste the verified complete entry, and save.
See [GitHub's secret setup instructions](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets).
Never paste a server private host key or a login private key into this secret.
Do not record real secret values, host inventories, or screenshots in the repo.

After saving, remove the local temporary file:

```bash
rm -- "$KNOWN_HOSTS"
```

Saving the secret does not deploy anything. Do **not** push a tag or dispatch the
production workflow just to test this setup; both can trigger deployment. A
successful save is not evidence of a successful production SSH connection.
For host-key rotation or a hostname/port change, repeat the independent
verification before updating the secret. Keep release approval separate.

The workflow requires this secret and rejects unknown or changed host keys.
It passes refs and SSH data through environment variables, validates the existing
release-name format before SSH, limits its GitHub token to `contents: read`,
and disables credential persistence in both checkouts. Its four action references
pin the existing v5 actions to full commit SHAs. Python and uv versions are
explicitly pinned in the workflow.
These token settings do not change the VPS's Git credentials.

### Security Features

**Current Security Properties:**
- **No direct Docker commands** for the `github-actions` user
- **Immutable deployment entry points** (root-owned, github-actions cannot modify)
- **Limited sudo scope** (only specific deployment operations)
- **Proper access separation** (Git operations vs Docker operations)
- **Protected environment files** (.app.prod, .postgres.prod)

**Security Boundaries:**
- **github-actions user** cannot directly access Docker daemon
- **github-actions user** cannot modify deployment scripts
- **Environment secrets** have restricted file permissions

The deployment scripts build Compose inputs from the checkout owned by the
`github-actions` user. This limits direct Docker access but does not remove all
root-equivalent influence through those inputs. The accepted setup remains a
pragmatic boundary for this small deployment, not a hardened multi-tenant model.

### Updating Protected Deployment Scripts

The workflow runs the root-owned copies in `/opt/deployment-scripts/` using the
existing sudoers rules. When a script changes, review its contents, copy it to
the VPS and reinstall it. No installer or hash comparison is required; the CI
does not compare the installed copies against the repository.

Use the reviewed local files intended for the release and your existing verified
SSH access as `surf`. The examples show all three scripts; copy and install only
those that changed. Confirm the working files match the reviewed release and use
an operator-controlled home directory and staging files that other users cannot
replace. Stop if any command fails.

**1. On your local computer**, from the repository root (replace `YOUR-HOST`):

```bash
scp scripts/pre-deploy.sh scripts/deploy-production.sh scripts/post-deploy.sh \
  surf@YOUR-HOST:~/
```

For a nonstandard SSH port, add `-P PORT` to `scp`.

**2. On the VPS:** replace the protected copies and delete each uploaded Home
copy only after its installation succeeds.

```bash
sudo install -o root -g root -m 0755 ~/pre-deploy.sh /opt/deployment-scripts/ && rm ~/pre-deploy.sh
sudo install -o root -g root -m 0755 ~/deploy-production.sh /opt/deployment-scripts/ && rm ~/deploy-production.sh
sudo install -o root -g root -m 0755 ~/post-deploy.sh /opt/deployment-scripts/ && rm ~/post-deploy.sh
```

`install` overwrites the old protected file; no separate deletion there is needed.
The sudoers rules remain unchanged. `github-actions` must not be allowed to
overwrite the protected copies itself.

Install changed scripts **before** pushing the next release tag, which triggers
deployment. The required tide gate depends on installing the reviewed
`post-deploy.sh`; merging it does not update the protected VPS copy.
Copying/installing files does not run the scripts, restart containers or deploy
the application. Keep deployment approval separate.

### Configuration Management

**Environment File Ownership:**
```bash
ls -l .envs/
# Production env files (surf owns; github-actions group can read)
-rw-r----- surf github-actions .app.prod
-rw-r----- surf github-actions .postgres.prod
```

**Updating Production Configuration:**
```bash
# As surf user - upload new .app.prod file
scp .envs/.app.prod surf@vps:~/temp/
```
ssh as surf user to server and make it readable by github-actions group
```bash
ssh surf@vps
mv ~/temp/.app.prod /opt/git/surf-analytics/.envs/.app.prod
chgrp github-actions /opt/git/surf-analytics/.envs/.app.prod
chmod 640 /opt/git/surf-analytics/.envs/.app.prod
```

### Logging

Deploy and post-deploy stages append to `/tmp/surf-analytics-deploy-logs/`:
- `deploy.log` - Docker operations and health checks
- `post-deploy.log` - Application setup and migrations
- All three stages also write console output visible in GitHub Actions;
  pre-deploy has no separate log file

These are temporary files, not durable audit storage. Retention depends on the
host's `/tmp` cleanup policy.

### Health Checks

The deploy stage waits for the `surfhub` container's exact Docker state
`running healthy`; running without a healthcheck, starting, unhealthy, exited
and absent containers do not pass. Post-deploy checks the same state before
running migrations and periodic-task setup.

The Compose healthcheck and the final post-deploy probe call
`http://localhost:8000/health/` inside `surfhub` with
`X-Forwarded-Proto: https`. Both require a successful curl transfer and exactly
HTTP 200, not a redirect or another 2xx status. The header exercises Django's
existing trusted-proxy configuration without disabling HTTPS redirects.

`/health/` returns a static Django response. It does not query PostgreSQL or
Redis, exercise Celery/Beat/Flower, or test public nginx/TLS reachability. The
worker's `check_tide_model`, migrations, task setup and Django security check are
separate required steps; passing the health endpoint alone is not full-stack
validation. The tide gate performs real extraction/prediction without DB access,
but does not prove Celery broker delivery or Beat execution.

The focused local regression checks do not need Docker or VPS access:

```bash
python3 -m unittest discover -s scripts/tests -p 'test_deployment_*.py' -v
```

These tests are separate from `make check` and the current CI jobs.

### Troubleshooting

**Common Issues:**

1. **SSH Key Access**: Ensure github-actions user has proper SSH keys for GitHub
2. **Environment File Permissions**: Verify github-actions can read .app.prod and .postgres.prod (640 perms)
3. **Sudoers Rule**: Test with `sudo -l` as github-actions user
4. **Docker Socket**: Should only be accessible via sudo-executed scripts

**Manual stage execution (requires deployment approval):**
These commands change the checkout, restart production and run migrations. They
are not read-only diagnostics. Substitute an approved release tag; use the
health and log observations above for inspection without running a deployment.

```bash
# Connect as github-actions user
ssh github-actions@vps

# Check out the approved release
/opt/deployment-scripts/pre-deploy.sh v0.2.6-test

# Deploy it and run required setup
sudo /opt/deployment-scripts/deploy-production.sh v0.2.6-test
sudo /opt/deployment-scripts/post-deploy.sh v0.2.6-test

# Test Docker access (should fail - security working)
docker ps  # Should get permission denied
```

### Failure Recovery

A failed deploy or post-deploy stage does not restore the previous checkout,
containers or database. The current script stops services before building the
replacement, so build failure can leave the service down.

Stop further release attempts, inspect the failing stage and container logs, and
identify the previous revision from pre-deploy output. Choose an approved
forward fix or manual recovery. Before reverting code or restoring a backup,
check migration/schema compatibility and the data lost by restoration. Use the
[backup and restore runbook](../scripts/BACKUP.md); a workflow rerun is another
deployment, not an automatic rollback.

### Production Deployment Commands

**Trigger Deployment (only after release approval and script installation):**
```bash
# Create and push tag to trigger CI/CD
git tag v0.0.0-test
git push origin v0.0.0-test

# Or rerun an existing remote tag explicitly
gh workflow run deploy-production.yml --ref v0.0.0
```

**Monitor Deployment:**
- GitHub Actions logs: Real-time deployment progress
- VPS logs: `/tmp/surf-analytics-deploy-logs/`
- Application health: `https://yourdomain.com/health/`

### PostgreSQL 15 to 18 Upgrade

Completed on 2026-09-09 with release `v0.5.4-updatepg18redis8`. The following is
migration context, not a step to repeat during ordinary deployments.

The runtime update keeps the `postgres_data` volume name but changes its mount
from `/var/lib/postgresql/data` to `/var/lib/postgresql`. Existing PG15 data must
not be reused as PG18's data directory. For the agreed rollout with no active
users, create a fresh PG15 dump with the existing backup script, check the archive,
then stop Compose. There is no separate writer-stop phase; background changes
after the dump snapshot will not be retained. Identify the project's PostgreSQL
volume using `docker volume ls` or a Docker UI, and recreate only that volume.
Check out the reviewed new commit, start only PG18, restore with the same backup
script and review its output, then trigger the normal tag deployment. Do not use
`down -v` or deploy the full stack before restoration.

The [completed rollout record](plans/2026-09-09-runtime-rollout.md) retains the
agreed individual commands. Redis's volume was left intact; the PostgreSQL backup
does not cover Redis recovery. Do not blindly downgrade Redis8 persistence to
Redis7. No new deployment service or CI bypass was introduced.

### Database Backups

Use the [PostgreSQL backup runbook](../scripts/BACKUP.md) for backup and restore
commands, configuration, cron/logrotate setup, retention and optional rclone
off-host copies. Backup creation and off-host sync are not deployment steps;
verify the operator-managed schedule and recoverability separately.

### FES2022b Tide Model Data

New or changed spot coordinates require FES2022b ocean tide constituent files
mounted read-only into `celery-worker`. Daily predictions use stored constants
and do not reread the raw files. Production deployment requires the dataset even
when existing stored constants are available; development can omit it when not
exercising extraction.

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

# Inventory check only; the required command below validates exact constituent
# names, readability, extraction and prediction. A count alone is insufficient.
ls *_fes2022.nc | wc -l  # expect 34
ls mask_fes2022B.nc       # distributed mask; not used by the extractor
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

**Environment variable:** ensure the operator-managed `.envs/.app.prod` sets:
```
TIDE_MODEL_DIR=/data/fes2022b
```

**Required validation (also run automatically by the installed post-deploy script):**
```bash
sudo docker compose -f docker-compose.prod.yml exec -T celery-worker \
  uv run --no-sync python manage.py check_tide_model
```

The command opens all 34 expected constituent files, extracts the fixed public
Ericeira reference (38.9626, -9.4195), and runs an actual one-day prediction for
2026-03-17 UTC. Results must be finite and within broad reference-site plausibility
bounds. It does not query or write the database, enqueue tasks, modify FES files,
or establish absolute geophysical accuracy. Run it in `celery-worker`, not
`surfhub`, because only the worker has the FES mount.

The required post-deploy gate runs before migrations and schedule setup, after
the existing deploy stage has started the replacement stack. Missing/unreadable
files, incomplete extraction, no reference coverage, or invalid prediction exit
nonzero through Compose, the protected script and SSH to fail GitHub Actions.
It does not roll back the running replacement or prevent already-running tasks.
Install the changed protected script manually as described
[above](#updating-protected-deployment-scripts), before the next approved release.

For a failed check, inspect `TIDE_MODEL_DIR`, the read-only mount, permissions and
the named constituent files. Do not bypass the gate or erase valid stored
constants to make it pass. A single spot without geographic coverage is skipped
without overwriting its stored data; a partially covered extraction is rejected.

**After data validation (queues tasks and writes application data):**
```bash
# Queue initial extraction for all spots (runs asynchronously on celery-worker)
sudo docker compose -f docker-compose.prod.yml exec surfhub \
  uv run --no-sync python manage.py extract_tide_constituents --all

# Register periodic tasks (if not already done)
sudo docker compose -f docker-compose.prod.yml exec surfhub \
  uv run --no-sync python manage.py setup_periodic_tasks

# After worker tasks finish, verify stored constituents
sudo docker compose -f docker-compose.prod.yml exec surfhub \
  uv run --no-sync python manage.py shell -c "
from weather.models import TideConstituent
print(f'{TideConstituent.objects.count()} spots have tide constants')
"
```

**Ongoing**: `update_tide_predictions` runs daily at 2:00 UTC via Celery Beat. `cleanup_old_tide_predictions` runs at 2:30 UTC. No manual intervention needed after initial setup.

### Swap

For the intended 2 GB swap safety net, check `free -h` and the existing host
configuration first. Run this setup only if swap is not already provisioned:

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
pre-deploy tests, container health checks, and explicit post-deploy validation.
It intentionally uses manual protected-script installation and manual recovery
instead of zero-downtime or automatic rollback machinery.
