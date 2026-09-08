#!/bin/bash

# Production Deploy Stage - Docker operations only
# Usage: deploy-production.sh <tag_name>
# Runs as: root via limited sudo from the github-actions user

set -euo pipefail

# Configuration
DEPLOY_DIR="/opt/git/surf-analytics"
COMPOSE_FILE="docker-compose.prod.yml"
LOG_FILE="/tmp/surf-analytics-deploy-logs/deploy.log"
MAX_HEALTH_CHECKS=12
HEALTH_CHECK_INTERVAL=10

# Logging function
log() {
    local message="$(date '+%Y-%m-%d %H:%M:%S') [DEPLOY] $*"
    echo "$message"
    echo "$message" >> "$LOG_FILE"
}

# Validate input
if [ $# -ne 1 ]; then
    log "ERROR: Usage: $0 <tag_name>"
    exit 1
fi

TAG_NAME="$1"


# Change to deployment directory
cd "$DEPLOY_DIR" || {
    log "ERROR: Failed to change to deployment directory: $DEPLOY_DIR"
    exit 1
}

# Create logs directory if it doesn't exist
mkdir -p /tmp/surf-analytics-deploy-logs

log "Starting production deployment for tag: $TAG_NAME"
START_TIME=$(date +%s)

# Stop current services gracefully
log "Stopping current services..."
if ! timeout 60 docker compose -f "$COMPOSE_FILE" down --timeout 30; then
    log "WARN: Graceful shutdown failed, forcing stop..."
    docker compose -f "$COMPOSE_FILE" kill || true
    docker compose -f "$COMPOSE_FILE" down || true
fi

# Build and start services
log "Building and starting production services..."
if ! docker compose -f "$COMPOSE_FILE" up -d --build; then
    log "ERROR: Failed to start services"
    exit 1
fi

# Wait for services to initialize
log "Waiting for services to initialize..."
sleep 15

# Health checks with retry logic
log "Performing health checks..."
HEALTH_OK=false

for i in $(seq 1 $MAX_HEALTH_CHECKS); do
    # Check if container is running and healthy
    CONTAINER_ID=$(docker compose -f "$COMPOSE_FILE" ps -q surfhub)
    if [ -n "$CONTAINER_ID" ] && [ "$(docker inspect --format '{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{end}}' "$CONTAINER_ID")" = "running healthy" ]; then
        log "Health check passed on attempt $i (container is running and healthy)"
        HEALTH_OK=true
        break
    fi

    log "Health check attempt $i/$MAX_HEALTH_CHECKS: container not ready, retrying..."
    sleep $HEALTH_CHECK_INTERVAL
done

if [ "$HEALTH_OK" = "false" ]; then
    log "ERROR: All health checks failed"

    # Show recent logs for debugging
    log "Recent container logs:"
    docker compose -f "$COMPOSE_FILE" logs --tail=20 surfhub || true

    exit 1
fi

# Calculate deployment time
END_TIME=$(date +%s)
DURATION=$((END_TIME - START_TIME))

log "Production deployment completed successfully"
log "Duration: ${DURATION} seconds"
log "Services are healthy and running"

# Show final service status
docker compose -f "$COMPOSE_FILE" ps

exit 0
