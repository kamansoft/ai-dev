#!/usr/bin/env bash
# connect.sh: open psql inside the Postgres container.
#   connect.sh [<db>] [psql options...]     e.g.  connect.sh myapp -c 'select count(*) from users'
# <db> defaults to AIDEV_PGDATABASE of the wired repository you are in, else `postgres`. Uses the container's local socket: no password.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
source "$CORE_LIB/state-dir.sh"
db=""
if [[ $# -gt 0 && "$1" != -* ]]; then db="$1"; shift; fi
if [[ -z "$db" ]] && root="$(resolve_project_root 2>/dev/null)"; then
  state="$(resolve_state_dir "$root")"; [[ -f "$state/project.env" ]] && load_project_env "$state/project.env"; db="${AIDEV_PGDATABASE:-}"
fi
db="${db:-postgres}"
valid_db "$db" || die "invalid database name '$db'"
docker_ok; pg_running || die "the data stack is not running. Start it: ai-dev/dev-tools/data/bin/up.sh"
flags=(-i); [[ -t 0 && -t 1 ]] && flags+=(-t)
exec docker exec "${flags[@]}" "$PG_CONTAINER" psql -U postgres -d "$db" "$@"
