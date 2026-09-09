#!/usr/bin/env bash
#
# PostgreSQL backup & restore.
#
# Default mode: runs pg_dump inside the Docker container via `docker compose exec`.
# No port exposure or DATABASE_URL needed.
# Usage:
#  linking to specific compose file:
#  COMPOSE_FILE=docker-compose.yml ./scripts/backup-database.sh
#  defaulting to docker-compose.prod.yml:
#  ./scripts/backup-database.sh
#
# Direct mode (--direct): connects via DATABASE_URL (TCP). Requires pg_dump/psql
# on the host. Useful for dumping from external databases (e.g. Supabase).
#
# Usage:
#   ./scripts/backup-database.sh                              # create backup (docker)
#   ./scripts/backup-database.sh --list                       # list backups
#   ./scripts/backup-database.sh --restore latest             # restore latest
#   ./scripts/backup-database.sh --restore 2026-03-04         # restore by date
#   ./scripts/backup-database.sh --sync                       # backup + upload to rclone remote
#   ./scripts/backup-database.sh --sync-only                  # only upload latest backup (no new dump)
#   ./scripts/backup-database.sh --direct                     # backup via DATABASE_URL
#   ./scripts/backup-database.sh --direct --schema public     # dump only public schema
#
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

# --- Load config from .envs/.backup (if it exists) --------------------------
# Provides BACKUP_DIR, BACKUP_RETAIN_DAYS, and DATABASE_URL (for --direct).
# Environment variables already set take precedence.

BACKUP_ENV_FILE="${BACKUP_ENV_FILE:-$PROJECT_ROOT/.envs/.backup}"
if [[ -f "$BACKUP_ENV_FILE" ]]; then
    # Preserve values explicitly supplied by the caller. A sourced file would
    # otherwise overwrite exported environment variables.
    declare -A caller_env=()
    for name in DATABASE_URL COMPOSE_FILE DB_SERVICE DB_USER DB_NAME BACKUP_DIR BACKUP_RETAIN_DAYS RCLONE_REMOTE; do
        if [[ -v "$name" ]]; then
            caller_env["$name"]="${!name}"
        fi
    done

    # shellcheck source=/dev/null
    source "$BACKUP_ENV_FILE"

    for name in "${!caller_env[@]}"; do
        printf -v "$name" '%s' "${caller_env[$name]}"
        export "$name"
    done
    unset caller_env name
fi

# --- Configuration (defaults for anything not set above) ---------------------

COMPOSE_FILE="${COMPOSE_FILE:-$PROJECT_ROOT/docker-compose.prod.yml}"
DB_SERVICE="${DB_SERVICE:-db-postgres}"
DB_USER="${DB_USER:-surfhub}"
DB_NAME="${DB_NAME:-surfhub_db}"
BACKUP_DIR="${BACKUP_DIR:-$PROJECT_ROOT/backups}"
BACKUP_RETAIN_DAYS="${BACKUP_RETAIN_DAYS:-30}"

# --- Helpers -----------------------------------------------------------------

timestamp() { date +%Y-%m-%d_%H%M%S; }

log() { echo "[$(date '+%H:%M:%S')] $*"; }

ensure_backup_dir() {
    mkdir -p "$BACKUP_DIR"
}

prune_old_backups() {
    if [[ "$BACKUP_RETAIN_DAYS" -gt 0 ]]; then
        local deleted
        deleted=$(find "$BACKUP_DIR" -name "db_*.sql.gz" -mtime +"$BACKUP_RETAIN_DAYS" -delete -print | wc -l)
        if [[ "$deleted" -gt 0 ]]; then
            log "Pruned $deleted backup(s) older than ${BACKUP_RETAIN_DAYS} days"
        fi
    fi
}

get_latest_backup() {
    ls -t "$BACKUP_DIR"/db_*.sql.gz 2>/dev/null | head -1 || true
}

resolve_backup_file() {
    local target="$1"
    if [[ "$target" == "latest" ]]; then
        get_latest_backup
    else
        ls -t "$BACKUP_DIR"/db_*"${target}"*.sql.gz 2>/dev/null | head -1 || true
    fi
}

# --- Validate DATABASE_URL for --direct mode --------------------------------

