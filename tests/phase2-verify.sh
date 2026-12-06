#!/usr/bin/env bash
# phase2-verify.sh: tests the shared data stack (Postgres + pgvector, optional Redis and DynamoDB Local) and its wiring to a project.
#   usage: tests/phase2-verify.sh
# Everything happens in a sandbox copy of the toolkit under tmp/phase2-sandbox, with a throwaway prefix (spk2p), network (spk2p-net),
# volume and fixture repository. The real toolkit, registry and notes, and any container of another toolkit, are asserted untouched.
set -uo pipefail
HOME_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
SB="$HOME_DIR/tmp/phase2-sandbox"
TK="$SB/ai-dev"
PASS=0; FAIL=0
t_ok()  { printf '  PASS  %s\n' "$*"; PASS=$((PASS+1)); }
t_bad() { printf '  FAIL  %s\n' "$*"; FAIL=$((FAIL+1)); }
expect() { local n="$1"; shift; if "$@" >/dev/null 2>&1; then t_ok "$n"; else t_bad "$n"; fi; }
refute() { local n="$1"; shift; if "$@" >/dev/null 2>&1; then t_bad "$n (should have failed)"; else t_ok "$n"; fi; }
has()   { local n="$1" pat="$2" text="$3"; if grep -Eq -- "$pat" <<<"$text"; then t_ok "$n"; else t_bad "$n (no match: $pat)"; fi; }
hasnt() { local n="$1" pat="$2" text="$3"; if grep -Eq -- "$pat" <<<"$text"; then t_bad "$n (matched: $pat)"; else t_ok "$n"; fi; }

port_free() { ! ss -ltn 2>/dev/null | grep -q ":$1 "; }
pick_ports() { local p; for p in $(seq 27100 27400); do port_free "$p" && port_free $((p+1)) && port_free $((p+2)) && port_free $((p+3)) && { echo "$p"; return 0; }; done; return 1; }
BASE="$(pick_ports)" || { echo "no free port block"; exit 1; }

export AIDEV_PREFIX=spk2p AIDEV_NETWORK=spk2p-net AIDEV_SUBNET=172.31.232.0/24
export AIDEV_POSTGRES_PORT="$BASE" AIDEV_REDIS_PORT=$((BASE+1)) AIDEV_DYNAMODB_PORT=$((BASE+2))
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@t GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@t

OTHER='([a]li|aidev)-'   # every resource of this toolkit, plus a foreign prefix that must never change (written so it does not match itself)
snapshot() { { docker ps -a --format '{{.ID}} {{.Names}}' | grep -E " $OTHER" || true; docker network ls --format 'net {{.Name}}' | grep -E " $OTHER" || true
  docker volume ls --format 'vol {{.Name}}' | grep -E " $OTHER" || true; } | sort; }
BEFORE="$(snapshot)"
REAL_REG="$(cat "$HOME_DIR/registry/ports.tsv" 2>/dev/null || true)"
REAL_NOTES="$(ls -A "$HOME_DIR/projects-dev-notes" 2>/dev/null | sort)"

cleanup() {
  if [[ -d "$SB/repos/spk2p-app" ]]; then (cd "$SB/repos/spk2p-app" && docker compose down -v --remove-orphans >/dev/null 2>&1); fi
  docker compose -p spk2p-data -f "$SB/ai-dev/dev-tools/data/docker-compose.data.yml" --profile redis --profile dynamodb down -v --remove-orphans >/dev/null 2>&1
  docker rm -f spk2p-postgres spk2p-redis spk2p-dynamodb >/dev/null 2>&1
  docker volume rm spk2p-pgdata >/dev/null 2>&1
  docker rmi spk2p-app-web >/dev/null 2>&1
  docker network rm spk2p-net >/dev/null 2>&1
  rm -rf "$SB"
}
trap cleanup EXIT; cleanup

