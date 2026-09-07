#!/usr/bin/env bash
# Called as github-actions by the locked, protected deployment entry point.
set -euo pipefail
cd /opt/git/surf-analytics
SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
[[ $# == 3 ]] || { echo 'Usage: pre-deploy.sh <tag> <tested-sha> <tag-object>' >&2; exit 1; }
[[ -z $(git status --porcelain) ]] || { echo 'Deployment checkout is dirty' >&2; exit 1; }
bash "$SCRIPT_DIR/verify-release.sh" "$@"
git checkout --detach "$2"
[[ $(git rev-parse HEAD) == "$2" && -z $(git status --porcelain) ]]
test -f docker-compose.prod.yml
test -f services/surfhub/Dockerfile
