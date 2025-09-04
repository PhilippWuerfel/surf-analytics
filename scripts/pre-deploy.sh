#!/bin/bash

# Pre-Deploy Stage - Git operations and validation
# Usage: pre-deploy.sh <tag_name>
# Runs as: github-actions user (no sudo required)

set -euo pipefail

# Configuration
DEPLOY_DIR="/opt/git/surf-analytics"
COMPOSE_FILE="docker-compose.prod.yml"

# Logging function
log() {
    echo "$(date '+%Y-%m-%d %H:%M:%S') [PRE-DEPLOY] $*"
}

# Validate input
if [ $# -ne 1 ]; then
    log "ERROR: Usage: $0 <tag_name>"
    exit 1
fi

TAG_NAME="$1"

# Validate tag format
if [[ ! "$TAG_NAME" =~ ^v[0-9]+\.[0-9]+\.[0-9]+(-[a-zA-Z0-9]+)?$ ]]; then
    log "ERROR: Invalid tag format: $TAG_NAME. Expected: v1.0.0"
    exit 1
fi

log "Starting pre-deploy for tag: $TAG_NAME"

# Change to deployment directory
if [ ! -d "$DEPLOY_DIR" ]; then
    log "ERROR: Deployment directory not found: $DEPLOY_DIR"
    exit 1
fi

cd "$DEPLOY_DIR"

# Validate git repository
if [ ! -d ".git" ]; then
    log "ERROR: Not a git repository: $DEPLOY_DIR"
    exit 1
fi

# Store current commit for reference
CURRENT_COMMIT=$(git rev-parse HEAD 2>/dev/null || echo "unknown")
log "Current commit: $CURRENT_COMMIT"

# Fetch latest changes
log "Fetching latest changes from repository..."
if ! git fetch --tags origin; then
    log "ERROR: Failed to fetch from git repository"
    exit 1
fi

# Verify tag exists
if ! git rev-parse "$TAG_NAME" >/dev/null 2>&1; then
    log "ERROR: Tag $TAG_NAME does not exist in repository"
    exit 1
fi

# Checkout the specified tag
log "Checking out tag: $TAG_NAME"
if ! git checkout "$TAG_NAME"; then
    log "ERROR: Failed to checkout tag: $TAG_NAME"
    exit 1
fi

# Validate required files exist
log "Validating deployment files..."

if [ ! -f "$COMPOSE_FILE" ]; then
    log "ERROR: Docker compose file not found: $COMPOSE_FILE"
    exit 1
fi

if [ ! -f "services/surfhub/Dockerfile" ]; then
    log "ERROR: Dockerfile not found: services/surfhub/Dockerfile"
    exit 1
fi

# Create logs directory if it doesn't exist
mkdir -p /tmp/surf-analytics-deploy-logs

log "Pre-deploy validation completed successfully"
log "Ready for production deployment stage"
exit 0
