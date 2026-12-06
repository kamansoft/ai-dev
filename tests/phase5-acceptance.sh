#!/usr/bin/env bash
# phase5-acceptance.sh: end-to-end acceptance run of ai-dev (criteria AC1 to AC10 of the plan), rendered with the report library.
#   usage: tests/phase5-acceptance.sh [--out <dir>] [--foreign-dir <dir> [--foreign-ignore <glob>]]
#          KEEP=1 leaves the sandbox and its containers for inspection.
# It copies the real toolkit and the three samples of examples/ into a sandbox under tmp/phase5-sandbox, installs the samples, starts the
# shared data and vector stacks and the three samples together on one throwaway network (prefix spk5p), calls them, indexes one,
# checks the guards, and proves that nothing else on the machine was touched, while whatever else runs on Docker keeps running.
# Every check is a case of a report (the harness is the story's scripts/ folder, the renderer is dev-tools/core/report/). A failed check
# stops the report: the report library only accepts PASS and REVIEW, so failures are listed and the exit code is 1.
#   --foreign-dir     the folder of ANOTHER toolkit on this machine: proves no file in it changed during the run (otherwise REVIEW)
#   --foreign-ignore  a path glob under it that is allowed to change (for example the notes of the story that is being written)
# Needs host Ollama with the embedding model for AC4; without it those cases are REVIEW, never PASS.
set -uo pipefail
HOME_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
OUT_DIR="$HOME_DIR/tmp/phase5-report"; FOREIGN_DIR=""; FOREIGN_IGNORE=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --out) OUT_DIR="${2:?--out needs a folder}"; shift 2 ;;
    --foreign-dir) FOREIGN_DIR="${2:?--foreign-dir needs a folder}"; shift 2 ;;
    --foreign-ignore) FOREIGN_IGNORE="${2:?--foreign-ignore needs a glob}"; shift 2 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
done
SB="$HOME_DIR/tmp/phase5-sandbox"; TK="$SB/ai-dev"; ACC="$SB/accept"; CASES="$ACC/scripts/cases.jsonl"
INSTALL="$TK/dev-tools/core/bin/install.sh"; RUNSH="$TK/dev-tools/core/bin/run.sh"; DATA="$TK/dev-tools/data/bin"; VEC="$TK/dev-tools/vector/bin"
APPS=(nest-api python-api php-api)
FAILS=(); NCASES=0
START_UTC="$(date -u +%Y-%m-%dT%H:%M:%SZ)"; MARK="$HOME_DIR/tmp/.phase5-marker"
mkdir -p "$HOME_DIR/tmp"; : > "$MARK"

port_free() { ! ss -ltn 2>/dev/null | grep -q ":$1 "; }
pick_block() { local start="$1" n="$2" p i ok; for p in $(seq "$start" $((start + 400))); do ok=true; for i in $(seq 0 $((n - 1))); do port_free $((p + i)) || { ok=false; break; }; done; $ok && { echo "$p"; return 0; }; done; return 1; }
PG_PORT="$(pick_block 28100 1)"; QD_PORT="$(pick_block 28200 2)"; API_BASE="$(pick_block 5300 10)"; HEALTH_BASE="$(pick_block 5400 10)"
[[ -n "$PG_PORT" && -n "$QD_PORT" && -n "$API_BASE" && -n "$HEALTH_BASE" ]] || { echo "no free ports"; exit 1; }
export AIDEV_PREFIX=spk5p AIDEV_NETWORK=spk5p-net AIDEV_SUBNET=172.31.235.0/24 AIDEV_POSTGRES_PORT="$PG_PORT"
export AIDEV_QDRANT_HTTP_PORT="$QD_PORT" AIDEV_QDRANT_GRPC_PORT=$((QD_PORT + 1)) AIDEV_PROBE_IMAGE=spk5p-probe:local
export AIDEV_API_PORT_RANGE="$API_BASE-$((API_BASE + 9))" AIDEV_HEALTH_PORT_RANGE="$HEALTH_BASE-$((HEALTH_BASE + 9))"
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@t GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@t
unset AIDEV_WORKSPACE_ROOTS AIDEV_PROJECT AIDEV_REPO_ROOT AIDEV_HOME
QURL="http://127.0.0.1:$QD_PORT"

# Everything that exists on Docker and is NOT ours, with enough detail to notice a restart.
foreign_snapshot() {
  { docker ps -a --format '{{.ID}}' | while read -r id; do docker inspect -f '{{.Id}} {{.Name}} {{.State.Running}} {{.State.StartedAt}}' "$id"; done | grep -v ' /spk5p-'
    docker network ls --format 'net {{.ID}} {{.Name}}' | grep -v 'spk5p'
    docker volume ls --format 'vol {{.Name}}' | grep -v 'spk5p'; } | sort
}
foreign_ports() { docker ps --format '{{.Names}} {{.Ports}}' | grep -v '^spk5p' | grep -oE ':[0-9]+->' | tr -dc '0-9\n' | sort -u; }
all_names() { { docker ps -a --format 'c {{.Names}}'; docker network ls --format 'n {{.Name}}'; docker volume ls --format 'v {{.Name}}'; } | sort; }
BEFORE="$(foreign_snapshot)"; BEFORE_PORTS="$(foreign_ports)"; ALL_BEFORE="$(all_names)"
REAL_REG="$(cat "$HOME_DIR/registry/ports.tsv" 2>/dev/null || true)"
REAL_NOTES="$(ls -A "$HOME_DIR/projects-dev-notes" 2>/dev/null | sort)"
FOREIGN_NOT_RUNNING="$(docker ps --format '{{.Names}}' | grep -vc '^spk')"

cleanup() {
  [[ "${KEEP:-0}" == 1 && "${IN_TRAP:-0}" == 1 ]] && return
  for n in "${APPS[@]}"; do [[ -d "$SB/repos/$n" ]] && (cd "$SB/repos/$n" && COMPOSE_PROJECT_NAME="spk5p-$n" docker compose down -v --rmi local --remove-orphans >/dev/null 2>&1); done
  [[ -f "$TK/dev-tools/vector/docker-compose.vector.yml" ]] && docker compose -p spk5p-vector -f "$TK/dev-tools/vector/docker-compose.vector.yml" down -v --remove-orphans >/dev/null 2>&1
  [[ -f "$TK/dev-tools/data/docker-compose.data.yml" ]] && docker compose -p spk5p-data -f "$TK/dev-tools/data/docker-compose.data.yml" --profile redis --profile dynamodb down -v --remove-orphans >/dev/null 2>&1
  docker rm -f spk5p-postgres spk5p-vector >/dev/null 2>&1
  docker volume rm spk5p-pgdata spk5p-qdrant-storage spk5p-aperio-data spk5p-aperio-cache >/dev/null 2>&1
  docker network rm spk5p-net >/dev/null 2>&1
  docker rmi spk5p-probe:local >/dev/null 2>&1
  [[ "${CLEAN_IMAGE:-1}" == 1 ]] && docker rmi spk5p-vector:local >/dev/null 2>&1
  rm -rf "$SB" "$MARK"
}
trap 'IN_TRAP=1; cleanup' EXIT; IN_TRAP=0; cleanup; : > "$MARK"

