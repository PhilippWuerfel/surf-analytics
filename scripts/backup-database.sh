#!/usr/bin/env bash
#
# PostgreSQL backup script.
# Intended for cron on both local machine and VPS.
#
# Usage:
#   ./scripts/backup-database.sh
#   ./scripts/backup-database.sh --restore latest
#   ./scripts/backup-database.sh --restore 2026-03-04_030000
#   ./scripts/backup-database.sh --load-local
#   ./scripts/backup-database.sh --list
#
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

# --- Configuration -----------------------------------------------------------

ENV_FILE="${BACKUP_ENV_FILE:-$PROJECT_ROOT/.envs/.backup}"
if [[ ! -f "$ENV_FILE" ]]; then
    echo "ERROR: env file not found: $ENV_FILE"
    echo "Copy .envs/.backup.example and fill in your credentials."
    exit 1
fi
# shellcheck source=/dev/null
source "$ENV_FILE"

: "${DATABASE_URL:?Set DATABASE_URL in $ENV_FILE}"

BACKUP_DIR="${BACKUP_DIR:-$PROJECT_ROOT/backups}"
BACKUP_RETAIN_DAYS="${BACKUP_RETAIN_DAYS:-30}"
LOCAL_DB_URL="${LOCAL_DB_URL:-postgresql://postgres:postgres@localhost:5432/surfhub}"

# --- Functions ----------------------------------------------------------------

timestamp() { date +%Y-%m-%d_%H%M%S; }

log() { echo "[$(date '+%H:%M:%S')] $*"; }

ensure_backup_dir() {
    mkdir -p "$BACKUP_DIR"
}

do_backup() {
    ensure_backup_dir
    local ts
    ts="$(timestamp)"
    local outfile="$BACKUP_DIR/db_${ts}.sql.gz"

    log "Starting backup..."
    pg_dump "$DATABASE_URL" \
        --no-owner \
        --no-privileges \
        --clean \
        --if-exists \
        | gzip > "$outfile"

    local size
    size=$(du -h "$outfile" | cut -f1)
    log "Backup complete: $outfile ($size)"

    # Prune backups older than retention period
    if [[ "$BACKUP_RETAIN_DAYS" -gt 0 ]]; then
        local deleted
        deleted=$(find "$BACKUP_DIR" -name "db_*.sql.gz" -mtime +"$BACKUP_RETAIN_DAYS" -delete -print | wc -l)
        if [[ "$deleted" -gt 0 ]]; then
            log "Pruned $deleted backup(s) older than ${BACKUP_RETAIN_DAYS} days"
        fi
    fi
}

get_latest_backup() {
    ls -t "$BACKUP_DIR"/db_*.sql.gz 2>/dev/null | head -1
}

resolve_backup_file() {
    local target="$1"
    if [[ "$target" == "latest" ]]; then
        get_latest_backup
    else
        ls -t "$BACKUP_DIR"/db_*"${target}"*.sql.gz 2>/dev/null | head -1
    fi
}

do_restore() {
    local target="${1:-latest}"
    local backup_file
    backup_file="$(resolve_backup_file "$target")"

    if [[ -z "$backup_file" || ! -f "$backup_file" ]]; then
        echo "ERROR: No backup found matching '$target' in $BACKUP_DIR"
        exit 1
    fi

    echo "WARNING: This will overwrite the remote database with:"
    echo "  $backup_file"
    echo ""
    read -rp "Type 'yes' to continue: " confirm
    if [[ "$confirm" != "yes" ]]; then
        echo "Aborted."
        exit 0
    fi

    log "Restoring $backup_file..."
    gunzip -c "$backup_file" | psql "$DATABASE_URL"
    log "Restore complete."
}

do_load_local() {
    local backup_file
    backup_file="$(get_latest_backup)"

    if [[ -z "$backup_file" || ! -f "$backup_file" ]]; then
        echo "ERROR: No backups found in $BACKUP_DIR"
        exit 1
    fi

    log "Loading $backup_file into local database..."
    log "Target: $LOCAL_DB_URL"
    gunzip -c "$backup_file" | psql "$LOCAL_DB_URL"
    log "Local database loaded."
}

do_list() {
    ensure_backup_dir
    echo "Backups in $BACKUP_DIR:"
    echo ""
    if ls "$BACKUP_DIR"/db_*.sql.gz &>/dev/null; then
        ls -lh "$BACKUP_DIR"/db_*.sql.gz | awk '{print $5, $9}'
    else
        echo "  (none)"
    fi
}

# --- Main ---------------------------------------------------------------------

case "${1:-}" in
    --restore)
        do_restore "${2:-latest}"
        ;;
    --load-local)
        do_load_local
        ;;
    --list)
        do_list
        ;;
    --help|-h)
        echo "Usage: $0 [--restore [latest|TIMESTAMP]] [--load-local] [--list]"
        echo ""
        echo "  (no args)       Create a new backup"
        echo "  --restore       Restore to remote database (interactive confirm)"
        echo "  --load-local    Load latest backup into local Docker PostgreSQL"
        echo "  --list          List existing backups"
        exit 0
        ;;
    "")
        do_backup
        ;;
    *)
        echo "Unknown option: $1 (try --help)"
        exit 1
        ;;
esac
