#!/usr/bin/env bash
# lib.sh: shared by the data stack scripts (source, don't run). Loads the toolkit config and names the pieces of the stack.
set -euo pipefail
DATA_BIN="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
DATA_DIR="$(cd "$DATA_BIN/.." && pwd -P)"
CORE_LIB="$DATA_DIR/../core/bin/lib"
# shellcheck disable=SC1091
source "$CORE_LIB/config.sh"
source "$CORE_LIB/project-root.sh"
source "$CORE_LIB/network.sh"

export AIDEV_PREFIX AIDEV_NETWORK AIDEV_SUBNET AIDEV_POSTGRES_IMAGE AIDEV_POSTGRES_PORT AIDEV_REDIS_PORT AIDEV_DYNAMODB_PORT
DATA_PROJECT="${AIDEV_PREFIX}-data"
PG_CONTAINER="${AIDEV_PREFIX}-postgres"
# The data stack's password file is machine state: a project runtime copy reads and writes the toolkit's
# copy when the toolkit is still on this machine, so every project shares one database password.
DATA_ENV="$DATA_DIR/env/data.env"
if [[ -n "${AIDEV_TOOLKIT_HOME:-}" && -f "$AIDEV_TOOLKIT_HOME/dev-tools/data/env/data.env" ]]; then
  DATA_ENV="$AIDEV_TOOLKIT_HOME/dev-tools/data/env/data.env"
fi
export AIDEV_DATA_ENV="$DATA_ENV"

die() { echo "[data] ERROR: $*" >&2; exit 1; }
info() { echo "[data] $*" >&2; }

compose_data() { docker compose -p "$DATA_PROJECT" -f "$DATA_DIR/docker-compose.data.yml" "$@"; }

docker_ok() { docker info >/dev/null 2>&1 || die "Docker daemon not reachable"; }

pg_running() { [[ "$(docker inspect -f '{{.State.Running}}' "$PG_CONTAINER" 2>/dev/null || true)" == true ]]; }
pg_healthy() { [[ "$(docker inspect -f '{{.State.Health.Status}}' "$PG_CONTAINER" 2>/dev/null || true)" == healthy ]]; }

# valid_db <name> — lower case letters, digits and underscores, starting with a letter, at most 63 characters.
valid_db() { [[ "$1" =~ ^[a-z][a-z0-9_]{0,62}$ ]]; }

# psql_admin <args...> — psql as the superuser inside the container. The container's local socket needs no password.
psql_admin() { docker exec -i "$PG_CONTAINER" psql -U postgres -v ON_ERROR_STOP=1 "$@"; }