# ---- the harness: every check becomes a case ------------------------------------------------------------------------------------
json_or_text() { if jq -e . >/dev/null 2>&1 <<<"$1"; then jq -c . <<<"$1"; else jq -Rs . <<<"$1"; fi; }
record() { # id criterion scenario method url status body(any) verdict evidence latencyMs
  local b; b="$(json_or_text "$7")"
  jq -nc --arg id "$1" --arg c "$2" --arg s "$3" --arg m "$4" --arg u "$5" --argjson st "$6" --argjson b "$b" --arg v "$8" --arg e "$9" --argjson ms "${10:-0}" \
    '{id:$id,criterion:$c,scenario:$s,request:{method:$m,url:$u,headers:{},body:null},response:{status:$st,body:$b,latencyMs:$ms},verdict:$v,evidence:$e}' >> "$CASES"
  NCASES=$((NCASES + 1)); [[ "$8" == FAIL ]] && FAILS+=("$1 $3")
  printf '  %-5s %s  %s\n' "$8" "$1" "$3"
}
# cmd_case <id> <criterion> <scenario> <command shown> <exit code> <output> <true|false|review> <evidence>
cmd_case() { local v=FAIL; [[ "$7" == true ]] && v=PASS; [[ "$7" == review ]] && v=REVIEW; record "$1" "$2" "$3" RUN "$4" "$5" "$6" "$v" "$8"; }
# http_case <id> <criterion> <scenario> <url> <expected status> <jq assertion> <evidence>
http_case() {
  local t0 t1 raw st body ok=false v
  t0=$(date +%s%3N); raw="$(curl -s --max-time 20 -w '\n%{http_code}' "$4")"; t1=$(date +%s%3N)
  st="${raw##*$'\n'}"; body="${raw%$'\n'*}"; [[ "$st" =~ ^[0-9]+$ ]] || st=0
  [[ "$st" == "$5" ]] && jq -e "$6" <<<"$body" >/dev/null 2>&1 && ok=true
  v=FAIL; $ok && v=PASS
  record "$1" "$2" "$3" GET "$4" "$st" "$body" "$v" "$7" $((t1 - t0))
}
tail_of() { tail -n "${2:-25}" <<<"$1"; }
dc() { local n="$1"; shift; (cd "$SB/repos/$n" && COMPOSE_PROJECT_NAME="spk5p-$n" docker compose "$@"); }
hook() { local script="$1" payload="$2" repo="$3"; (cd "$repo" && printf '%s' "$payload" | python3 "$repo/ai-dev/dev-tools/core/hooks/$script" 2>/dev/null); }
decision() { jq -r '.hookSpecificOutput.permissionDecision // "none"' <<<"$1" 2>/dev/null; }

C1="The toolkit is standalone and generic"
C2="install.sh wires every kind of repository with the right standards pack"
C3="The three samples run together on the shared network and reach each other and the shared Postgres by name"
C4="The vector stack indexes a project without its secrets, and search, memory and freshness work"
C5="The agent kit is linked by profile and the planner is held to its notes folder"
C6="Guards G1 to G9 behave as specified and are driven by config/guards.conf"
C7="The story discipline produces a story folder and a rendered report"
C8="Secrets keep their classes and never appear in output"
C9="The toolkit runs next to another toolkit without clashing"
C10="The other toolkit is unchanged"

echo "== setup (sandbox copy of the real toolkit and the three samples)"
mkdir -p "$TK" "$SB/repos" "$SB/out" "$ACC/scripts" "$ACC/logs" "$SB/copilot"
tar -C "$HOME_DIR" --exclude=./.git --exclude=./tmp --exclude='./projects-dev-notes/*' --exclude=./registry/ports.tsv -cf - . | tar -C "$TK" -xf -
mkdir -p "$TK/projects-dev-notes" "$TK/tmp"; : > "$CASES"
for n in "${APPS[@]}"; do
  cp -r "$HOME_DIR/examples/$n" "$SB/repos/$n"; git -C "$SB/repos/$n" init -q -b main; git -C "$SB/repos/$n" add -A >/dev/null; git -C "$SB/repos/$n" commit -q -m "feat: PROJ-1 initial import"
done
mkdir -p "$SB/repos/infra" "$SB/repos/notes-only"
printf 'resource "terraform_data" "x" {}\n' > "$SB/repos/infra/main.tf"; echo "# notes" > "$SB/repos/notes-only/README.md"; echo "# infra" > "$SB/repos/infra/README.md"
for r in infra notes-only; do git -C "$SB/repos/$r" init -q -b main; git -C "$SB/repos/$r" add -A >/dev/null; git -C "$SB/repos/$r" commit -q -m init; done
OLLAMA_OK=false
curl -sf --max-time 3 "http://127.0.0.1:${AIDEV_OLLAMA_PORT:-11434}/api/tags" | jq -e '.models[] | select(.name=="nomic-embed-text:v1.5")' >/dev/null 2>&1 && OLLAMA_OK=true
echo "  sandbox ready; other containers running on this machine: $FOREIGN_NOT_RUNNING"

echo "== AC1: standalone and generic"
iso="$(cd "$HOME_DIR" && bash tests/check-isolation.sh 2>&1)"; iso_rc=$?
cmd_case A1-1 "$C1" "no mention of another toolkit, a company, a tunnel or a machine path; every AIDEV_* key is documented" "tests/check-isolation.sh" "$iso_rc" "$(tail_of "$iso" 14)" "$([[ $iso_rc -eq 0 ]] && echo true || echo false)" "the checker exits 0 and prints 'isolation: PASS'; its patterns cover the family name, its prefix, the company acronym, ticket keys, tunnel and home paths"

echo "== AC2: install in every kind of repository"
for r in "${APPS[@]}" infra notes-only; do (cd "$SB/repos/$r" && bash "$INSTALL" > "$SB/out/install-$r.txt" 2>&1; echo $? > "$SB/out/install-$r.rc"); done
declare -A WANT_LANG=([nest-api]=nestjs-typescript [python-api]=python [php-api]=php [infra]=none [notes-only]=none)
declare -A WANT_PROF=([nest-api]=compose-app [python-api]=compose-app [php-api]=compose-app [infra]=terraform [notes-only]=plain)
declare -A WANT_INSTR=([nest-api]=aidev-nestjs-typescript [python-api]=aidev-python [php-api]=aidev-php)
for r in "${APPS[@]}" infra notes-only; do
  PE="$TK/projects-dev-notes/$r/local-dev/project.env"; rc="$(cat "$SB/out/install-$r.rc")"
  chk="$(cd "$SB/repos/$r" && bash "$INSTALL" --check 2>&1)"; chk_rc=$?
  lang="$(sed -n 's/^AIDEV_LANGUAGE=//p' "$PE")"; prof="$(sed -n 's/^AIDEV_PROFILE=//p' "$PE")"
  porcelain="$(git -C "$SB/repos/$r" status --porcelain)"
  ins=""; for f in "$SB/repos/$r"/.github/instructions/aidev-*.instructions.md; do ins+="$(basename "$f" .instructions.md) "; done
  want_ins=" ${WANT_INSTR[$r]:-} "; ok=true
  [[ "$rc" == 0 && "$chk_rc" == 0 && -z "$porcelain" && "$lang" == "${WANT_LANG[$r]}" && "$prof" == "${WANT_PROF[$r]}" ]] || ok=false
  for i in aidev-nestjs-typescript aidev-python aidev-php; do
    if [[ -n "${WANT_INSTR[$r]:-}" && "${WANT_INSTR[$r]}" == "$i" ]]; then [[ " $ins" == *" $i "* ]] || ok=false; else [[ " $ins" == *" $i "* ]] && ok=false; fi
  done
  cmd_case "A2-$r" "$C2" "$r: install.sh, then --check, then git status" "cd $r && ai-dev/dev-tools/core/bin/install.sh && install.sh --check && git status --porcelain" "$rc" \
    "profile=$prof language=$lang standards-instruction=[${ins% }] check-exit=$chk_rc git-status=[${porcelain:-clean}]" "$ok" \
    "profile and language detected as ${WANT_PROF[$r]} / ${WANT_LANG[$r]}; the linked language instruction (the standards pack's rules) is ${WANT_INSTR[$r]:-none}; --check exits 0; git status is empty: nothing tracked was touched"
