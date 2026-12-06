#!/usr/bin/env bash
# reset.sh: drop and recreate ONE project's database (destructive).
#   reset.sh <db> --yes
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
db=""; yes=false
for a in "$@"; do case "$a" in --yes) yes=true ;; -*) die "unknown option: $a" ;; *) db="$a" ;; esac; done
[[ -n "$db" ]] || die "usage: reset.sh <db> --yes"
valid_db "$db" || die "invalid database name '$db'"
[[ "$yes" == true ]] || die "reset.sh deletes ALL data of database '$db': re-run with --yes"
docker_ok; pg_healthy || die "the data stack is not running"
psql_admin -c "DROP DATABASE IF EXISTS \"$db\" WITH (FORCE)" >/dev/null
psql_admin -c "CREATE DATABASE \"$db\"" >/dev/null
info "database '$db' dropped and recreated (empty)"