echo "== sandbox"
mkdir -p "$TK" "$SB/repos"
tar -C "$HOME_DIR" --exclude=./.git --exclude=./tmp --exclude='./projects-dev-notes/*' --exclude=./registry/ports.tsv -cf - . | tar -C "$TK" -xf -
mkdir -p "$TK/projects-dev-notes" "$TK/tmp"
: > "$TK/agent-kit/manifest.tsv"
for f in "$TK"/dev-tools/data/bin/*.sh "$TK"/dev-tools/data/postgres-init/*.sh; do expect "syntax ${f#$TK/}" bash -n "$f"; done
DATA="$TK/dev-tools/data/bin"
refute "no data.env exists in the sandbox before the first start" test -e "$TK/dev-tools/data/env/data.env"

echo "== refusals before anything runs"
refute "up.sh rejects an unknown optional service" bash "$DATA/up.sh" --with mysql
refute "seed.sh refuses when the stack is down" bash "$DATA/seed.sh" app1
refute "connect.sh refuses when the stack is down" bash "$DATA/connect.sh" app1
refute "down.sh --volumes without --yes is refused" bash "$DATA/down.sh" --volumes
refute "reset.sh without --yes is refused" bash "$DATA/reset.sh" app1
st="$(bash "$DATA/status.sh" 2>&1)"
has "status works with nothing running" 'postgres +: spk2p-postgres is absent' "$st"
has "status --json is valid JSON" '"exists":false' "$(bash "$DATA/status.sh" --json 2>&1 | tr -d ' \n')"

echo "== up"
out="$(bash "$DATA/up.sh" 2>&1)"; rc=$?
[[ $rc -eq 0 ]] && t_ok "up.sh starts the stack" || { t_bad "up.sh rc=$rc"; echo "$out" | tail -8; }
expect "the shared network was created" docker network inspect spk2p-net
expect "the password file exists" test -s "$TK/dev-tools/data/env/data.env"
[[ "$(stat -c %a "$TK/dev-tools/data/env/data.env")" == 600 ]] && t_ok "the password file is mode 600" || t_bad "password file mode"
hasnt "up.sh does not print the password" 'POSTGRES_PASSWORD|(^|[^0-9a-f:])[0-9a-f]{48}([^0-9a-f]|$)' "$out"
has "up.sh says where Postgres is" "spk2p-postgres:5432 on spk2p-net, host 127.0.0.1:$BASE" "$out"
out2="$(bash "$DATA/up.sh" 2>&1)"; [[ $? -eq 0 ]] && t_ok "up.sh is idempotent" || t_bad "second up"
hasnt "the second up does not generate another password" 'generated a Postgres password' "$out2"
expect "Postgres is bound to the loopback only" bash -c "docker port spk2p-postgres 5432/tcp | grep -q '^127.0.0.1:$BASE'"
refute "and not to all interfaces" bash -c "docker port spk2p-postgres 5432/tcp | grep -q '^0.0.0.0'"
expect "template1 carries the vector extension" bash -c "docker exec spk2p-postgres psql -U postgres -d template1 -tAc \"select 1 from pg_extension where extname='vector'\" | grep -q 1"
js="$(bash "$DATA/status.sh" --json 2>&1)"
has "status --json: postgres healthy with pgvector" '"health":"healthy".*"pgvector":true' "$(tr -d ' \n' <<<"$js")"

echo "== a project on the stack"
free_app_port() { local p; for p in $(seq 5120 5189); do port_free "$p" && port_free $((p+100)) && { echo "$p"; return 0; }; done; return 1; }
FP="$(free_app_port)"
export AIDEV_API_PORT_RANGE="$FP-$FP" AIDEV_HEALTH_PORT_RANGE="$((FP+100))-$((FP+100))"
E="$SB/repos/spk2p-app"; mkdir -p "$E"; git -C "$E" init -q -b main
printf 'FROM pgvector/pgvector:pg17\nWORKDIR /app\nCMD ["sleep","infinity"]\n' > "$E/Dockerfile"
printf 'services:\n  web:\n    build: .\n    working_dir: /app\n    user: "%s:%s"\n    volumes:\n      - .:/app\n' "$(id -u)" "$(id -g)" > "$E/docker-compose.yaml"
echo "# app" > "$E/README.md"; git -C "$E" add -A >/dev/null; git -C "$E" commit -q -m init
INSTALL="$TK/dev-tools/core/bin/install.sh"
(cd "$E" && bash "$INSTALL" >/dev/null 2>&1); expect "installs the fixture" bash -c "cd '$E' && bash '$INSTALL' --check"
STATE="$TK/projects-dev-notes/spk2p-app/local-dev"
expect "the state folder has an env/database.env (empty until seeded)" test -f "$STATE/env/database.env"
refute "which is empty before seeding" test -s "$STATE/env/database.env"
DB="$(sed -n 's/^AIDEV_PGDATABASE=//p' "$STATE/project.env" | head -n1)"
[[ -n "$DB" ]] && t_ok "project.env names the database ($DB)" || t_bad "no AIDEV_PGDATABASE"

out="$(cd "$E" && bash "$TK/dev-tools/core/bin/run.sh" up --build 2>&1)"; rc=$?
[[ $rc -eq 0 ]] && t_ok "run.sh up --build starts the application" || { t_bad "run.sh up rc=$rc"; echo "$out" | tail -6; }
expect "run.sh up created the project's database" bash -c "docker exec spk2p-postgres psql -U postgres -tAc \"select 1 from pg_database where datname='$DB'\" | grep -q 1"
expect "run.sh up wrote the password file for the project" test -s "$STATE/env/database.env"
[[ "$(stat -c %a "$STATE/env/database.env")" == 600 ]] && t_ok "which is mode 600" || t_bad "database.env mode"
hasnt "run.sh up does not print the password" 'PGPASSWORD|(^|[^0-9a-f:])[0-9a-f]{48}([^0-9a-f]|$)' "$out"
W() { (cd "$E" && docker compose exec -T web "$@"); }
has "the application sees PGHOST=spk2p-postgres" '^spk2p-postgres$' "$(W printenv PGHOST 2>&1)"
has "the application sees its own database name" "^$DB$" "$(W printenv PGDATABASE 2>&1)"
[[ "$(W psql -tAc "select '[1,2,3]'::vector" 2>&1 | tr -d '\r')" == "[1,2,3]" ]] && t_ok "the application connects by name (no host.docker.internal) and pgvector works in its database" || t_bad "app -> postgres"
W psql -qc "create table t(id int, v vector(3)); insert into t values (1,'[1,2,3]'),(2,'[4,5,6]')" >/dev/null 2>&1
[[ "$(W psql -tAc "select id from t order by v <-> '[4,5,5]' limit 1" 2>&1 | tr -d '\r')" == 2 ]] && t_ok "a nearest neighbour query over a vector column answers" || t_bad "vector query"
expect "the toolkit's uuid and crypto extensions are available" bash -c "cd '$E' && docker compose exec -T web psql -tAc 'select gen_random_uuid(), uuid_generate_v4()'"
refute "a wrong password is rejected over TCP" bash -c "cd '$E' && docker compose exec -T -e PGPASSWORD=wrong web psql -tAc 'select 1'"
(cd "$E" && bash "$TK/dev-tools/core/bin/run.sh" up >/dev/null 2>&1) && t_ok "run.sh up is idempotent with the database already there" || t_bad "second run.sh up"
st="$(bash "$DATA/status.sh" 2>&1)"; has "status lists the project's database" "$DB" "$st"
has "connect.sh runs a statement as the project's database" '^2$' "$(cd "$E" && bash "$DATA/connect.sh" -tAc 'select count(*) from t' 2>&1)"

echo "== persistence and destructive commands"
docker restart spk2p-postgres >/dev/null 2>&1; for _ in $(seq 1 40); do [[ "$(docker inspect -f '{{.State.Health.Status}}' spk2p-postgres)" == healthy ]] && break; sleep 1; done
[[ "$(W psql -tAc 'select count(*) from t' 2>&1 | tr -d '\r')" == 2 ]] && t_ok "data survives a container restart" || t_bad "restart persistence"
expect "down.sh stops the stack" bash "$DATA/down.sh"
refute "the container is gone" docker inspect spk2p-postgres
expect "the volume is kept" docker volume inspect spk2p-pgdata
expect "up.sh brings it back" bash "$DATA/up.sh"
[[ "$(cd "$E" && bash "$DATA/connect.sh" -tAc 'select count(*) from t' 2>&1)" == 2 ]] && t_ok "data survives down and up" || t_bad "down/up persistence"
expect "reset.sh --yes recreates one database empty" bash "$DATA/reset.sh" "$DB" --yes
[[ "$(cd "$E" && bash "$DATA/connect.sh" -tAc "select count(*) from information_schema.tables where table_name='t'" 2>&1)" == 0 ]] && t_ok "and it is empty" || t_bad "reset left data"
expect "the recreated database has pgvector (copied from template1)" bash -c "cd '$E' && bash '$DATA/connect.sh' -tAc 'select (null::vector) is null'"
refute "seed.sh rejects a bad database name" bash "$DATA/seed.sh" 'bad name; drop'
expect "seed.sh <db> creates another database" bash "$DATA/seed.sh" other_db --quiet
expect "seed.sh is idempotent" bash "$DATA/seed.sh" other_db --quiet

echo "== optional services"
refute "redis is not started by default" docker inspect spk2p-redis
expect "up.sh --with redis starts it" bash "$DATA/up.sh" --with redis
sleep 2
[[ "$(docker run --rm --network spk2p-net redis:7-alpine redis-cli -h spk2p-redis ping 2>&1)" == PONG ]] && t_ok "redis answers by name on the shared network" || t_bad "redis ping"
expect "the dynamodb profile is valid (not started: config check only)" docker compose -p spk2p-data -f "$TK/dev-tools/data/docker-compose.data.yml" --profile dynamodb config --quiet
expect "down.sh removes optional services too" bash "$DATA/down.sh"
refute "redis is gone" docker inspect spk2p-redis
expect "down.sh --volumes --yes runs" bash "$DATA/down.sh" --volumes --yes
refute "and the volume is deleted" docker volume inspect spk2p-pgdata

echo "== the application stops cleanly and nothing is left"
(cd "$E" && bash "$TK/dev-tools/core/bin/run.sh" stop >/dev/null 2>&1)
git -C "$E" status --porcelain | grep -q . && t_bad "fixture repository dirty: $(git -C "$E" status --porcelain | head -3)" || t_ok "fixture repository: git status clean"
unset AIDEV_API_PORT_RANGE AIDEV_HEALTH_PORT_RANGE

echo "== secret scan"
all="$(cat $(find "$HOME_DIR/dev-tools/data" "$HOME_DIR/config" -type f ! -path '*/env/*' 2>/dev/null))"
hasnt "no literal password in the stack files" 'POSTGRES_PASSWORD=[A-Za-z0-9]{8,}' "$all"

cleanup
echo "== isolation"
AFTER="$(snapshot)"
[[ "$BEFORE" == "$AFTER" ]] && t_ok "no container, network or volume of the toolkit or of a foreign prefix was created, changed or removed" || { t_bad "docker resources changed"; diff <(echo "$BEFORE") <(echo "$AFTER"); }
[[ "$REAL_REG" == "$(cat "$HOME_DIR/registry/ports.tsv" 2>/dev/null || true)" ]] && t_ok "the real port registry is untouched" || t_bad "real registry changed"
[[ "$REAL_NOTES" == "$(ls -A "$HOME_DIR/projects-dev-notes" 2>/dev/null | sort)" ]] && t_ok "the real notes folder is untouched" || t_bad "real notes changed"
refute "the sandbox is gone" test -e "$SB"
echo "== result"
echo "$PASS passed, $FAIL failed"
[[ $FAIL -eq 0 ]]