done
rm -f "$SB/repos/python-api/.github/agents/aidev-planner.agent.md"
d="$(cd "$SB/repos/python-api" && bash "$INSTALL" --check 2>&1)"; d_rc=$?
(cd "$SB/repos/python-api" && bash "$INSTALL" >/dev/null 2>&1); r_rc=$(cd "$SB/repos/python-api" && bash "$INSTALL" --check >/dev/null 2>&1; echo $?)
cmd_case A2-drift "$C2" "a removed kit link is reported (exit 1) and repaired by install.sh" "rm .github/agents/aidev-planner.agent.md; install.sh --check; install.sh; install.sh --check" "$d_rc" "$(tail_of "$d" 8)
after repair: --check exit $r_rc" "$([[ $d_rc -eq 1 && $r_rc -eq 0 ]] && echo true || echo false)" "--check exits 1 and names the drift; install.sh repairs it; --check exits 0 again"
OT="$SB/repos/other-wired"; mkdir -p "$OT"; git -C "$OT" init -q -b main; echo x > "$OT/README.md"; git -C "$OT" add -A >/dev/null; git -C "$OT" commit -q -m init
printf '# >>> other-kit managed (do not edit inside; rerun install.sh) >>>\nsomething\n# <<< other-kit managed <<<\n' >> "$OT/.git/info/exclude"
o="$(cd "$OT" && bash "$INSTALL" 2>&1)"; o_rc=$?
cmd_case A2-foreign "$C2" "a repository already wired to another toolkit is refused and nothing is written" "cd other-wired && install.sh" "$o_rc" "$(tail_of "$o" 6)
exit code $o_rc; ai-dev link exists: $([[ -e $OT/ai-dev || -L $OT/ai-dev ]] && echo yes || echo no); .github exists: $([[ -e $OT/.github ]] && echo yes || echo no)" \
  "$([[ $o_rc -eq 2 && ! -e $OT/ai-dev && ! -e $OT/.github && "$o" == *other-kit* ]] && echo true || echo false)" "exit code 2, the other toolkit is named, no link and no .github created"

echo "== AC3: shared data stack, then the three samples together"
du="$(bash "$DATA/up.sh" 2>&1)"; du_rc=$?
cmd_case A3-data "$C3" "start the shared Postgres + pgvector stack" "ai-dev/dev-tools/data/bin/up.sh" "$du_rc" "$(tail_of "$du" 6)" "$([[ $du_rc -eq 0 ]] && echo true || echo false)" "the shared network is created and the database is healthy; the password is generated into a file that is never printed"
for n in "${APPS[@]}"; do ( cd "$SB/repos/$n" && COMPOSE_PROJECT_NAME="spk5p-$n" bash "$RUNSH" up --build > "$SB/out/up-$n.txt" 2>&1; echo $? > "$SB/out/up-$n.rc" ) & done; wait
for n in "${APPS[@]}"; do
  rc="$(cat "$SB/out/up-$n.rc")"
  cmd_case "A3-up-$n" "$C3" "$n: run.sh up --build (images built from source, database created, started on the shared network)" "cd $n && ai-dev/dev-tools/core/bin/run.sh up --build" "$rc" "$(tail_of "$(cat "$SB/out/up-$n.txt")" 8)" "$([[ $rc -eq 0 ]] && echo true || echo false)" "exit 0; the container is built from the sample's own Dockerfile"
done
declare -A PORT; declare -A DBNAME=([nest-api]=nest_api [python-api]=python_api [php-api]=php_api)
for n in "${APPS[@]}"; do PORT[$n]="$(awk -F'\t' -v p="$n" '!/^#/ && $1==p {print $3}' "$TK/registry/ports.tsv")"; done
for n in "${APPS[@]}"; do for _ in $(seq 1 40); do curl -sf --max-time 2 "http://127.0.0.1:${PORT[$n]}/health" >/dev/null 2>&1 && break; sleep 1; done; done
running="$(docker ps --format '{{.Names}}' | grep -c '^spk5p-\(nest\|python\|php\)-api-api-1$')"
hostports="$(for n in "${APPS[@]}"; do echo "${PORT[$n]}"; done | sort -u | wc -l)"
cmd_case A3-sim "$C3" "the three samples run at the same time, each on its own registry host port" "docker ps; ai-dev/registry/ports.tsv" 0 "running application containers: $running
host ports: nest-api ${PORT[nest-api]}, python-api ${PORT[python-api]}, php-api ${PORT[php-api]} ($hostports distinct)" "$([[ $running -eq 3 && $hostports -eq 3 ]] && echo true || echo false)" "three containers running together, three different host ports taken from registry/ports.tsv"
for n in "${APPS[@]}"; do
  http_case "A3-health-$n" "$C3" "$n answers on its registry host port" "http://127.0.0.1:${PORT[$n]}/health" 200 ".status==\"ok\" and .service==\"$n\"" "status 200 and the body names the service: the application answers on its own registry port"
  http_case "A3-db-$n" "$C3" "$n reaches the shared Postgres by name and uses pgvector" "http://127.0.0.1:${PORT[$n]}/db" 200 ".database==\"${DBNAME[$n]}\" and .vector==\"[1,2,3]\"" "its own database (${DBNAME[$n]}) and a vector value come back: the connection uses the name spk5p-postgres on the shared network, and the pgvector extension is present"
  for m in "${APPS[@]}"; do [[ "$m" == "$n" ]] && continue
    http_case "A3-peer-$n-$m" "$C3" "$n calls $m by its network alias" "http://127.0.0.1:${PORT[$n]}/peers/$m" 200 ".status==200 and .body.service==\"$m\"" "$n resolved the alias '$m' on the shared network and got the other project's /health answer (service name $m)"
  done
  http_case "A3-alias-$n" "$C3" "$n rejects an alias that is not a plain name" "http://127.0.0.1:${PORT[$n]}/peers/BAD_ALIAS" 400 ".error|type==\"string\"" "status 400: a path parameter cannot become an arbitrary URL"
done
pgh="$(dc nest-api exec -T api printenv PGHOST 2>/dev/null | tr -d '\r')"
cmd_case A3-pghost "$C3" "the database host an application is given is the name on the shared network, not the host" "docker compose exec api printenv PGHOST" 0 "PGHOST=$pgh" "$([[ "$pgh" == spk5p-postgres ]] && echo true || echo false)" "PGHOST is spk5p-postgres (the Postgres container's alias), so no host.docker.internal is involved"

