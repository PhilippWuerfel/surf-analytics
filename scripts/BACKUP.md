# PostgreSQL Backup

Backup script for the production PostgreSQL database. Designed to run via cron on both the VPS and local machine, giving you redundant copies with zero extra cost.

## Strategy

```
Production DB ──> VPS cron backup ──> ~/backups/ ──> cloud sync (Nextcloud, Dropbox, etc.)
                                                         │
Local machine cron backup ──> ~/backups/ ────────────────┘
                                  │
                                  └──> --load-local ──> local Docker PostgreSQL (dev/test)
```

- **Two cron locations** (VPS + local) = backups stored in 2 places
- **Cloud sync** on the backup directory = 3rd copy
- **--load-local** loads the latest dump into your Docker PostgreSQL for dev/testing

## Requirements

`pg_dump` and `psql` (PostgreSQL client tools).

```bash
# Ubuntu/Debian
sudo apt install postgresql-client

# macOS
brew install libpq    # or: brew install postgresql
```

Verify: `pg_dump --version` (needs to match or exceed your database PostgreSQL version).

## Setup

### 1. Create the env file

```bash
cp .envs/.backup.example .envs/.backup
```

Edit `.envs/.backup` and set your `DATABASE_URL` (the connection string for your production PostgreSQL).

### 2. Test a backup

```bash
./scripts/backup-database.sh
```

Check the output:
```bash
./scripts/backup-database.sh --list
```

### 3. Set up cron

Run on both VPS and local machine:

```bash
crontab -e
```

Add (daily at 3 AM):
```cron
0 3 * * * /absolute/path/to/surf-analytics/scripts/backup-database.sh >> /var/log/db-backup.log 2>&1
```

Adjust path and schedule as needed. Use `crontab -l` to verify.

### 4. Cloud sync (optional)

Point `BACKUP_DIR` in `.envs/.backup` to a folder synced by your cloud storage (Nextcloud, Dropbox, Google Drive, Syncthing, etc.), or symlink:

```bash
ln -s ~/YourSyncFolder/backups/surfhub ~/dev/github/surf-analytics/backups
```

## Usage

| Command | Description |
|---------|-------------|
| `./scripts/backup-database.sh` | Create a new backup |
| `./scripts/backup-database.sh --list` | List existing backups |
| `./scripts/backup-database.sh --load-local` | Load latest backup into local Docker PostgreSQL |
| `./scripts/backup-database.sh --restore latest` | Restore to remote database (interactive confirm) |
| `./scripts/backup-database.sh --restore 2026-03-04` | Restore specific backup by date fragment |

## Configuration

All config lives in `.envs/.backup` (see `.envs/.backup.example`):

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | (required) | Production database connection string |
| `BACKUP_DIR` | `<project>/backups/` | Where dumps are stored |
| `BACKUP_RETAIN_DAYS` | `30` | Auto-delete backups older than this |
| `LOCAL_DB_URL` | `postgresql://postgres:postgres@localhost:5432/surfhub` | Target for `--load-local` |

## Loading into local Docker PostgreSQL

Make sure your Docker PostgreSQL is running, then:

```bash
./scripts/backup-database.sh --load-local
```

This pipes the latest backup into your local database. Useful for testing with production-like data.

If your Docker PostgreSQL uses different credentials, set `LOCAL_DB_URL` in `.envs/.backup`.
