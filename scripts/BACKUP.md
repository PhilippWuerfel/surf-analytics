# PostgreSQL Backup

Backup and restore for PostgreSQL running in Docker Compose. Runs `pg_dump` inside the container via `docker compose exec` — no port exposure or DATABASE_URL needed.

Optional `--direct` mode connects via `DATABASE_URL` (TCP) for external databases (e.g. one-time Supabase dump).

## Requirements

- `docker` and `docker compose` (no `pg_dump` install needed on host)
- User running the script must have Docker socket access (be in the `docker` group)
- For `--direct` mode: `pg_dump` / `psql` on the host (`sudo apt install postgresql-client`)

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

Add cron job (daily at 3 AM):
```bash
crontab -e
```
```cron
0 3 * * * /opt/git/surf-analytics/scripts/backup-database.sh >> /var/log/db-backup.log 2>&1
```

Verify: `crontab -l`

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

### Local development

Override the compose file to use your dev stack:

```bash
COMPOSE_FILE=docker-compose.yml ./scripts/backup-database.sh
COMPOSE_FILE=docker-compose.yml ./scripts/backup-database.sh --restore latest
```

## Configuration

Override via environment variables (all have sensible defaults):

| Variable | Default | Description |
|----------|---------|-------------|
| `COMPOSE_FILE` | `<project>/docker-compose.prod.yml` | Docker Compose file to use |
| `DB_SERVICE` | `db-postgres` | Compose service name |
| `DB_USER` | `surfhub` | PostgreSQL user |
| `DB_NAME` | `surfhub_db` | PostgreSQL database |
| `BACKUP_DIR` | `<project>/backups/` | Where dumps are stored |
| `BACKUP_RETAIN_DAYS` | `30` | Auto-delete backups older than this |
| `RCLONE_REMOTE` | *(none)* | rclone remote path for `--sync` (e.g. `nextcloud:backups/surfpulse`) |

For `--direct` mode, set `DATABASE_URL` in `.envs/.backup` (see `.envs/.backup.example`).
