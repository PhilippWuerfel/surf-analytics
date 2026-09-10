#!/bin/bash

# Post-Deploy Stage - Application setup
# Usage: post-deploy.sh <tag_name>
# Runs as: root via limited sudo from the github-actions user

set -euo pipefail

# Configuration
DEPLOY_DIR="/opt/git/surf-analytics"
COMPOSE_FILE="docker-compose.prod.yml"
LOG_FILE="/tmp/surf-analytics-deploy-logs/post-deploy.log"

# Logging function
log() {
    local message="$(date '+%Y-%m-%d %H:%M:%S') [POST-DEPLOY] $*"
    echo "$message"
    echo "$message" >> "$LOG_FILE"
}

# Validate input
if [ $# -ne 1 ]; then
    log "ERROR: Usage: $0 <tag_name>"
    exit 1
fi

TAG_NAME="$1"

# Create logs directory if it doesn't exist
mkdir -p /tmp/surf-analytics-deploy-logs

log "Starting post-deploy setup for tag: $TAG_NAME"

# Change to deployment directory
cd "$DEPLOY_DIR" || {
    log "ERROR: Failed to change to deployment directory: $DEPLOY_DIR"
    exit 1
}

# Verify container is running and healthy
CONTAINER_ID=$(docker compose -f "$COMPOSE_FILE" ps -q surfhub)
if [ -z "$CONTAINER_ID" ] || [ "$(docker inspect --format '{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{end}}' "$CONTAINER_ID")" != "running healthy" ]; then
    log "ERROR: Surfhub container is not running and healthy"
    exit 1
fi

# Validate the worker-only read-only FES mount before any post-deploy DB writes.
log "Checking FES2022b extraction and tide prediction in celery-worker..."
docker compose -f "$COMPOSE_FILE" exec -T celery-worker uv run --no-sync python manage.py check_tide_model
log "FES2022b validation passed"

# Run database migrations
log "Running database migrations..."
docker compose -f "$COMPOSE_FILE" exec -T surfhub uv run --no-sync python manage.py migrate
log "Database migrations completed successfully"

# Set up periodic tasks
log "Setting up periodic tasks..."
docker compose -f "$COMPOSE_FILE" exec -T surfhub uv run --no-sync python manage.py setup_periodic_tasks
log "Periodic tasks configured successfully"

# Final health check
log "Performing final application health check..."
if HTTP_STATUS=$(docker compose -f "$COMPOSE_FILE" exec -T surfhub curl -fsS -o /dev/null -w '%{http_code}' -H 'X-Forwarded-Proto: https' http://localhost:8000/health/) && [ "$HTTP_STATUS" = "200" ]; then
    log "Final health check passed - application is healthy"
else
    log "ERROR: Final health check failed - application not responding properly"
    exit 1
fi

# Security checklist
log "Running Django production security checklist..."
docker compose -f "$COMPOSE_FILE" exec -T surfhub uv run --no-sync python manage.py check --deploy --fail-level WARNING
log "Security checklist passed"

# Show recent application logs
log "Recent application logs:"
docker compose -f "$COMPOSE_FILE" logs --tail=10 surfhub

log "Post-deploy setup completed successfully"
log "Deployment of $TAG_NAME is complete and healthy"

exit 0