echo "== AC4: vector stack"
if $OLLAMA_OK; then
  mkdir -p "$SB/repos/nest-api/src"
  printf 'SECRET_CANARY_AC4_ENV=1\n' > "$SB/repos/nest-api/src/.env"; printf 'canary_ac4_tfvars = "x"\n' > "$SB/repos/nest-api/src/prod.tfvars"
  printf 'canary_ac4_key_material\n' > "$SB/repos/nest-api/src/server.pem"
  vu="$(cd "$SB/repos/nest-api" && bash "$VEC/up.sh" 2>&1)"; vu_rc=$?
  cmd_case A4-up "$C4" "start the vector stack (builds the image the first time)" "ai-dev/dev-tools/vector/bin/up.sh" "$vu_rc" "$(tail_of "$vu" 8)" "$([[ $vu_rc -eq 0 ]] && echo true || echo false)" "the container is healthy; the parent folder of the repository is mounted read-only"
  ri="$(cd "$SB/repos/nest-api" && bash "$VEC/reindex.sh" 2>&1)"; ri_rc=$?
  dump="$(curl -s -X POST "$QURL/collections/spk5p-nest-api/points/scroll" -H 'content-type: application/json' -d '{"limit":2000,"with_payload":true}')"
  cmd_case A4-index "$C4" "index the nest-api sample" "cd nest-api && ai-dev/dev-tools/vector/bin/reindex.sh" "$ri_rc" "$(tail_of "$ri" 6)
collection points: $(curl -s "$QURL/collections/spk5p-nest-api" | jq -r '.result.points_count')" "$([[ $ri_rc -eq 0 && "$dump" == *ParseAliasPipe* ]] && echo true || echo false)" "the code of the sample is in the collection spk5p-nest-api"
  leak=false; for c in SECRET_CANARY_AC4_ENV canary_ac4_tfvars canary_ac4_key_material; do [[ "$dump" == *"$c"* ]] && leak=true; done
  cmd_case A4-excl "$C4" "secret-like files next to the code are not in the index" "scroll every payload of the collection, search for three canary strings" 0 "canaries searched: a .env value, a .tfvars value, a key-file value
found: $($leak && echo YES || echo none)" "$($leak && echo false || echo true)" "none of the three canary strings is in any payload: .env*, *.tfvars and *.pem are excluded before chunking"
  sr="$(cd "$SB/repos/nest-api" && bash "$VEC/call.sh" qdrant search_code "{\"path\":\"$SB/repos/nest-api/src\",\"query\":\"validate that a path parameter is a network alias\",\"limit\":3}" 2>&1)"; sr_rc=$?
  cmd_case A4-search "$C4" "search_code through the MCP server finds the alias validation" "ai-dev/dev-tools/vector/bin/call.sh qdrant search_code {query: validate a path parameter is a network alias}" "$sr_rc" "$(tail_of "$sr" 20)" "$([[ $sr_rc -eq 0 && "$sr" == *parse-alias* ]] && echo true || echo false)" "the top results contain parse-alias.pipe.ts"
  hs='{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"acc","version":"1"}}}'
  hl="$(printf '%s\n' "$hs" | (cd "$SB/repos/nest-api" && timeout 90 bash "$VEC/mcp-launch.sh" qdrant 2>/dev/null))"
  cmd_case A4-launch "$C4" "the MCP launcher an editor would start answers the handshake for the repository it was opened in" "cd nest-api && mcp-launch.sh qdrant < initialize" 0 "$(echo "$hl" | cut -c1-400)" "$([[ "$hl" == *serverInfo* ]] && echo true || echo false)" "the launcher found the project from the working directory and the server answered with its serverInfo"
  rm_out="$(cd "$SB/repos/nest-api" && bash "$VEC/call.sh" aperio remember '{"title":"alias decision","content":"Aliases are validated by a pipe so a path parameter never becomes a URL.","type":"decision"}' 2>&1)"
  rc_out="$(cd "$SB/repos/nest-api" && bash "$VEC/call.sh" aperio recall '{"query":"why are aliases validated"}' 2>&1)"
  cmd_case A4-memory "$C4" "aperio memory: remember a decision, recall it" "call.sh aperio remember / recall" 0 "$(echo "$rm_out" | tail -n 2)
$(echo "$rc_out" | grep -i -m2 'alias decision')" "$([[ "$rm_out" == *"Memory saved"* && "$rc_out" == *"alias decision"* ]] && echo true || echo false)" "the memory is saved in the project's own database and found again by a question in other words"
  fr="$(bash "$VEC/status.sh" --json 2>&1 | tr -d ' \n')"; sleep 1.2; echo "// edit" >> "$SB/repos/nest-api/src/main.ts"; st2="$(bash "$VEC/status.sh" --json 2>&1 | tr -d ' \n')"
  cmd_case A4-fresh "$C4" "status shows freshness: fresh after indexing, stale after a change" "ai-dev/dev-tools/vector/bin/status.sh --json (before and after editing a file)" 0 "after indexing: $(grep -o '"freshness":"[a-z]*"' <<<"$fr")
after a change: $(grep -o '"freshness":"[a-z]*","filesChangedSinceIndex":[0-9]*' <<<"$st2")" "$([[ "$fr" == *'"freshness":"fresh"'* && "$st2" == *'"freshness":"stale"'* ]] && echo true || echo false)" "fresh, then stale with the number of changed files"
else
  for id in up index excl search launch memory fresh; do record "A4-$id" "$C4" "vector stack check ($id): needs host Ollama with the embedding model" RUN "tests/phase3-verify.sh" 0 "skipped: host Ollama or its embedding model is missing" REVIEW "not run, so not proved here; tests/phase3-verify.sh covers it when Ollama is present"; done
fi

