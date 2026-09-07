#!/usr/bin/env bash
# Validate freshly fetched remote refs, never cached local tag/main refs.
set -euo pipefail
[[ $# == 2 || $# == 3 ]] || { echo 'Usage: verify-release.sh <tag> <sha> [tag-object]' >&2; exit 1; }
TAG=$1
SHA=$2
[[ $TAG =~ ^v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(-[a-zA-Z0-9]+([.-][a-zA-Z0-9]+)*)?$ ]] || exit 1
[[ $SHA =~ ^[0-9a-f]{40}$ ]] || exit 1
if [[ $# == 3 ]]; then
    [[ $3 =~ ^[0-9a-f]{40}$ ]] || exit 1
fi
git fetch --no-tags origin \
    "+refs/heads/main:refs/surf-release/main" \
    "+refs/tags/$TAG:refs/surf-release/tag"
OBJECT=$(git rev-parse refs/surf-release/tag)
[[ $(git rev-parse 'refs/surf-release/tag^{commit}') == "$SHA" ]] || {
    echo 'Remote tag does not resolve to the tested SHA' >&2; exit 1;
}
if [[ $# == 3 && $OBJECT != "$3" ]]; then
    echo 'Remote tag object changed since validation' >&2; exit 1
fi
git merge-base --is-ancestor "$SHA" refs/surf-release/main || {
    echo 'Release is not an ancestor of current remote main' >&2; exit 1;
}
printf '%s\n' "$OBJECT"
