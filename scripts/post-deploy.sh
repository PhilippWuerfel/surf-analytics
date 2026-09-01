#!/bin/bash

# Post-Deploy Stage - Application setup
# Usage: post-deploy.sh <tag_name>
# Runs as: github-actions user (uses docker exec)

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

# Verify container is running
if ! docker compose -f "$COMPOSE_FILE" ps surfhub | grep -q "healthy\|running"; then
    log "ERROR: Surfhub container is not running"
    exit 1
fi

# Run database migrations
log "Running database migrations..."
if docker compose -f "$COMPOSE_FILE" exec -T surfhub uv run --no-sync python manage.py migrate; then
    log "Database migrations completed successfully"
else
    log "WARN: Database migrations failed, but continuing..."
fi

# Collect static files
log "Collecting static files..."
if docker compose -f "$COMPOSE_FILE" exec -T surfhub uv run --no-sync python manage.py collectstatic --noinput; then
    log "Static files collected successfully"
else
    log "WARN: Static file collection failed, but continuing..."
fi

# Set up periodic tasks
log "Setting up periodic tasks..."
if docker compose -f "$COMPOSE_FILE" exec -T surfhub uv run --no-sync python manage.py setup_periodic_tasks; then
    log "Periodic tasks configured successfully"
else
    log "WARN: Periodic tasks setup failed, but continuing..."
fi

# Final health check
log "Performing final application health check..."
if docker compose -f "$COMPOSE_FILE" exec -T surfhub curl -f -s http://localhost:8000/health/ >/dev/null 2>&1; then
    log "Final health check passed - application is healthy"
else
    log "ERROR: Final health check failed - application not responding properly"
    exit 1
fi

# Security checklist
log "Running Django production security checklist..."
if docker compose -f "$COMPOSE_FILE" exec -T surfhub uv run --no-sync python manage.py check --deploy; then
    log "Security checklist passed"
else
    log "WARN: Security checklist has warnings - check logs"
fi

# Show recent application logs
log "Recent application logs:"
docker compose -f "$COMPOSE_FILE" logs --tail=10 surfhub

log "Post-deploy setup completed successfully"
log "Deployment of $TAG_NAME is complete and healthy"

exit 0
