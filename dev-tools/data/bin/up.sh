#!/usr/bin/env bash
# up.sh: start the shared data stack (idempotent).
#   up.sh [--with redis,dynamodb]
# Creates the shared network when missing, generates the Postgres password on the first start (env/data.env, mode 600, never printed),
# starts Postgres with pgvector, and waits until it is healthy. Optional services are off unless asked for with --with.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

with=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --with) with="${2:?--with needs a list, for example redis,dynamodb}"; shift ;;
    -h|--help) sed -n '2,6p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) die "unknown option: $1" ;;
  esac
  shift
done
docker_ok
profiles=()
IFS=',' read -ra want <<<"$with"
for p in "${want[@]}"; do
  [[ -z "$p" ]] && continue
  case "$p" in redis|dynamodb) profiles+=(--profile "$p") ;; *) die "unknown optional service '$p' (redis, dynamodb)" ;; esac
done

ensure_network || exit 1
if [[ ! -s "$DATA_ENV" ]]; then
  ( umask 077; printf 'POSTGRES_USER=postgres\nPOSTGRES_PASSWORD=%s\n' "$(head -c 24 /dev/urandom | od -An -tx1 | tr -d ' \n')" > "$DATA_ENV" )
  chmod 600 "$DATA_ENV"
  info "generated a Postgres password in env/data.env (class A: do not open or print it)"
fi

compose_data "${profiles[@]}" up -d
info "waiting for Postgres ..."
for _ in $(seq 1 60); do pg_healthy && break; sleep 1; done
pg_healthy || die "Postgres did not become healthy. Look at: docker logs $PG_CONTAINER"

echo "[data] Postgres + pgvector : $PG_CONTAINER:5432 on $AIDEV_NETWORK, host 127.0.0.1:$AIDEV_POSTGRES_PORT"
[[ " ${profiles[*]:-} " == *" redis "* ]] && echo "[data] Redis               : ${AIDEV_PREFIX}-redis:6379, host 127.0.0.1:$AIDEV_REDIS_PORT"
[[ " ${profiles[*]:-} " == *" dynamodb "* ]] && echo "[data] DynamoDB Local      : ${AIDEV_PREFIX}-dynamodb:8000, host 127.0.0.1:$AIDEV_DYNAMODB_PORT"
echo "[data] next: from a wired repository run  seed.sh  (creates its database), then  run.sh up"
