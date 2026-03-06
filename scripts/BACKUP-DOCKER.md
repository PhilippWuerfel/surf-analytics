# PostgreSQL Backup (Docker)

Backup script for self-hosted PostgreSQL running in Docker Compose. Runs `pg_dump` inside the container via `docker compose exec` — no port exposure or DATABASE_URL needed.

Backup files are stored on the VPS host filesystem in `backups/`, using the same naming convention as `backup-database.sh` (`db_YYYY-MM-DD_HHMMSS.sql.gz`).

## Requirements

- `docker` and `docker compose` (no `pg_dump` install needed on host)
- User running the script must have Docker socket access (be in the `docker` group)

## Usage

| Command | Description |
|---------|-------------|
| `./scripts/backup-database-docker.sh` | Create a new backup |
| `./scripts/backup-database-docker.sh --list` | List existing backups |
| `./scripts/backup-database-docker.sh --restore latest` | Restore to container (interactive confirm) |
| `./scripts/backup-database-docker.sh --restore 2026-03-04` | Restore specific backup by date fragment |

## Cron Setup

The cron job runs on the VPS host. It execs into the Postgres container, pipes the dump back to the host.

```bash
crontab -e
```

Add (daily at 3 AM):
```cron
0 3 * * * /opt/git/surf-analytics/scripts/backup-database-docker.sh >> /var/log/db-backup.log 2>&1
```

Verify: `crontab -l`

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

## Cloud Sync

Point `BACKUP_DIR` to a Nextcloud-synced folder, or symlink:

```bash
ln -s ~/YourSyncFolder/backups/surfhub /opt/git/surf-analytics/backups
```
