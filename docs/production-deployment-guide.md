# Production Deployment Guide

## Current Production Setup

This documents the intentionally small CI/CD deployment configuration for the
surf-analytics application.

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

```bash
# /etc/sudoers.d/github-actions
github-actions ALL=(root) NOPASSWD: /opt/deployment-scripts/deploy-production.sh, /opt/deployment-scripts/pre-deploy.sh, /opt/deployment-scripts/post-deploy.sh
```

### Deployment Pipeline

**GitHub Actions Workflow (`deploy-production.yml`):**

1. **Pre-Deploy Stage** - Runs as `github-actions` user
   ```bash
   ssh github-actions@vps '/opt/deployment-scripts/pre-deploy.sh v1.0.0'
   ```
   - Git fetch operations
   - Repository status checks
   - Uses github-actions SSH keys for GitHub access

2. **Deploy Stage** - Runs as `root` via sudo
   ```bash
   ssh github-actions@vps 'sudo /opt/deployment-scripts/deploy-production.sh v1.0.0'
   ```
   - Docker compose operations
   - Container health checks
   - Full docker socket access

3. **Post-Deploy Stage** - Runs as `root` via sudo
   ```bash
   ssh github-actions@vps 'sudo /opt/deployment-scripts/post-deploy.sh v1.0.0'
   ```
   - Database migrations
   - Periodic task setup
   - Final health verification
   - Django production security checklist
   - Any failed required step stops the deployment workflow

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
pin the existing v5 actions to full commit SHAs; Python and uv settings are unchanged.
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
those that changed. Stop if any command fails.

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
deployment. Copying/installing files does not run the scripts, restart containers
or deploy the application. Keep deployment approval separate.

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

All deployment operations log to `/tmp/surf-analytics-deploy-logs/`:
- `deploy.log` - Docker operations and health checks
- `post-deploy.log` - Application setup and migrations
- Console output visible in GitHub Actions

Logs automatically cleared on system reboot (temporary storage).

### Health Checks

**Two-tier health verification:**
1. **Container Status**: Docker compose container health
2. **Application Health**: Django `/health/` endpoint verification

**Health check flow:**
- Deploy stage: Container-level health only (before migrations)
- Post-deploy stage: Full application health (after migrations)

### Troubleshooting

**Common Issues:**

1. **SSH Key Access**: Ensure github-actions user has proper SSH keys for GitHub
2. **Environment File Permissions**: Verify github-actions can read .app.prod and .postgres.prod (640 perms)
3. **Sudoers Rule**: Test with `sudo -l` as github-actions user
4. **Docker Socket**: Should only be accessible via sudo-executed scripts

**Manual Testing:**
```bash
# Test as github-actions user
ssh github-actions@vps

# Test Git operations (should work)
/opt/deployment-scripts/pre-deploy.sh v0.2.6-test

# Test Docker operations (should work with sudo)
sudo /opt/deployment-scripts/deploy-production.sh v0.2.6-test
sudo /opt/deployment-scripts/post-deploy.sh v0.2.6-test

# Test Docker access (should fail - security working)
docker ps  # Should get permission denied
```

### Production Deployment Commands

**Trigger Deployment:**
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
pre-deploy tests, container health checks, and explicit post-deploy validation.
It intentionally uses manual protected-script installation and manual recovery
instead of zero-downtime or automatic rollback machinery.
