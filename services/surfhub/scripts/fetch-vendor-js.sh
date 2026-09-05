#!/usr/bin/env bash
# Download vendored JS/CSS dependencies for self-hosting.
# Called by Dockerfile (prod build) and `make vendor` (local dev).
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENDOR_DIR="${1:-theme/static_src/vendor}"
CURL_ARGS=(--fail --location --retry 3 --retry-all-errors --silent --show-error)

mkdir -p "$VENDOR_DIR"/{alpine,htmx,leaflet/images,plotly}

echo "Downloading Alpine.js 3.14.9..."
curl "${CURL_ARGS[@]}" "https://unpkg.com/alpinejs@3.14.9/dist/cdn.min.js" -o "$VENDOR_DIR/alpine/alpine.min.js"

echo "Downloading HTMX 1.9.10..."
curl "${CURL_ARGS[@]}" "https://unpkg.com/htmx.org@1.9.10/dist/htmx.min.js" -o "$VENDOR_DIR/htmx/htmx.min.js"

echo "Downloading Leaflet 1.9.4..."
curl "${CURL_ARGS[@]}" "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js" -o "$VENDOR_DIR/leaflet/leaflet.js"
curl "${CURL_ARGS[@]}" "https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" -o "$VENDOR_DIR/leaflet/leaflet.css"
for img in marker-icon.png marker-icon-2x.png marker-shadow.png layers.png layers-2x.png; do
  curl "${CURL_ARGS[@]}" "https://unpkg.com/leaflet@1.9.4/dist/images/$img" -o "$VENDOR_DIR/leaflet/images/$img"
done

echo "Downloading Plotly 2.35.2..."
curl "${CURL_ARGS[@]}" "https://cdn.plot.ly/plotly-2.35.2.min.js" -o "$VENDOR_DIR/plotly/plotly.min.js"

if command -v sha256sum >/dev/null; then
  (cd "$VENDOR_DIR" && sha256sum --check "$SCRIPT_DIR/vendor.sha256")
elif command -v shasum >/dev/null; then
  (cd "$VENDOR_DIR" && shasum --algorithm 256 --check "$SCRIPT_DIR/vendor.sha256")
else
  echo "ERROR: sha256sum or shasum is required to verify vendor assets" >&2
  exit 1
fi

echo "Vendor JS/CSS downloaded to $VENDOR_DIR"
