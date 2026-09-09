# PostgreSQL Backup

Backup and restore for PostgreSQL running in Docker Compose. Runs `pg_dump` inside the container via `docker compose exec` — no port exposure or DATABASE_URL needed.

Optional `--direct` mode creates a dump via `DATABASE_URL` (TCP) for external
databases. Restore always targets the configured Docker Compose database, even
when `--direct` is supplied.

**Direct-mode limitation:** the current script prints `DATABASE_URL` when starting
a dump. Do not use a credential-bearing URL until that logging is corrected;
do not capture or share credentials in backup logs.

## Requirements

- For container backup/restore: `docker` and `docker compose` (no `pg_dump`
  install needed on host)
- For container backup/restore, the user running the script must have Docker
  socket access (for example, the operator's `surf` account in the `docker` group)
- For direct dumps: `pg_dump` on the host (`sudo apt install postgresql-client`)

## Setup

### 1. Test a backup

```bash
./scripts/backup-database.sh
```

Check the output:
```bash
./scripts/backup-database.sh --list
```

### 2. Set up cron (VPS)

Create the log file (surf user can't create files in `/var/log/`):
```bash
sudo touch /var/log/db-backup.log && sudo chown surf:surf /var/log/db-backup.log
```

Add cron job as `surf` (daily at 3 AM in the host cron timezone):
```bash
crontab -e
```
```cron
0 3 * * * /opt/git/surf-analytics/scripts/backup-database.sh >> /var/log/db-backup.log 2>&1
```

Verify: `crontab -l`

Cron reads the script at this path on every run. Updating that file on the VPS
requires no cron change or restart. The restore-only SQL error handling does not
change this backup job.

Optional logrotate (`/etc/logrotate.d/db-backup`):
```
/var/log/db-backup.log {
    weekly
    rotate 4
    compress
    missingok
    notifempty
}
```

### 3. Off-host sync via rclone (recommended)

Sync backups to a remote location (e.g. Nextcloud via WebDAV) so they survive VPS disk failure.

**Install rclone on VPS:**
```bash
sudo apt install rclone
```

**Configure a remote (e.g. Nextcloud WebDAV):**
```bash
rclone config
# name: nextcloud
# type: webdav
# url: https://<nextcloud-host>/remote.php/dav/files/<username>/
# vendor: nextcloud
# user: <username>
# pass: <app-password from Nextcloud security settings>
```

**Test the remote:**
```bash
rclone lsd nextcloud:
rclone mkdir nextcloud:backups/surfpulse
```

**Add to `.envs/.backup`:**
```
RCLONE_REMOTE=nextcloud:backups/surfpulse
```

**Update cron to sync after each backup:**
```cron
0 3 * * * /opt/git/surf-analytics/scripts/backup-database.sh --sync >> /var/log/db-backup.log 2>&1
```

**Ad-hoc sync of latest backup:**
```bash
./scripts/backup-database.sh --sync-only
```

## Usage

| Command | Description |
|---------|-------------|
| `./scripts/backup-database.sh` | Backup via docker compose exec |
| `./scripts/backup-database.sh --list` | List existing backups |
| `./scripts/backup-database.sh --restore latest` | Restore latest (interactive confirm) |
| `./scripts/backup-database.sh --restore 2026-03-04` | Restore by date fragment |
| `./scripts/backup-database.sh --sync` | Backup + upload to rclone remote |
| `./scripts/backup-database.sh --sync-only` | Upload latest backup (no new dump) |
| `./scripts/backup-database.sh --direct` | Backup via DATABASE_URL (TCP) |
| `./scripts/backup-database.sh --direct --schema public` | Dump only public schema |

### Restore limitations

Restoration is destructive and requires an explicit `yes` confirmation. Select
the intended Compose file, database and backup before proceeding; stop writers
and review migration compatibility under a separately approved recovery plan.

The script uses `psql -v ON_ERROR_STOP=1`: the first SQL error stops restoration
with a failing exit status and no `Restore complete` message. Previously executed
statements are not rolled back. Inspect restore output and validate the restored
data; the completion message alone is not proof of a successful restore.

### Local development

Override the compose file to use your dev stack:

```bash
COMPOSE_FILE=docker-compose.yml ./scripts/backup-database.sh
COMPOSE_FILE=docker-compose.yml ./scripts/backup-database.sh --restore latest
```

## Configuration

The script sources the shell configuration file `.envs/.backup` when present.
Caller-supplied environment variables take precedence over values in that file;
otherwise the defaults below apply. Keep the file private and operator-controlled
because sourcing it executes shell code.

| Variable | Default | Description |
|----------|---------|-------------|
| `BACKUP_ENV_FILE` | `<project>/.envs/.backup` | Alternative shell configuration file |
| `COMPOSE_FILE` | `<project>/docker-compose.prod.yml` | Docker Compose file to use |
| `DB_SERVICE` | `db-postgres` | Compose service name |
| `DB_USER` | `surfhub` | PostgreSQL user |
| `DB_NAME` | `surfhub_db` | PostgreSQL database |
| `BACKUP_DIR` | `<project>/backups/` | Where dumps are stored |
| `BACKUP_RETAIN_DAYS` | `30` | Auto-delete backups older than this |
| `RCLONE_REMOTE` | *(none)* | rclone remote path for `--sync` (e.g. `nextcloud:backups/surfpulse`) |

For direct dump configuration, see [`.envs/.backup.example`](../.envs/.backup.example)
and the direct-mode logging limitation above.

Local files are pruned after successful backup creation using
`BACKUP_RETAIN_DAYS`; `0` disables pruning. Sync uses `rclone copy` for the newest
backup only: it neither uploads all older backups nor deletes remote copies.
Configure remote retention separately and test recoverability independently of
a successful upload.
