#!/usr/bin/env bash
#
# PostgreSQL backup via docker compose exec.
# No port exposure or DATABASE_URL needed — runs pg_dump inside the container.
#
# Usage:
#   ./scripts/backup-database-docker.sh
#   ./scripts/backup-database-docker.sh --restore latest
#   ./scripts/backup-database-docker.sh --restore 2026-03-04_030000
#   ./scripts/backup-database-docker.sh --list
#
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

# --- Configuration -----------------------------------------------------------

COMPOSE_FILE="${COMPOSE_FILE:-$PROJECT_ROOT/docker-compose.prod.yml}"
DB_SERVICE="${DB_SERVICE:-db-postgres}"
DB_USER="${DB_USER:-surfhub}"
DB_NAME="${DB_NAME:-surfhub_db}"
BACKUP_DIR="${BACKUP_DIR:-$PROJECT_ROOT/backups}"
BACKUP_RETAIN_DAYS="${BACKUP_RETAIN_DAYS:-30}"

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

    log "Starting backup (container: $DB_SERVICE)..."
    docker compose -f "$COMPOSE_FILE" exec -T "$DB_SERVICE" \
        pg_dump -U "$DB_USER" -d "$DB_NAME" \
        --no-owner --no-privileges --clean --if-exists \
        | gzip > "$outfile"

    local size
    size=$(du -h "$outfile" | cut -f1)
    log "Backup complete: $outfile ($size)"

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

    echo "WARNING: This will overwrite the database with:"
    echo "  $backup_file"
    echo "  Target: docker container ($DB_SERVICE)"
    echo ""
    read -rp "Type 'yes' to continue: " confirm
    if [[ "$confirm" != "yes" ]]; then
        echo "Aborted."
        exit 0
    fi

    log "Restoring $backup_file..."
    gunzip -c "$backup_file" | docker compose -f "$COMPOSE_FILE" exec -T "$DB_SERVICE" \
        psql -U "$DB_USER" -d "$DB_NAME"
    log "Restore complete."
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
    --list)
        do_list
        ;;
    --help|-h)
        echo "Usage: $0 [COMMAND]"
        echo ""
        echo "  (no args)       Create a new backup via docker compose exec"
        echo "  --restore       Restore to docker container (interactive confirm)"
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
