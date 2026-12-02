#!/bin/sh
# Give this worktree its own running app: copy the dev secrets from the primary
# checkout, write the worktree's Compose .env (free host ports and the primary
# checkout's read-only FES2022b directory), install the host dependencies and
# build the assets, start the services, optionally restore a dump from the
# primary checkout's data/db, and migrate. Refuses the primary checkout, which
# uses make setup, up, and migrate.
#
# Usage: scripts/worktree-setup.sh [--restore DUMP]
#   DUMP is a file name in the primary checkout's data/db. It is restored only
#   into a new, empty database; run the teardown first to restore again.
set -eu
cd "$(git rev-parse --show-toplevel)"
common=$(git rev-parse --path-format=absolute --git-common-dir)
if [ "$(git rev-parse --absolute-git-dir)" = "$common" ]; then
    echo "worktree-setup: this is the primary checkout; use make setup, make up, and make migrate." >&2
    exit 1
fi
primary=$(dirname "$common")

usage() {
    echo "usage: scripts/worktree-setup.sh [--restore DUMP]" >&2
    exit 2
}
dump=
case "${1:-}" in
    "") [ $# -eq 0 ] || usage ;;
    --restore)
        [ $# -eq 2 ] || usage
        dump="$primary/data/db/$2"
        [ -f "$dump" ] || { echo "worktree-setup: no dump $dump" >&2; exit 1; }
        ;;
    *) usage ;;
esac

[ -f .envs/.secrets.dev ] || cp "$primary/.envs/.secrets.dev" .envs/.secrets.dev

if [ ! -f .env ]; then
    free_port() {
        python3 -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])'
    }
    fes="$primary/data/ocean/fes2022b/ocean_tide_extrapolated"
    {
        echo "WEB_PORT=$(free_port)"
        echo "POSTGRES_HOST_PORT=$(free_port)"
        echo "FLOWER_PORT=$(free_port)"
        if [ -d "$fes" ]; then
            echo "FES2022B_DIR=$fes"
        else
            echo "worktree-setup: $fes is missing; tide extraction will find no FES2022b files." >&2
        fi
    } > .env
fi

make install assets

if [ -n "$dump" ]; then
    docker compose up -d --wait db-postgres
    gunzip -c "$dump" | docker compose exec -T db-postgres \
        sh -c 'psql -q -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' >/dev/null
fi
docker compose up --build -d --wait
docker compose exec -T surfhub uv run python manage.py migrate

web=$(docker compose port surfhub 8000)
flower=$(docker compose port flower 5555)
echo "App: http://localhost:${web##*:}  Flower: http://localhost:${flower##*:}"
