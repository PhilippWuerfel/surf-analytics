#!/usr/bin/env bash
# Root-owned entry point: host lock covers checkout through final checks.
set -euo pipefail
[[ $# == 3 ]] || { echo 'Usage: deploy-production.sh <tag> <tested-sha> <tag-object>' >&2; exit 1; }
SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
exec 9>/run/lock/surf-analytics-deploy.lock
flock -n 9 || { echo 'Another deployment holds the host lock' >&2; exit 1; }
runuser -u github-actions -- "$SCRIPT_DIR/pre-deploy.sh" "$@"
cd /opt/git/surf-analytics
# Refuse a mixed installation, including old protected scripts on a new tag.
for script in deploy-production.sh pre-deploy.sh post-deploy.sh verify-release.sh; do
    cmp -- "$SCRIPT_DIR/$script" "scripts/$script"
done
COMPOSE=(docker compose -f docker-compose.prod.yml)
# Build while the previous release still runs; start no new consumers yet.
"${COMPOSE[@]}" build
# Stop ingress and every DB/queue consumer; leave data volumes intact.
"${COMPOSE[@]}" stop nginx surfhub celery-worker celery-beat flower
"${COMPOSE[@]}" up -d --no-deps --wait --wait-timeout 120 db-postgres redis
"${COMPOSE[@]}" run --rm --no-deps surfhub uv run --no-sync python manage.py migrate --noinput
"${COMPOSE[@]}" run --rm --no-deps surfhub uv run --no-sync python manage.py migrate --check
"${COMPOSE[@]}" run --rm --no-deps surfhub uv run --no-sync python manage.py setup_periodic_tasks
"${COMPOSE[@]}" run --rm --no-deps surfhub uv run --no-sync python manage.py check --deploy --fail-level WARNING
# Any required failure above exits before this exposure boundary.
"${COMPOSE[@]}" up -d --no-build --wait --wait-timeout 180 \
    surfhub celery-worker celery-beat flower nginx
bash "$SCRIPT_DIR/post-deploy.sh"
printf 'Deployment verified: %s %s (tag object %s)\n' "$1" "$2" "$3"
