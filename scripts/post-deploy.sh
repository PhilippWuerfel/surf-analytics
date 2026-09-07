#!/usr/bin/env bash
# Verification only; setup/migrations belong before application startup.
set -euo pipefail
cd /opt/git/surf-analytics
COMPOSE=(docker compose -f docker-compose.prod.yml)
check_required_services() {
    for service in db-postgres redis surfhub nginx celery-worker celery-beat flower; do
        id=$("${COMPOSE[@]}" ps --all --quiet "$service")
        [[ -n $id && $id != *$'\n'* ]] || { echo "Missing/duplicate service: $service" >&2; exit 1; }
        state=$(docker inspect --format '{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' "$id")
        case "$service" in
            db-postgres|redis|surfhub|nginx) expected='running healthy' ;;
            *) expected='running none' ;;
        esac
        [[ $state == "$expected" ]] || { echo "Invalid state for $service: $state" >&2; exit 1; }
    done
}
check_required_services
# A running process may still be connecting to Redis/loading tasks.
worker_ready=false
for attempt in {1..12}; do
    if "${COMPOSE[@]}" exec -T celery-worker sh -c \
        'uv run --no-sync celery -A surfhub inspect ping --destination "celery@$HOSTNAME" --timeout 5'; then
        worker_ready=true
        break
    fi
    sleep 5
done
$worker_ready || { echo 'Required worker did not become ready' >&2; exit 1; }
check_required_services
status=$("${COMPOSE[@]}" exec -T surfhub curl --silent --show-error --max-time 15 \
    --output /dev/null --write-out '%{http_code}' --header 'X-Forwarded-Proto: https' \
    http://localhost:8000/health/)
[[ $status == 200 ]] || { echo "Internal health returned HTTP $status" >&2; exit 1; }
