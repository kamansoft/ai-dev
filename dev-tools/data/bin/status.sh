#!/usr/bin/env bash
# status.sh: state of the shared data stack, and the databases on it.
#   status.sh [--json]
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
json=false; [[ "${1:-}" == --json ]] && json=true
$json && ! command -v jq >/dev/null 2>&1 && die "--json needs jq"
docker_ok

state_of() { local s; s="$(docker inspect -f '{{.State.Status}}' "$1" 2>/dev/null)" && echo "$s" || echo absent; }
dbs() {
  pg_healthy || return 0
  psql_admin -tAF'|' -c "SELECT d.datname, pg_database_size(d.datname) FROM pg_database d WHERE NOT d.datistemplate AND d.datname <> 'postgres' ORDER BY 1" 2>/dev/null || true
}

pg="$(state_of "$PG_CONTAINER")"; rd="$(state_of "${AIDEV_PREFIX}-redis")"; dy="$(state_of "${AIDEV_PREFIX}-dynamodb")"
health="$(docker inspect -f '{{if .State.Health}}{{.State.Health.Status}}{{end}}' "$PG_CONTAINER" 2>/dev/null || true)"
net=false; network_exists && net=true
vec=false; pg_healthy && [[ "$(psql_admin -tAc "SELECT count(*) FROM pg_extension WHERE extname='vector'" -d template1 2>/dev/null || echo 0)" == 1 ]] && vec=true

if $json; then
  dbj="$(dbs | jq -R 'split("|") | {name:.[0], bytes:(.[1]|tonumber)}' | jq -sc .)"
  jq -n --arg net "$AIDEV_NETWORK" --argjson netup "$net" --arg pg "$pg" --arg health "${health:-none}" --arg rd "$rd" --arg dy "$dy" \
        --argjson vec "$vec" --argjson dbs "${dbj:-[]}" --arg host "$PG_CONTAINER" --arg port "$AIDEV_POSTGRES_PORT" \
    '{network:{name:$net,exists:$netup}, postgres:{container:$host,state:$pg,health:$health,hostPort:($port|tonumber),pgvector:$vec}, redis:$rd, dynamodb:$dy, databases:$dbs}'
  exit 0
fi
echo "ai-dev data stack"
echo "  network    : $AIDEV_NETWORK $($net && echo exists || echo 'NOT created (up.sh creates it)')"
echo "  postgres   : $PG_CONTAINER is $pg${health:+ ($health)}, host 127.0.0.1:$AIDEV_POSTGRES_PORT, pgvector: $vec"
echo "  redis      : ${AIDEV_PREFIX}-redis is $rd"
echo "  dynamodb   : ${AIDEV_PREFIX}-dynamodb is $dy"
echo "  databases  :"
list="$(dbs)"; if [[ -z "$list" ]]; then echo "    (none)"; else while IFS='|' read -r n b; do printf '    %s  (%s MB)\n' "$n" "$((b / 1024 / 1024))"; done <<<"$list"; fi