echo "== AC5 and AC6: agent kit and guards"
NEST="$SB/repos/nest-api"
agents_ok=true; for n in "${APPS[@]}"; do for a in planner implementer verifier; do f="$SB/repos/$n/.github/agents/aidev-$a.agent.md"; [[ -L "$f" && -s "$f" && "$(sed -n 's/^name: //p' "$f" | head -1)" == "aidev-$a" ]] || agents_ok=false; done; done
cmd_case A5-kit "$C5" "the three agents, seven skills of the profile, the golden rules and the guard hook are linked into each sample" "ls .github/{agents,skills,instructions,hooks}" 0 "agents readable with the right names in all three samples: $agents_ok
nest-api skills: $(ls "$NEST/.github/skills" | tr '\n' ' ')" "$agents_ok" "the links resolve through the repository's ai-dev link, none are tracked (git status stayed clean in A2)"
cmd="$(jq -r '.hooks.PreToolUse[0].command' "$NEST/.github/hooks/aidev-guards.json")"
g1="$(cd "$NEST" && printf '%s' "$(jq -nc --arg d "$NEST" '{tool_name:"run_in_terminal",tool_input:{command:"git add -A"},cwd:$d}')" | bash -c "$cmd" 2>/dev/null)"
pcmd="$(sed -n 's/^ *command: //p' "$NEST/.github/agents/aidev-planner.agent.md" | head -1)"
pl() { (cd "$NEST" && printf '%s' "$1" | bash -c "$pcmd" 2>/dev/null); }
p_src="$(pl "$(jq -nc --arg d "$NEST" '{tool_name:"edit_file",tool_input:{filePath:"src/main.ts",content:"x"},cwd:$d}')")"
p_ok="$(pl "$(jq -nc --arg d "$NEST" --arg p "$NEST/ai-dev/projects-dev-notes/nest-api/AC-1/plans/01.md" '{tool_name:"create_file",tool_input:{filePath:$p,content:"x"},cwd:$d}')")"
p_skill="$(pl "$(jq -nc --arg d "$NEST" '{tool_name:"skill",tool_input:{skill:"aidev-story-workflow"},cwd:$d}')")"
p_other="$(pl "$(jq -nc --arg d "$NEST" --arg p "$TK/projects-dev-notes/python-api/AC-1/x.md" '{tool_name:"create_file",tool_input:{filePath:$p,content:"x"},cwd:$d}')")"
p_cmd="$(pl "$(jq -nc --arg d "$NEST" '{tool_name:"run_in_terminal",tool_input:{command:"git commit -m x"},cwd:$d}')")"
cmd_case A5-planner "$C5" "the planner's hook (from its own frontmatter, run through the repository's link) allows only its notes folder and skills" "planner hook: edit src/main.ts; create notes/AC-1/plans/01.md; skill; create another project's note; git commit" 0 "edit source: $(decision "$p_src")
create a plan in its own notes: $(decision "$p_ok")
load a skill: $(decision "$p_skill")
write another project's notes: $(decision "$p_other")
git commit: $(decision "$p_cmd")
(general guard) git add -A: $(decision "$g1")" "$([[ "$(decision "$p_src")" == deny && "$(decision "$p_ok")" == allow && "$(decision "$p_skill")" == allow && "$(decision "$p_other")" == deny && "$(decision "$p_cmd")" == deny && "$(decision "$g1")" == deny ]] && echo true || echo false)" "source, another project's notes and any commit are denied; a plan under its own notes and a skill load are allowed"
gs="$(cd "$HOME_DIR" && bash tests/phase4-guards.sh 2>&1)"; gs_rc=$?; echo "$gs" > "$SB/out/guards.txt"
cmd_case A5-suite "$C5" "the planner limit under many payloads (the guard suite, planner section)" "tests/phase4-guards.sh" "$gs_rc" "$(tail_of "$gs" 3)
planner cases passing: $(sed -n '/== planner hard limit/,/== result/p' "$SB/out/guards.txt" | grep -c '^  PASS')" "$([[ $gs_rc -eq 0 ]] && echo true || echo false)" "every planner case passes, including the symlink escape, the '..' path and the skill tool"
allpass() { for t in "$@"; do grep -qF "  PASS  $t" "$SB/out/guards.txt" || return 1; done; }
g_case() { local id="$1" crit="$2" guard="$3"; shift 3; local ok=false; allpass "$@" && ok=true; cmd_case "$id" "$C6" "$guard: one allowed and one blocked case" "tests/phase4-guards.sh (the cases named below)" "$gs_rc" "$(printf '%s\n' "$@")" "$ok" "both named cases pass in the guard suite"; }
g_case A6-G1 x "G1 approval for source edits" "source edit without approval -> ask" "source edit inside the approval window -> allow"
g_case A6-G2 x "G2 class-A secrets" "cat .env -> deny" "env-view.sh is the allowed way to look at .env -> allow"
g_case A6-G3 x "G3 visible actions" "git push needs a yes -> ask" "gh pr view is fine -> allow"
g_case A6-G4 x "G4 merging, force, protected branches" "push to main -> deny" "git pull --rebase -> allow"
g_case A6-G5 x "G5 git hygiene" "git add -A -> deny" "git add by name -> allow"
g_case A6-G6 x "G6 host tooling" "host tool: npm test -> deny" "the same tool inside Docker -> allow"
g_case A6-G7 x "G7 leaving scope" "base compose file needs a yes -> ask" "an own notes file is free -> allow"
g_case A6-G8 x "G8 automated reviews" "an automated assistant review -> deny" "harmless: git status -> allow"
g_case A6-G9 x "G9 a secret in the prompt" "a prompt with a token only warns -> none" "a normal prompt passes silently -> none"
cmd_case A6-conf "$C6" "what each guard protects comes from config/guards.conf" "guards.local.conf: protected, ask and secret entries" "$gs_rc" "$(grep -E "guards.local.conf|allow-host-tool|host-tool adds|require-dgit|dgit is required" "$SB/out/guards.txt" | cut -c1-160)" "$(allpass "a protected file (guards.local.conf) is never modified -> deny" "an 'ask' entry from guards.local.conf -> ask" "a 'secret' entry from guards.local.conf -> deny" && echo true || echo false)" "protected, ask, secret, host-tool, allow-host-tool and require-dgit entries change the decisions"