require_database_url() {
    if [[ -z "${DATABASE_URL:-}" ]]; then
        echo "ERROR: DATABASE_URL not set."
        echo "Set it in $BACKUP_ENV_FILE (see .envs/.backup.example)."
        exit 1
    fi
}

# --- Sync to remote (rclone) -------------------------------------------------

do_sync() {
    if ! command -v rclone &>/dev/null; then
        log "WARNING: rclone not installed, skipping sync"
        return 1
    fi
    if [[ -z "${RCLONE_REMOTE:-}" ]]; then
        log "ERROR: RCLONE_REMOTE not set. Set it in $BACKUP_ENV_FILE"
        return 1
    fi
    local latest
    latest="$(get_latest_backup)"
    if [[ -z "$latest" ]]; then
        log "ERROR: No backup file to sync"
        return 1
    fi
    log "Syncing $(basename "$latest") to $RCLONE_REMOTE..."
    rclone copy "$latest" "$RCLONE_REMOTE" --progress
    log "Sync complete."
}

# --- Actions -----------------------------------------------------------------

do_backup_docker() {
    local extra_args=("$@")
    ensure_backup_dir
    local outfile="$BACKUP_DIR/db_$(timestamp).sql.gz"

    log "Starting backup (container: $DB_SERVICE)..."
    docker compose -f "$COMPOSE_FILE" exec -T "$DB_SERVICE" \
        pg_dump -U "$DB_USER" -d "$DB_NAME" \
        --no-owner --no-privileges --clean --if-exists \
        "${extra_args[@]}" \
        | gzip > "$outfile"

    log "Backup complete: $outfile ($(du -h "$outfile" | cut -f1))"
    prune_old_backups
}

do_backup_direct() {
    local extra_args=("$@")
    require_database_url
    ensure_backup_dir
    local outfile="$BACKUP_DIR/db_$(timestamp).sql.gz"

    log "Starting backup (direct: $DATABASE_URL)..."
    pg_dump "$DATABASE_URL" \
        --no-owner --no-privileges --clean --if-exists \
        "${extra_args[@]}" \
        | gzip > "$outfile"

    log "Backup complete: $outfile ($(du -h "$outfile" | cut -f1))"
    prune_old_backups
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
        psql -v ON_ERROR_STOP=1 -U "$DB_USER" -d "$DB_NAME"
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

# --- Main --------------------------------------------------------------------

DIRECT=false
SYNC=false
PG_EXTRA_ARGS=()

# Parse flags
while [[ $# -gt 0 ]]; do
    case "$1" in
        --direct)
            DIRECT=true
            shift
            ;;
        --schema)
            PG_EXTRA_ARGS+=("--schema=$2")
            shift 2
            ;;
        --sync)
            SYNC=true
            shift
            ;;
        --sync-only)
            do_sync
            exit $?
            ;;
        --restore)
            do_restore "${2:-latest}"
            exit 0
            ;;
        --list)
            do_list
            exit 0
            ;;
        --help|-h)
            echo "Usage: $0 [OPTIONS]"
            echo ""
            echo "  (no args)                  Backup via docker compose exec"
            echo "  --direct                   Backup via DATABASE_URL (TCP)"
            echo "  --schema <name>            Dump only this schema (use with --direct)"
            echo "  --sync                     Upload backup to rclone remote after creating it"
            echo "  --sync-only                Upload latest existing backup (no new dump)"
            echo "  --restore [latest|DATE]    Restore backup to docker container"
            echo "  --list                     List existing backups"
            echo ""
            echo "Environment variables:"
            echo "  COMPOSE_FILE       Docker compose file (default: docker-compose.prod.yml)"
            echo "  DB_SERVICE         Compose service name (default: db-postgres)"
            echo "  BACKUP_DIR         Where to store dumps (default: <project>/backups/)"
            echo "  BACKUP_RETAIN_DAYS Auto-delete after N days (default: 30)"
            echo "  RCLONE_REMOTE      rclone remote path for --sync (e.g. nextcloud:backups/surfpulse)"
            exit 0
            ;;
        *)
            echo "Unknown option: $1 (try --help)"
            exit 1
            ;;
    esac
done

if [[ "$DIRECT" == true ]]; then
    do_backup_direct "${PG_EXTRA_ARGS[@]}"
else
    do_backup_docker "${PG_EXTRA_ARGS[@]}"
fi

if [[ "$SYNC" == true ]]; then
    do_sync
fi
