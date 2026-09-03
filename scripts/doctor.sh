#!/usr/bin/env bash
set -u

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENDOR_DIR="$PROJECT_ROOT/services/surfhub/theme/static_src/vendor"
CHECKSUM_FILE="$PROJECT_ROOT/services/surfhub/scripts/vendor.sha256"
CSS_FILE="$PROJECT_ROOT/services/surfhub/theme/static/css/dist/styles.css"
TIDE_DIR="$PROJECT_ROOT/data/ocean/fes2022b/ocean_tide_extrapolated"

errors=0
warnings=0

pass() { printf 'PASS  %s\n' "$1"; }
fail() {
    printf 'FAIL  %s\n' "$1"
    errors=$((errors + 1))
}
warn() {
    printf 'WARN  %s\n' "$1"
    warnings=$((warnings + 1))
}
service_is_running() {
    local target="$1"
    local running

    while IFS= read -r running; do
        [[ "$running" == "$target" ]] && return 0
    done <<< "$running_services"
    return 1
}

cd "$PROJECT_ROOT" || exit 1

for command in docker uv node npm curl; do
    if command -v "$command" >/dev/null 2>&1; then
        pass "$command is available"
    else
        fail "$command is not available"
    fi
done

if command -v docker >/dev/null 2>&1; then
    if docker info >/dev/null 2>&1; then
        pass "Docker daemon is accessible"
    else
        fail "Docker daemon is unavailable or the current user lacks socket access"
    fi

    if docker compose version >/dev/null 2>&1; then
        pass "Docker Compose is available"
    else
        fail "Docker Compose is not available"
    fi
fi

for file in .envs/.app.dev .envs/.postgres.dev .envs/.secrets.dev; do
    if [[ -f "$file" ]]; then
        pass "$file exists"
    else
        fail "$file is missing (run make setup)"
    fi
done

if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
    if docker compose config --quiet >/dev/null 2>&1; then
        pass "Docker Compose configuration is valid"
    else
        fail "Docker Compose configuration is invalid"
    fi
fi

if [[ -d "$VENDOR_DIR" && -f "$CHECKSUM_FILE" ]]; then
    if command -v sha256sum >/dev/null 2>&1; then
        if (cd "$VENDOR_DIR" && sha256sum --check "$CHECKSUM_FILE" >/dev/null 2>&1); then
            pass "Vendored frontend assets match checksums"
        else
            fail "Vendored frontend assets are missing or invalid (run make assets)"
        fi
    elif command -v shasum >/dev/null 2>&1; then
        if (cd "$VENDOR_DIR" && shasum --algorithm 256 --check "$CHECKSUM_FILE" >/dev/null 2>&1); then
            pass "Vendored frontend assets match checksums"
        else
            fail "Vendored frontend assets are missing or invalid (run make assets)"
        fi
    else
        fail "sha256sum or shasum is required to verify frontend assets"
    fi
else
    fail "Vendored frontend assets are missing (run make assets)"
fi

if [[ -f "$CSS_FILE" ]]; then
    pass "Compiled CSS exists"
else
    fail "Compiled CSS is missing (run make assets)"
fi

shopt -s nullglob
tide_files=("$TIDE_DIR"/*.nc)
shopt -u nullglob
if (( ${#tide_files[@]} > 0 )); then
    pass "Optional FES2022b tide data is available (${#tide_files[@]} files)"
else
    warn "Optional FES2022b tide data is absent; tide extraction will be unavailable"
fi

if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
    running_services="$(docker compose ps --services --status running 2>/dev/null || true)"
    if [[ -n "$running_services" ]]; then
        for service in db-postgres redis surfhub celery-worker celery-beat flower; do
            if service_is_running "$service"; then
                pass "$service is running"
            else
                warn "$service is not running"
            fi
        done

        if service_is_running surfhub; then
            if curl --fail --silent http://localhost:8000/health/ >/dev/null 2>&1; then
                pass "Running application health check passed"
            else
                fail "The surfhub container is running but /health/ is unavailable"
            fi
        fi
    else
        warn "Project services are not running (run make up)"
    fi
fi

printf '\nDoctor completed with %d error(s) and %d warning(s).\n' "$errors" "$warnings"
(( errors == 0 ))