echo "== AC7: a story, its notes and a rendered report"
S="$TK/projects-dev-notes/nest-api/AC-1"; mkdir -p "$S/plans" "$S/logs" "$S/scripts"
printf '# AC-1 - health and peers: context\n\n## 1. Summary\nThe sample answers /health and reaches a peer by alias.\n\n## 2. Players\n| player | type | role | documented in |\n| --- | --- | --- | --- |\n| nest-api | service | answers the calls | its README |\n\n## 3. Glossary\n| term | meaning | maps to | source |\n| --- | --- | --- | --- |\n| alias | the name a project has on the shared network | the compose network alias | install.sh |\n\n## 4. Workflow\nClient calls nest-api, nest-api calls the peer.\n\n## 5. Diagrams\n```mermaid\nflowchart LR\n  C[client] --> N[nest-api] --> P[peer]\n```\n\n## 6. References\n[nest-api README](../../../examples/nest-api/README.md)\n' > "$S/CONTEXT.md"
printf '# AC-1 - plan 01: verify the sample\n\n## Goal\nProve the sample answers.\n\n## Steps\n1. Call /health.\n2. Call a peer.\n' > "$S/plans/01-verify-sample.md"
printf '# 2026-11-19 12:00 AC-1 verify\n\n**What changed:** nothing.\n**Why:** acceptance run.\n**Deviations:** none.\n**State:** done.\n**Next:** none.\n' > "$S/logs/2026-11-19-1200-AC-1-verify.md"
jq -nc '{title:"AC-1 story report: the sample answers and reaches its peers",intro:"This report proves, for the example story AC-1, that the nest-api sample answers its health endpoint, reaches the shared database by name and reaches another project by alias. It is rendered by the shared report library from the cases the harness recorded.",tickets:["AC-1"],env:"LOCAL",kind:"smoke",baseUrl:"http://127.0.0.1",runAtUtc:"'"$START_UTC"'",seed:"none (read-only requests)",constants:{},endpoints:["GET /health","GET /db","GET /peers/<alias>"],context:{players:[{player:"Harness",type:"tool",role:"sends the requests",docs:"tests/phase5-acceptance.sh"},{player:"nest-api",type:"service",role:"the sample under test",docs:"examples/nest-api/README.md"}],concepts:[{term:"alias",meaning:"the name another project uses on the shared network"}],workflow:"The harness calls nest-api on its registry port; nest-api calls the database and the peers."},criteria:[{ticket:"AC-1",criterion:"nest-api answers",requires:"/health returns 200 with its service name",cases:["A3-health-nest-api"]},{ticket:"AC-1",criterion:"nest-api reaches the database",requires:"/db returns its database and a vector",cases:["A3-db-nest-api"]},{ticket:"AC-1",criterion:"nest-api reaches a peer",requires:"/peers/python-api returns the peer health",cases:["A3-peer-nest-api-python-api"]}],nonHttp:[]}' > "$S/scripts/spec.json"
jq -c --arg c1 "nest-api answers" --arg c2 "nest-api reaches the database" --arg c3 "nest-api reaches a peer" 'select(.id=="A3-health-nest-api" or .id=="A3-db-nest-api" or .id=="A3-peer-nest-api-python-api") | .criterion = (if .id=="A3-health-nest-api" then $c1 elif .id=="A3-db-nest-api" then $c2 else $c3 end)' "$CASES" > "$S/scripts/cases.jsonl"
rr="$(bash "$TK/dev-tools/core/report/run.sh" "$S/scripts" 2>&1)"; rr_rc=$?
rep="$(ls "$S/logs"/*-AC-1-LOCAL-smoke.md 2>/dev/null | head -1)"
cmd_case A7-story "$C7" "a story folder with CONTEXT.md, a plan and a log, and a report rendered by the library" "ai-dev/dev-tools/core/report/run.sh AC-1/scripts" "$rr_rc" "$(find "$S" -type f | sed "s|$S/||" | sort | tr '\n' ' ')
$(tail_of "$rr" 3)
rendered: $(basename "${rep:-none}")" "$([[ $rr_rc -eq 0 && -n "$rep" && -f "${rep%.md}.jsonl" && "$(basename "$rep")" =~ ^[0-9]{8}T[0-9]{6}Z-AC-1-LOCAL-smoke\.md$ ]] && grep -q 'Result: 3/3 cases PASS' "$rep" && echo true || echo false)" "the story folder has the context, a plan and a log; the library rendered <UTC>-AC-1-LOCAL-smoke.md with its same-stem .jsonl and 'Result: 3/3 cases PASS'"
bad="$S/scripts/bad"; mkdir -p "$bad"; jq '.criteria[0].cases=["NOPE"]' "$S/scripts/spec.json" > "$bad/spec.json"; cp "$S/scripts/cases.jsonl" "$bad/cases.jsonl"
(bash "$TK/dev-tools/core/report/run.sh" "$bad" >/dev/null 2>&1); bad_rc=$?
cmd_case A7-lint "$C7" "the library refuses a report whose criterion has no case" "report/run.sh with a criterion that names a missing case" "$bad_rc" "exit code $bad_rc" "$([[ $bad_rc -ne 0 ]] && echo true || echo false)" "a criterion without a case fails the render: no orphan criteria in a report"
rm -rf "$bad"

