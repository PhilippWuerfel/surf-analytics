#!/usr/bin/env bash
# CI transport. Host keys must come from an independently verified source.
set -euo pipefail
[[ $# == 3 ]] || exit 1
[[ $1 =~ ^v[0-9]+\.[0-9]+\.[0-9]+(-[a-zA-Z0-9]+([.-][a-zA-Z0-9]+)*)?$ ]] || exit 1
[[ $2 =~ ^[0-9a-f]{40}$ && $3 =~ ^[0-9a-f]{40}$ ]] || exit 1
: "${VPS_SSH_KEY:?}" "${VPS_KNOWN_HOSTS:?}" "${VPS_HOST:?}" "${VPS_USER:?}"
[[ $VPS_HOST =~ ^[a-zA-Z0-9.-]+$ && $VPS_USER =~ ^[a-zA-Z0-9_-]+$ ]] || exit 1
[[ ${VPS_PORT:=22} =~ ^[0-9]+$ ]] || exit 1
SSH_DIR=$(mktemp -d)
trap 'rm -rf "$SSH_DIR"' EXIT
chmod 700 "$SSH_DIR"
printf '%s\n' "$VPS_SSH_KEY" > "$SSH_DIR/key"
printf '%s\n' "$VPS_KNOWN_HOSTS" > "$SSH_DIR/known_hosts"
chmod 600 "$SSH_DIR/"*
ssh -F /dev/null -i "$SSH_DIR/key" -p "$VPS_PORT" \
    -o BatchMode=yes -o IdentitiesOnly=yes -o StrictHostKeyChecking=yes \
    -o UserKnownHostsFile="$SSH_DIR/known_hosts" -o GlobalKnownHostsFile=/dev/null \
    -o ConnectTimeout=15 -o ServerAliveInterval=15 -o ServerAliveCountMax=3 \
    "$VPS_USER@$VPS_HOST" \
    "sudo -n /opt/deployment-scripts/deploy-production.sh '$1' '$2' '$3'"
