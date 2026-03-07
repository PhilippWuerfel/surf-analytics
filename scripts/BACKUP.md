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

```bash
crontab -e
```

Add (daily at 3 AM):
```cron
0 3 * * * /opt/git/surf-analytics/scripts/backup-database.sh >> /var/log/db-backup.log 2>&1
```

Verify: `crontab -l`

### 3. Cloud sync (optional)

Point `BACKUP_DIR` to a folder synced by cloud storage, or symlink:

```bash
ln -s ~/YourSyncFolder/backups/surfhub /opt/git/surf-analytics/backups
```

## Usage

| Command | Description |
|---------|-------------|
| `./scripts/backup-database.sh` | Backup via docker compose exec |
| `./scripts/backup-database.sh --list` | List existing backups |
| `./scripts/backup-database.sh --restore latest` | Restore latest (interactive confirm) |
| `./scripts/backup-database.sh --restore 2026-03-04` | Restore by date fragment |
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

For `--direct` mode, set `DATABASE_URL` in `.envs/.backup` (see `.envs/.backup.example`).