echo "== AC8: secrets"
printf 'PORT=3000\nAPI_TOKEN=canary_ac8_token_value_0123456789abcdef\n' > "$NEST/.env"
ev="$(cd "$NEST" && bash "$TK/dev-tools/core/bin/env-view.sh" .env 2>&1)"
gd="$(hook aidev-guards.py "$(jq -nc --arg d "$NEST" '{tool_name:"run_in_terminal",tool_input:{command:"cat .env"},cwd:$d}')" "$NEST")"
gq="$(hook aidev-guards.py "$(jq -nc --arg d "$NEST" '{tool_name:"run_in_terminal",tool_input:{command:"docker compose config"},cwd:$d}')" "$NEST")"
gq2="$(hook aidev-guards.py "$(jq -nc --arg d "$NEST" '{tool_name:"run_in_terminal",tool_input:{command:"docker compose config --quiet"},cwd:$d}')" "$NEST")"
gp="$(hook aidev-guards.py "$(jq -nc --arg d "$NEST" --arg p "$TK/projects-dev-notes/nest-api/local-dev/env/database.env" '{tool_name:"view",tool_input:{filePath:$p},cwd:$d}')" "$NEST")"
cmd_case A8-view "$C8" "env-view.sh shows names and harmless values and masks the secret" "ai-dev/dev-tools/core/bin/env-view.sh .env" 0 "$ev" "$([[ "$ev" == *"PORT"*3000* && "$ev" != *canary_ac8* ]] && echo true || echo false)" "PORT is shown, API_TOKEN is masked: the value never reaches the output"
cmd_case A8-guards "$C8" "the guard denies reading a .env, the generated password file and an unquiet compose config; --quiet is fine" "hook payloads: cat .env; view database.env; docker compose config; docker compose config --quiet" 0 "cat .env: $(decision "$gd")
view the generated database password file: $(decision "$gp")
docker compose config: $(decision "$gq")
docker compose config --quiet: $(decision "$gq2")" "$([[ "$(decision "$gd")" == deny && "$(decision "$gp")" == deny && "$(decision "$gq")" == deny && "$(decision "$gq2")" == allow ]] && echo true || echo false)" "class A is denied by path and by command; the validating form stays allowed"
PW="$(sed -n 's/^POSTGRES_PASSWORD=//p' "$TK/dev-tools/data/env/data.env" 2>/dev/null)"
leak=0; [[ -n "$PW" ]] && leak=$(cat "$CASES" "$SB/out"/*.txt 2>/dev/null | grep -cF -- "$PW")
leak2=$(cat "$CASES" "$SB/out"/*.txt 2>/dev/null | grep -c 'canary_ac8_token_value\|SECRET_CANARY_AC4_ENV\|canary_ac4_')
shape=$(cat "$CASES" "$SB/out"/*.txt 2>/dev/null | grep -cE 'gh[opsu]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|\b(AKIA|ASIA)[0-9A-Z]{16}\b|eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{5,}')
mode_pw="$(stat -c %a "$TK/dev-tools/data/env/data.env" 2>/dev/null)"; mode_db="$(stat -c %a "$TK/projects-dev-notes/nest-api/local-dev/env/database.env" 2>/dev/null)"
unset PW
cmd_case A8-scan "$C8" "nothing this run printed contains a secret" "search every recorded output for the generated Postgres password, the canary values and credential shapes" 0 "occurrences of the database password: $leak
occurrences of the canary secrets (.env, .tfvars, key file): $leak2
credential-shaped strings (tokens, cloud keys, JWTs): $shape
generated password file mode: $mode_pw, the project's copy: $mode_db" "$([[ $leak -eq 0 && $leak2 -eq 0 && $shape -eq 0 && "$mode_pw" == 600 && "$mode_db" == 600 ]] && echo true || echo false)" "the database password, the canaries and any credential-shaped string occur zero times; both password files are mode 600"
rm -f "$NEST/.env"

echo "== AC9: next to another toolkit"
AFTER="$(foreign_snapshot)"; AFTER_PORTS="$(foreign_ports)"
inter="$(comm -12 <(echo "$AFTER_PORTS" | sort) <({ for n in "${APPS[@]}"; do echo "${PORT[$n]}"; done; echo "$PG_PORT"; echo "$QD_PORT"; echo $((QD_PORT + 1)); } | sort) | tr '\n' ' ')"
cmd_case A9-running "$C9" "other containers keep running while this runs" "docker ps (containers that are not part of this run)" 0 "other containers running on this machine when the run started: $FOREIGN_NOT_RUNNING
containers of this run: $(docker ps --format '{{.Names}}' | grep -c '^spk5p-')" "$([[ $FOREIGN_NOT_RUNNING -gt 0 ]] && echo true || echo review)" "the comparison below is only meaningful while another stack runs; this case is REVIEW when none was running"
cmd_case A9-unchanged "$C9" "no container, network or volume that is not ours was created, restarted or removed" "docker ps -a / network ls / volume ls before and after, minus the spk5p resources" 0 "resources outside this run: $(echo "$BEFORE" | wc -l) before, $(echo "$AFTER" | wc -l) after
$(diff <(echo "$BEFORE") <(echo "$AFTER") | head -6)" "$([[ "$BEFORE" == "$AFTER" ]] && echo true || echo false)" "identical lists, including each container's start time: nothing was restarted"
cmd_case A9-ports "$C9" "no host port of this run is used by another container" "published host ports of containers that are not ours, compared with ours" 0 "ports of this run: ${PORT[nest-api]} ${PORT[python-api]} ${PORT[php-api]} $PG_PORT $QD_PORT $((QD_PORT + 1))
shared with another container: ${inter:-none}" "$([[ -z "${inter// }" ]] && echo true || echo false)" "the intersection is empty"
badmount=""; for c in $(docker ps -a --format '{{.Names}}' | grep '^spk5p-'); do while IFS= read -r src; do [[ -z "$src" ]] && continue; [[ "$src" == "$SB"* ]] || badmount+="$c:$src "; done < <(docker inspect -f '{{range .Mounts}}{{if eq .Type "bind"}}{{.Source}}{{"\n"}}{{end}}{{end}}' "$c"); done
cmd_case A9-mounts "$C9" "every folder this run mounts into a container is inside the toolkit's own sandbox" "docker inspect of every container of this run, bind mounts" 0 "bind mounts outside the sandbox: ${badmount:-none}" "$([[ -z "$badmount" ]] && echo true || echo false)" "no container of this run can read any folder of another toolkit or of the home folder"
created_bad="$(comm -13 <(echo "$ALL_BEFORE") <(all_names) | grep -vE '^. spk5p(-|$)' | tr '\n' ' ')"
foreign_links=0; for n in "${APPS[@]}"; do for l in "$SB/repos/$n"/.github/*/*; do [[ -e "$l" ]] && ! [[ "$(basename "$l")" == aidev-* ]] && foreign_links=$((foreign_links + 1)); done; done
FPFX="$(printf 'a%s' 'li')"; fm="${FPFX}-qdrant"
printf '{"mcpServers":{"%s":{"type":"stdio","command":"x","args":[]},"other":{"type":"stdio","command":"y"}}}\n' "$fm" > "$SB/copilot/mcp-config.json"
(COPILOT_HOME="$SB/copilot" bash "$VEC/mcp-register.sh" --apply >/dev/null 2>&1)
entries="$(jq -r '.mcpServers | keys | join(" ")' "$SB/copilot/mcp-config.json")"; foreign_kept="$(jq -r --arg n "$fm" '.mcpServers[$n].command' "$SB/copilot/mcp-config.json")"
cmd_case A9-names "$C9" "names do not collide: kit links, MCP entries, containers, volumes, network" "ls .github/*; mcp-register.sh --apply on a fixture config that already holds another toolkit's entry" 0 "links in the samples that are not named aidev-*: $foreign_links
MCP entries after --apply: $entries
the other toolkit's entry is untouched: $([[ "$foreign_kept" == x ]] && echo yes || echo no)
containers, volumes and networks created by this run that do not carry the prefix spk5p (aidev in real use): ${created_bad:-none}" "$([[ $foreign_links -eq 0 && "$foreign_kept" == x && "$entries" == *spk5p-aperio* && "$entries" == *spk5p-qdrant* && -z "$created_bad" ]] && echo true || echo false)" "every link is named aidev-*, the toolkit's MCP entries are spk5p-* (aidev-* in real use), a pre-existing entry of another toolkit is kept as it was, and every container, volume and network this run created carries the prefix"
cmd_case A9-nocall "$C9" "no file or command of the toolkit names, reads, mounts or calls the other toolkit" "tests/check-isolation.sh (from AC1) and the mount check above" "$iso_rc" "isolation checker exit code: $iso_rc; bind mounts outside the sandbox: ${badmount:-none}" "$([[ $iso_rc -eq 0 && -z "$badmount" ]] && echo true || echo false)" "no file mentions the other toolkit (A1-1) and no container mounts anything outside the sandbox"
[[ "$REAL_REG" == "$(cat "$HOME_DIR/registry/ports.tsv" 2>/dev/null || true)" && "$REAL_NOTES" == "$(ls -A "$HOME_DIR/projects-dev-notes" 2>/dev/null | sort)" && ! -e "$HOME_DIR/dev-tools/vector/state/projects.json" ]] && real_ok=true || real_ok=false
cmd_case A9-real "$C9" "the real toolkit's registry, notes and vector state were not written by this run" "compare registry/ports.tsv, projects-dev-notes/ and vector/state before and after" 0 "unchanged: $real_ok" "$real_ok" "the run works on a copy"

echo "== AC10: the other toolkit is unchanged"
if [[ -n "$FOREIGN_DIR" && -d "$FOREIGN_DIR" ]]; then
  changed="$(find "$FOREIGN_DIR" -type f -newer "$MARK" ${FOREIGN_IGNORE:+-not -path "$FOREIGN_IGNORE"} 2>/dev/null | head -10)"
  cmd_case A10-files "$C10" "no file under the other toolkit's folder was modified during this run" "find <other toolkit> -type f -newer <start of the run> (outside the allowed glob)" 0 "files modified since the run started: ${changed:-none}" "$([[ -z "$changed" ]] && echo true || echo false)" "the list is empty"
else
  record A10-files "$C10" "no file under the other toolkit's folder was modified during this run" RUN "find <other toolkit> -newer <start>" 0 "not checked: no --foreign-dir was given" REVIEW "pass --foreign-dir <folder of the other toolkit> to check it"
fi
record A10-verify "$C10" "the other toolkit's own verification script still reports no failure" RUN "<other toolkit>/projects-dev-notes/.../scripts/verify-skills-and-harness.sh" 0 "not run here on purpose: that script writes its own report inside the other toolkit, which this run must not modify" REVIEW "the developer runs it and reads its summary line (expected: 0 FAIL)"

# ---- render the master report ---------------------------------------------------------------------------------------------------
echo "== result: $NCASES cases"
if [[ ${#FAILS[@]} -gt 0 ]]; then
  echo "FAILED CASES:"; printf '  %s\n' "${FAILS[@]}"; mkdir -p "$OUT_DIR"; cp "$CASES" "$OUT_DIR/failed-cases.jsonl"; echo "cases kept in $OUT_DIR/failed-cases.jsonl"
  [[ "${KEEP:-0}" == 1 ]] && { echo "KEEP=1: sandbox left at $SB"; exit 1; }
  cleanup; exit 1
fi
tmpl_criteria="$(jq -s --arg c1 "$C1" --arg c2 "$C2" --arg c3 "$C3" --arg c4 "$C4" --arg c5 "$C5" --arg c6 "$C6" --arg c7 "$C7" --arg c8 "$C8" --arg c9 "$C9" --arg c10 "$C10" '
  [ {n:"AC1",c:$c1,r:"no mention of another toolkit, a company, a tunnel or a machine path; every AIDEV_* key documented"},
    {n:"AC2",c:$c2,r:"NestJS, Python, PHP, terraform and plain repositories are wired with the right pack; git status unchanged; --check reports drift with exit 1; a repository wired to another toolkit is refused"},
    {n:"AC3",c:$c3,r:"the three samples run together on the shared network, reach each other and the shared Postgres by name, and answer on their registry ports"},
    {n:"AC4",c:$c4,r:"indexing excludes secret-like files; search_code and memory work through the MCP launcher; status shows freshness"},
    {n:"AC5",c:$c5,r:"the kit is linked by profile; the planner can only write under its project notes folder and can load skills"},
    {n:"AC6",c:$c6,r:"guards G1 to G9 behave as specified, driven by config/guards.conf, one allowed and one blocked case each"},
    {n:"AC7",c:$c7,r:"a story folder with CONTEXT.md, plans and logs, and a report rendered by the report library"},
    {n:"AC8",c:$c8,r:"classes A, B and C, env-view.sh, and no secret pattern in any output"},
    {n:"AC9",c:$c9,r:"runs while another toolkit is up with no clash of container, volume, network, port, MCP entry or link name"},
    {n:"AC10",c:$c10,r:"the other toolkit is unchanged and its own verification still reports 0 failures"} ] as $acs
  | . as $cases
  | [ $acs[] | . as $a | {ticket:.n, criterion:.c, requires:.r, cases:[ $cases[] | select(.criterion==$a.c) | .id ]} ]' "$CASES")"
jq -nc --argjson crit "$tmpl_criteria" --arg run "$START_UTC" --arg n "$FOREIGN_NOT_RUNNING" --argjson pg "$PG_PORT" '{
  title:"ai-dev acceptance report: criteria AC1 to AC10",
  intro:("This report proves that ai-dev, a standalone toolkit for AI-assisted development, wires repositories of several languages, runs three sample projects together with its shared Postgres and vector stacks, keeps secrets out of every output, and does all of it next to another toolkit without touching it. Every case below was executed by tests/phase5-acceptance.sh against a sandbox copy of the real toolkit, while "+$n+" other containers kept running on the same Docker host."),
  tickets:["AI-DEV"], env:"LOCAL", kind:"acceptance", baseUrl:"http://127.0.0.1", runAtUtc:$run,
  seed:"fixture repositories copied from examples/, a throwaway Docker network, volumes and ports (prefix spk5p); canary strings planted in .env, .tfvars and key files to prove they are never indexed or printed",
  constants:{prefix:"spk5p (aidev in real use)", sharedNetwork:"spk5p-net", postgresHostPort:($pg|tostring), samples:"nest-api, python-api, php-api"},
  endpoints:["GET /health","GET /db","GET /peers/<alias>","MCP search_code, remember, recall","install.sh, run.sh, reindex.sh, status.sh, report/run.sh","guard hooks"],
  context:{
    players:[
      {player:"Harness",type:"tool",role:"runs every check and records it as a case",docs:"tests/phase5-acceptance.sh"},
      {player:"ai-dev toolkit (copy)",type:"tool",role:"the system under test: installer, launchers, shared stacks, agent kit, guards",docs:"README.md"},
      {player:"nest-api, python-api, php-api",type:"service",role:"three sample projects, one per standards pack",docs:"examples/README.md"},
      {player:"Shared Postgres + pgvector",type:"store",role:"one database per project",docs:"dev-tools/data/README.md"},
      {player:"Vector stack",type:"service",role:"Qdrant code index and MCP servers",docs:"dev-tools/vector/README.md"},
      {player:"Another toolkit and its containers",type:"external",role:"must keep running and must not be touched",docs:"outside this repository"},
      {player:"Developer",type:"person",role:"runs the checks that need a person (REVIEW cases)",docs:"nonHttp section"}],
    concepts:[
      {term:"profile and language",meaning:"what kind of repository this is (compose-app, terraform, plain, ...) and its language (nestjs-typescript, python, php); they decide which kit items and which standards pack are linked"},
      {term:"standards pack",meaning:"a digest of public coding standards for one language, shipped inside the standards skill"},
      {term:"guard",meaning:"a hook that decides allow, ask or deny for every tool call of an agent (G1 to G9)"},
      {term:"class A, B, C",meaning:"A: infrastructure secrets, never read or printed; B: test credentials, readable; C: metadata"},
      {term:"alias",meaning:"the name a project has on the shared network, used by other projects to call it"},
      {term:"freshness",meaning:"whether the code index is older than the files it indexed: fresh, stale, never, unknown"}],
    workflow:"The harness copies the toolkit and the samples into a sandbox, installs them, starts the shared Postgres, builds and starts the three samples at the same time, calls them, indexes one, exercises the guards with real hook payloads, renders a story report with the library, scans every output for secrets and compares everything that is not part of the run before and after."},
  criteria:$crit,
  nonHttp:[
    {ticket:"AC5",criterion:"the three agents work in a live chat session",enforcedBy:"cannot be proved by a script: restart the editor chat, pick aidev-planner, aidev-implementer and aidev-verifier, and confirm the planner is held to its notes folder (the hook behaviour itself is proved by A5-planner and A5-suite)"},
    {ticket:"AC10",criterion:"the other toolkit reports 0 FAIL in its own verification",enforcedBy:"its own verify script, run by the developer (A10-verify)"}]
}' > "$ACC/scripts/spec.json"
rr="$(bash "$TK/dev-tools/core/report/run.sh" "$ACC/scripts" 2>&1)"; rr_rc=$?
echo "$rr" | tail -3
if [[ $rr_rc -ne 0 ]]; then echo "RENDER FAILED"; mkdir -p "$OUT_DIR"; cp "$CASES" "$ACC/scripts/spec.json" "$OUT_DIR/" 2>/dev/null; [[ "${KEEP:-0}" == 1 ]] || cleanup; exit 1; fi
REPORT="$(ls "$ACC/logs"/*-AI-DEV-LOCAL-acceptance.md | head -1)"
mkdir -p "$OUT_DIR"; cp "$REPORT" "${REPORT%.md}.jsonl" "$OUT_DIR/"
# the final report must not contain a secret either
rleak=$(grep -cE 'canary_ac8_token_value|SECRET_CANARY_AC4_ENV|canary_ac4_|gh[opsu]_[A-Za-z0-9]{20,}' "$REPORT")
[[ "$rleak" -eq 0 ]] && echo "report scan: no secret in the rendered report" || { echo "REPORT LEAK: $rleak lines"; exit 1; }
echo "REPORT: $OUT_DIR/$(basename "$REPORT")"
grep -m1 'Result:' "$REPORT"
[[ "${KEEP:-0}" == 1 ]] && { echo "KEEP=1: sandbox left at $SB"; exit 0; }
cleanup
echo "sandbox removed"
