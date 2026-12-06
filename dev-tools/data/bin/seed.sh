#!/usr/bin/env bash
# seed.sh: create a project's database on the shared Postgres (idempotent) and give the project its password file.
#   seed.sh [<db>] [--quiet]
# <db> defaults to AIDEV_PGDATABASE of the wired repository you are in. The database starts with pgvector, pgcrypto and uuid-ossp
# (copied from template1). From a wired repository it also writes <notes>/local-dev/env/database.env (PGPASSWORD, mode 600, class A) which the
# compose override passes to the application. Nothing secret is printed.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
source "$CORE_LIB/state-dir.sh"

db=""; quiet=false
for a in "$@"; do
  case "$a" in --quiet) quiet=true ;; -h|--help) sed -n '2,7p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;; -*) die "unknown option: $a" ;; *) db="$a" ;; esac
done
say() { [[ "$quiet" == true ]] || info "$*"; }

state=""
if root="$(resolve_project_root 2>/dev/null)"; then
  state="$(resolve_state_dir "$root")"
  [[ -f "$state/project.env" ]] && load_project_env "$state/project.env"
fi
db="${db:-${AIDEV_PGDATABASE:-}}"
[[ -n "$db" ]] || die "no database name: pass one, or run from a wired repository (install.sh sets AIDEV_PGDATABASE)"
valid_db "$db" || die "invalid database name '$db' (lower case letters, digits and underscores; must start with a letter)"
docker_ok
pg_healthy || die "the data stack is not running. Start it: ai-dev/dev-tools/data/bin/up.sh"

if [[ "$(psql_admin -tAc "SELECT 1 FROM pg_database WHERE datname='$db'")" == 1 ]]; then say "database '$db' already exists"
else psql_admin -c "CREATE DATABASE \"$db\"" >/dev/null; say "created database '$db'"; fi

if [[ -n "$state" && -d "$state" ]]; then
  [[ -s "$DATA_ENV" ]] || die "env/data.env is missing: run up.sh first"
  pw="$(sed -n 's/^POSTGRES_PASSWORD=//p' "$DATA_ENV" | head -n1)"
  mkdir -p "$state/env"
  ( umask 077; printf 'PGPASSWORD=%s\n' "$pw" > "$state/env/database.env.tmp" ) && mv "$state/env/database.env.tmp" "$state/env/database.env"
  chmod 600 "$state/env/database.env"; unset pw
  say "wrote the project's env/database.env (class A: not printed)"
fi
