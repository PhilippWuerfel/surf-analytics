#!/usr/bin/env bash
# Run outside the VPS. No redirects or TLS bypass.
set -euo pipefail
[[ $# == 1 && $1 =~ ^https://[a-zA-Z0-9.-]+/health/$ ]] || exit 1
status=$(curl --silent --show-error --output /dev/null --write-out '%{http_code}' \
    --proto '=https' --tlsv1.2 --connect-timeout 10 --max-time 30 "$1")
[[ $status == 200 ]] || { echo "Public health returned HTTP $status" >&2; exit 1; }
