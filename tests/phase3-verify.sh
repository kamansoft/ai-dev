#!/usr/bin/env bash
# phase3-verify.sh: tests the vector stack (Qdrant + MCP servers): workspace roots, the register tool, indexing with exclusions, freshness,
# search, per-project scoping and aperio memory.
#   usage: tests/phase3-verify.sh            KEEP=1 leaves the sandbox and the stack running for inspection
# Everything happens in a sandbox copy of the toolkit under tmp/phase3-sandbox with throwaway names (prefix spk3p, its own network, ports,
# volumes, fixture repositories and a fixture MCP config file). The image spk3p-vector:local is kept between runs (a build takes minutes);
# remove it with: docker rmi spk3p-vector:local. The real toolkit, registry, notes and MCP config are asserted untouched.
# Needs host Ollama with the embedding model for the indexing and search checks; without it those are reported as SKIP, not PASS.
set -uo pipefail
HOME_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
SB="$HOME_DIR/tmp/phase3-sandbox"
TK="$SB/ai-dev"
VEC="$TK/dev-tools/vector/bin"
PASS=0; FAIL=0; SKIP=0
t_ok()  { printf '  PASS  %s\n' "$*"; PASS=$((PASS+1)); }
t_bad() { printf '  FAIL  %s\n' "$*"; FAIL=$((FAIL+1)); }
t_skip() { printf '  SKIP  %s\n' "$*"; SKIP=$((SKIP+1)); }
expect() { local n="$1"; shift; if "$@" >/dev/null 2>&1; then t_ok "$n"; else t_bad "$n"; fi; }
refute() { local n="$1"; shift; if "$@" >/dev/null 2>&1; then t_bad "$n (should have failed)"; else t_ok "$n"; fi; }
has()   { local n="$1" pat="$2" text="$3"; if grep -Eq -- "$pat" <<<"$text"; then t_ok "$n"; else t_bad "$n (no match: $pat)"; fi; }
hasnt() { local n="$1" pat="$2" text="$3"; if grep -Eq -- "$pat" <<<"$text"; then t_bad "$n (matched: $pat)"; else t_ok "$n"; fi; }

port_free() { ! ss -ltn 2>/dev/null | grep -q ":$1 "; }
pick_ports() { local p; for p in $(seq 27500 27800); do port_free "$p" && port_free $((p+1)) && { echo "$p"; return 0; }; done; return 1; }
BASE="$(pick_ports)" || { echo "no free port pair"; exit 1; }
export AIDEV_PREFIX=spk3p AIDEV_NETWORK=spk3p-net AIDEV_SUBNET=172.31.233.0/24 AIDEV_QDRANT_HTTP_PORT="$BASE" AIDEV_QDRANT_GRPC_PORT=$((BASE+1))
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@t GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@t
unset AIDEV_WORKSPACE_ROOTS AIDEV_PROJECT AIDEV_REPO_ROOT AIDEV_HOME
QURL="http://127.0.0.1:$BASE"
OTHER='([a]li|aidev)-'   # a foreign prefix plus this toolkit's own default prefix: neither may change (written so it does not match itself)
FOREIGN="$(printf 'a%s' 'li')-qdrant"

snapshot() { { docker ps -a --format '{{.ID}} {{.Names}}' | grep -E " $OTHER" || true; docker network ls --format 'net {{.Name}}' | grep -E " $OTHER" || true
  docker volume ls --format 'vol {{.Name}}' | grep -E " $OTHER" || true; } | sort; }
BEFORE="$(snapshot)"
REAL_REG="$(cat "$HOME_DIR/registry/ports.tsv" 2>/dev/null || true)"
REAL_NOTES="$(ls -A "$HOME_DIR/projects-dev-notes" 2>/dev/null | sort)"
REAL_MCP="${COPILOT_HOME:-$HOME/.copilot}/mcp-config.json"
REAL_MCP_META="$(stat -c '%Y %s' "$REAL_MCP" 2>/dev/null || echo none)"

cleanup() {
  [[ "${KEEP:-0}" == 1 && "${IN_TRAP:-0}" == 1 ]] && return
  docker compose -p spk3p-vector -f "$SB/ai-dev/dev-tools/vector/docker-compose.vector.yml" down -v --remove-orphans >/dev/null 2>&1
  docker rm -f spk3p-vector >/dev/null 2>&1
  docker volume rm spk3p-qdrant-storage spk3p-aperio-data spk3p-aperio-cache >/dev/null 2>&1
  docker network rm spk3p-net >/dev/null 2>&1
  rm -rf "$SB"
}
trap 'IN_TRAP=1; cleanup' EXIT; IN_TRAP=0; cleanup

echo "== sandbox"
mkdir -p "$TK" "$SB/ws" "$SB/copilot"
tar -C "$HOME_DIR" --exclude=./.git --exclude=./tmp --exclude='./projects-dev-notes/*' --exclude=./registry/ports.tsv -cf - . | tar -C "$TK" -xf -
mkdir -p "$TK/projects-dev-notes" "$TK/tmp"; : > "$TK/agent-kit/manifest.tsv"
for f in "$TK"/dev-tools/vector/bin/*.sh "$TK"/dev-tools/vector/mcp/mcp-call "$TK"/dev-tools/vector/mcp/mcp-qdrant "$TK"/dev-tools/vector/mcp/mcp-better-qdrant "$TK"/dev-tools/vector/mcp/mcp-aperio "$TK"/dev-tools/vector/mcp/index-project; do expect "syntax ${f#$TK/}" bash -n "$f"; done
expect "the compose file is valid" bash -c "cd '$TK' && AIDEV_NOTES_DIR=/tmp docker compose -f dev-tools/vector/docker-compose.vector.yml config --quiet"
expect "the image is built (spk3p-vector:local)" docker image inspect spk3p-vector:local

mkrepo() { local d="$SB/ws/$1"; mkdir -p "$d/src"; git -C "$d" init -q -b main
  printf 'export function zebraQuartzHealthProbe(): string {\n  return "ok";\n}\n' > "$d/src/health.ts"
  printf 'export function billingLedgerTotal(items: number[]): number {\n  return items.reduce((a, b) => a + b, 0);\n}\n' > "$d/src/billing.ts"
  printf 'SECRET_CANARY_ENV_91823=abc\n' > "$d/src/.env"
  printf 'canary_tfvars_77412 = "x"\n' > "$d/src/prod.tfvars"
  printf 'header %s\ncanary_pem_30417\n' "$(printf 'BEGIN %s' 'KEY-MATERIAL')" > "$d/src/server.pem"
  printf 'canary_extra_exclude_66021 internal only\n' > "$d/src/internal-notes.txt"
  echo "# $1" > "$d/README.md"; git -C "$d" add -A >/dev/null; git -C "$d" commit -q -m init; echo "$d"; }
R="$(mkrepo fx-app)"; R2="$(mkrepo fx-other)"; U="$(mkrepo fx-unwired)"
rm -f "$R/src/billing.ts" "$R2/src/health.ts"   # each project owns different code, so scoping can be told apart
export AIDEV_API_PORT_RANGE="$((BASE+3))-$((BASE+3))" AIDEV_HEALTH_PORT_RANGE="$((BASE+103))-$((BASE+103))"
INSTALL="$TK/dev-tools/core/bin/install.sh"
(cd "$R" && bash "$INSTALL" >/dev/null 2>&1); (cd "$R2" && bash "$INSTALL" >/dev/null 2>&1)
expect "fixtures are wired" bash -c "cd '$R' && bash '$INSTALL' --check"
PE="$TK/projects-dev-notes/fx-app/local-dev/project.env"
printf 'canary_notes_55119 story note that must never be indexed\n' > "$TK/projects-dev-notes/fx-app/story-note.md"
printf 'AIDEV_INDEX_EXCLUDES_EXTRA=internal-notes.txt\n' >> "$PE"
refute "the unwired fixture has no notes folder" test -e "$TK/projects-dev-notes/fx-unwired"
OLLAMA_OK=false
curl -sf --max-time 3 "http://127.0.0.1:${AIDEV_OLLAMA_PORT:-11434}/api/tags" | jq -e '.models[] | select(.name=="nomic-embed-text:v1.5")' >/dev/null 2>&1 && OLLAMA_OK=true
$OLLAMA_OK && t_ok "host Ollama has the embedding model (indexing tests will run)" || t_skip "host Ollama or its embedding model is missing: indexing and search checks are skipped"

echo "== workspace root safety"
refusal() { ( cd "$TK" && bash -c "source '$TK/dev-tools/vector/bin/lib.sh'; vs_root_refusal '$1'" ); }
for p in / /home /tmp /etc /usr/lib /var/lib "$HOME" "$(dirname "$HOME")"; do [[ -n "$(refusal "$p")" ]] && t_ok "root '$p' is refused" || t_bad "root '$p' accepted"; done
[[ -z "$(refusal "$SB/ws")" ]] && t_ok "a project folder is accepted" || t_bad "project folder refused"
out="$(cd "$R" && AIDEV_WORKSPACE_ROOTS="$HOME" bash "$VEC/up.sh" 2>&1)"; rc=$?
[[ $rc -ne 0 ]] && has "up.sh refuses a configured root that contains the home folder" 'refused' "$out" || t_bad "up.sh accepted \$HOME as a root"
refute "and nothing was created (no network)" docker network inspect spk3p-net
refute "up.sh refuses a root that does not exist" bash -c "cd '$R' && AIDEV_WORKSPACE_ROOTS=/nonexistent-root-xyz bash '$VEC/up.sh'"
refute "reindex.sh refuses while the stack is down" bash -c "cd '$R' && bash '$VEC/reindex.sh'"
refute "mcp-launch.sh refuses while the stack is down" bash -c "cd '$R' && bash '$VEC/mcp-launch.sh' qdrant"
refute "mcp-launch.sh refuses an unwired repository" bash -c "cd '$U' && bash '$VEC/mcp-launch.sh' qdrant"
refute "mcp-launch.sh refuses an unknown server" bash -c "cd '$R' && bash '$VEC/mcp-launch.sh' nope"
refute "down.sh --volumes without --yes is refused" bash "$VEC/down.sh" --volumes
refute "reset.sh --all without --yes is refused" bash "$VEC/reset.sh" --all
st="$(bash "$VEC/status.sh" 2>&1)"; has "status works with nothing running" 'container +: spk3p-vector not running' "$st"
has "status --json works with nothing running" '"running":false' "$(bash "$VEC/status.sh" --json 2>&1 | tr -d ' \n')"

echo "== the register tool (fixture config only)"
export COPILOT_HOME="$SB/copilot"; MC="$COPILOT_HOME/mcp-config.json"
reg() { bash "$VEC/mcp-register.sh" "$@"; }
refute "--check fails when there is no config file" reg --check
printf '{"mcpServers":{"%s":{"type":"stdio","command":"x","args":[]},"other":{"type":"stdio","command":"y","env":{"TOKEN":"CANARY_TOKEN_55231"}}}}\n' "$FOREIGN" > "$MC"
out="$(reg --apply 2>&1)"; rc=$?
[[ $rc -eq 0 ]] && t_ok "--apply succeeds" || { t_bad "--apply rc=$rc"; echo "$out"; }
hasnt "its output never shows the file's credentials" 'CANARY_TOKEN_55231' "$out"
expect "--check is clean afterwards" reg --check
expect "the entries are spk3p-qdrant, -better-qdrant, -aperio" bash -c "jq -e '.mcpServers | has(\"spk3p-qdrant\") and has(\"spk3p-better-qdrant\") and has(\"spk3p-aperio\")' '$MC'"
expect "another toolkit's entry is untouched" bash -c "jq -e --arg n '$FOREIGN' '.mcpServers[\$n].command==\"x\"' '$MC'"
expect "a third-party entry and its token are untouched" bash -c "jq -e '.mcpServers.other.env.TOKEN==\"CANARY_TOKEN_55231\"' '$MC'"
[[ "$(stat -c %a "$MC")" == 600 ]] && t_ok "the config file is mode 600" || t_bad "config mode"
expect "a backup was made" bash -c "ls '$MC'.bak-* >/dev/null"
expect "the launcher path in the entry exists and is executable" bash -c "test -x \"\$(jq -r '.mcpServers[\"spk3p-qdrant\"].command' '$MC')\""
ap="$(jq -c '.mcpServers["spk3p-aperio"].tools' "$MC")"
hasnt "the aperio entry hides the script and fetch tools" 'run_python_script|run_node_script|fetch_url|db_' "$ap"
has "but exposes memory, wiki and notes-file tools" 'remember.*wiki_write.*write_file' "$ap"
jq '.mcpServers["spk3p-qdrant"].args=["wrong"]' "$MC" > "$MC.t" && mv "$MC.t" "$MC"
refute "--check reports a changed entry" reg --check
expect "--apply repairs it" reg --apply
expect "--check is clean again" reg --check
refute "--remove refuses an entry of another toolkit" reg --remove "$FOREIGN"
expect "--remove deletes one of ours" reg --remove spk3p-better-qdrant
refute "and it is gone" bash -c "jq -e '.mcpServers | has(\"spk3p-better-qdrant\")' '$MC'"
printf 'not json' > "$MC"; refute "--apply refuses a file that is not JSON" reg --apply
rm -f "$MC" "$MC".bak-*
unset COPILOT_HOME

echo "== up"
out="$(cd "$R" && bash "$VEC/up.sh" 2>&1)"; rc=$?
[[ $rc -eq 0 ]] && t_ok "up.sh starts the stack" || { t_bad "up.sh rc=$rc"; echo "$out" | tail -12; }
expect "the shared network was created" docker network inspect spk3p-net
expect "the container is healthy" bash -c "[[ \$(docker inspect -f '{{.State.Health.Status}}' spk3p-vector) == healthy ]]"
expect "Qdrant answers on the host port" curl -sf --max-time 5 "$QURL/healthz"
expect "Qdrant is bound to the loopback only" bash -c "docker port spk3p-vector 6333/tcp | grep -q '^127.0.0.1:$BASE'"
refute "and not to all interfaces" bash -c "docker port spk3p-vector 6333/tcp | grep -q '^0.0.0.0'"
expect "other containers reach it by name on the shared network" docker run --rm --network spk3p-net --entrypoint curl spk3p-vector:local -sf --max-time 5 http://spk3p-vector:6333/healthz
mounts="$(docker inspect -f '{{range .Mounts}}{{.Destination}} rw={{.RW}}{{"\n"}}{{end}}' spk3p-vector)"
has "the parent folder of the repository is mounted at the same path, read-only" "^$SB/ws rw=false$" "$mounts"
has "the notes folder is mounted read-write at /notes" '^/notes rw=true$' "$mounts"
refute "the container cannot write into the workspace" docker exec spk3p-vector sh -c "touch '$R/x'"
refute "the home folder of the host is not visible in the container" docker exec spk3p-vector test -e "$HOME/.ssh"
refute "the sibling of the workspace is not visible either" docker exec spk3p-vector test -e "$SB/ai-dev"
id1="$(docker inspect -f '{{.Id}}' spk3p-vector)"; (cd "$R" && bash "$VEC/up.sh" >/dev/null 2>&1)
[[ "$id1" == "$(docker inspect -f '{{.Id}}' spk3p-vector)" ]] && t_ok "a second up.sh keeps the same container" || t_bad "container recreated"
$OLLAMA_OK && expect "Ollama is reachable from the container" docker exec spk3p-vector curl -sf --max-time 5 -o /dev/null "http://host.docker.internal:11434/api/tags"
js="$(bash "$VEC/status.sh" --json 2>&1 | tr -d ' \n')"
has "status --json: running, Qdrant reachable, the workspace readable" "\"running\":true.*\"reachable\":true.*$SB/ws" "$js"

echo "== launcher and servers"
hs='{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"t","version":"1"}}}'
out="$(printf '%s\n' "$hs" | (cd "$R" && timeout 90 bash "$VEC/mcp-launch.sh" qdrant 2>/dev/null))"
has "mcp-launch.sh qdrant from the repository answers the MCP handshake" '"serverInfo"' "$out"
out="$(printf '%s\n' "$hs" | (cd "$R" && timeout 90 bash "$VEC/mcp-launch.sh" better-qdrant 2>/dev/null))"
has "mcp-launch.sh better-qdrant answers the MCP handshake" '"serverInfo"' "$out"
tools="$(cd "$R" && bash "$VEC/call.sh" qdrant --list 2>&1)"
has "call.sh lists the code search tools" '"search_code"' "$tools"
has "and the indexing tool" '"index_codebase"' "$tools"
refute "call.sh refuses an unwired project" bash -c "cd '$U' && bash '$VEC/call.sh' qdrant --list"

echo "== indexing"
refute "reindex.sh refuses a folder outside the readable roots" bash -c "cd '$R' && bash '$VEC/reindex.sh' --path '$SB'"
refute "reindex.sh refuses /etc" bash -c "cd '$R' && bash '$VEC/reindex.sh' --path /etc"
refute "reindex.sh refuses a repository that is not wired" bash -c "cd '$U' && bash '$VEC/reindex.sh'"
if $OLLAMA_OK; then
  out="$(cd "$R" && bash "$VEC/reindex.sh" 2>&1)"; rc=$?
  [[ $rc -eq 0 ]] && t_ok "reindex.sh indexes the repository" || { t_bad "reindex rc=$rc"; echo "$out" | tail -8; }
  has "its collection is named <prefix>-<project>" 'spk3p-fx-app' "$(curl -s "$QURL/collections" | jq -r '.result.collections[].name')"
  pts="$(curl -s "$QURL/collections/spk3p-fx-app" | jq -r '.result.points_count')"
  [[ "${pts:-0}" -gt 0 ]] && t_ok "it holds points ($pts)" || t_bad "no points"
  dump="$(curl -s -X POST "$QURL/collections/spk3p-fx-app/points/scroll" -H 'content-type: application/json' -d '{"limit":2000,"with_payload":true}')"
  has "the legitimate code is indexed" 'zebraQuartzHealthProbe' "$dump"
  hasnt "the .env canary is not indexed" 'SECRET_CANARY_ENV_91823' "$dump"
  hasnt "the .tfvars canary is not indexed" 'canary_tfvars_77412' "$dump"
  hasnt "the key file canary is not indexed" 'canary_pem_30417' "$dump"
  hasnt "the project's own extra exclusion works" 'canary_extra_exclude_66021' "$dump"
  hasnt "the notes behind the ai-dev link are not indexed" 'canary_notes_55119' "$dump"
  hasnt "the other project's code is not in this collection" 'billingLedgerTotal' "$dump"
  refute "the other project has no collection yet" bash -c "curl -s '$QURL/collections' | jq -e '.result.collections[] | select(.name==\"spk3p-fx-other\")'"
  expect "the registry records the project" bash -c "jq -e '.[\"fx-app\"].collection==\"spk3p-fx-app\"' '$TK/dev-tools/vector/state/projects.json'"
  js="$(bash "$VEC/status.sh" --json 2>&1 | tr -d ' \n')"; has "status --json: fresh right after indexing" '"freshness":"fresh"' "$js"
  sleep 1.2; echo "// edit" >> "$R/src/health.ts"
  js="$(bash "$VEC/status.sh" --json 2>&1 | tr -d ' \n')"; has "status --json: stale after a file changed" '"freshness":"stale".*"filesChangedSinceIndex":1' "$js"
  has "status text shows it too" 'stale' "$(bash "$VEC/status.sh" 2>&1)"
  (cd "$R" && bash "$VEC/reindex.sh" >/dev/null 2>&1); js="$(bash "$VEC/status.sh" --json 2>&1 | tr -d ' \n')"; has "a new reindex makes it fresh again" '"freshness":"fresh"' "$js"
  out="$(cd "$R" && bash "$VEC/call.sh" qdrant search_code "{\"path\":\"$R\",\"query\":\"zebraQuartzHealthProbe health check\",\"limit\":3}" 2>&1)"; rc=$?
  [[ $rc -eq 0 ]] && has "search_code finds the function through the MCP server" 'health\.ts|zebraQuartzHealthProbe' "$out" || { t_bad "search_code rc=$rc"; echo "$out" | head -5; }
  hasnt "and does not return the excluded canaries" 'SECRET_CANARY_ENV_91823|canary_tfvars_77412|canary_pem_30417' "$out"
  (cd "$R2" && bash "$VEC/reindex.sh" >/dev/null 2>&1)
  has "a second project gets its own collection" 'spk3p-fx-other' "$(curl -s "$QURL/collections" | jq -r '.result.collections[].name')"
  dump2="$(curl -s -X POST "$QURL/collections/spk3p-fx-other/points/scroll" -H 'content-type: application/json' -d '{"limit":2000,"with_payload":true}')"
  has "the second collection has the second project's code" 'billingLedgerTotal' "$dump2"
  has "status text lists the collections" 'spk3p-fx-app' "$(bash "$VEC/status.sh" 2>&1)"
else
  t_skip "indexing, exclusions, freshness and search (no embedding model)"
fi

echo "== aperio memory and notes scope"
AP() { local p="$1"; shift; (cd "$p" && bash "$VEC/call.sh" aperio "$@" 2>&1); }
tools="$(AP "$R" --list)"
has "aperio starts and lists its tools" '"remember"' "$tools"
out="$(AP "$R" remember '{"title":"zebra decision","content":"We chose quartz caching for the zebra service on purpose.","type":"decision"}')"
has "remember saves a memory" 'Memory saved' "$out"
has "recall finds it again" 'zebra decision' "$(AP "$R" recall '{"query":"quartz caching zebra service"}')"
hasnt "another project does not see it (private database per project)" 'zebra decision' "$(AP "$R2" recall '{"query":"quartz caching zebra service"}')"
expect "each project has its own aperio database file" bash -c "docker exec spk3p-vector sh -c 'test -s /data/aperio/fx-app/aperio.db && test -s /data/aperio/fx-other/aperio.db'"
has "aperio reads a file inside the project's notes" 'canary_notes_55119' "$(AP "$R" read_file '{"path":"/notes/fx-app/story-note.md"}')"
has "aperio refuses to read the repository's source" 'not allowed' "$(AP "$R" read_file "{\"path\":\"$R/src/health.ts\"}")"
has "and its .env files" 'not allowed' "$(AP "$R" read_file "{\"path\":\"$R/src/.env\"}")"
has "and the notes of another project" 'not allowed' "$(AP "$R" read_file '{"path":"/notes/fx-other/local-dev/project.env"}')"
has "aperio writes a file in the project's notes" 'Created' "$(AP "$R" write_file '{"path":"/notes/fx-app/written-by-aperio.md","content":"hello"}')"
expect "and it appears in the notes folder on the host" test -s "$TK/projects-dev-notes/fx-app/written-by-aperio.md"
has "aperio refuses to write into the repository" 'not allowed' "$(AP "$R" write_file "{\"path\":\"$R/evil.txt\",\"content\":\"x\"}")"
refute "and nothing was written there" test -e "$R/evil.txt"
has "aperio refuses to write into another project's notes" 'not allowed' "$(AP "$R" write_file '{"path":"/notes/fx-other/evil.md","content":"x"}')"
refute "and nothing was written there either" test -e "$TK/projects-dev-notes/fx-other/evil.md"

echo "== reset"
refute "reset.sh --memory without --yes is refused" bash -c "cd '$R2' && bash '$VEC/reset.sh' --memory"
expect "reset.sh --memory --yes deletes only that project's aperio memory" bash -c "cd '$R2' && bash '$VEC/reset.sh' --memory --yes"
refute "fx-other's memory is gone" docker exec spk3p-vector test -e /data/aperio/fx-other
expect "fx-app's memory is still there" docker exec spk3p-vector test -s /data/aperio/fx-app/aperio.db
if $OLLAMA_OK; then
  (cd "$R2" && bash "$VEC/reset.sh" >/dev/null 2>&1)
  refute "reset.sh deletes only the current project's collection" bash -c "curl -s '$QURL/collections' | jq -e '.result.collections[] | select(.name==\"spk3p-fx-other\")'"
  has "and the other project's collection is still there" 'spk3p-fx-app' "$(curl -s "$QURL/collections" | jq -r '.result.collections[].name')"
  expect "reset.sh --all --yes removes every project collection" bash "$VEC/reset.sh" --all --yes
  [[ "$(curl -s "$QURL/collections" | jq '.result.collections | length')" == 0 ]] && t_ok "no collection is left" || t_bad "collections left"
fi

echo "== down"
expect "down.sh stops the stack" bash "$VEC/down.sh"
refute "the container is gone" docker inspect spk3p-vector
expect "the volumes are kept" docker volume inspect spk3p-qdrant-storage
expect "down.sh --volumes --yes works" bash "$VEC/down.sh" --volumes --yes
refute "and the volumes are deleted" docker volume inspect spk3p-qdrant-storage

echo "== secret scan"
all="$(cat $(find "$HOME_DIR/dev-tools/vector" "$HOME_DIR/config" -type f ! -path '*/state/*' 2>/dev/null))"
hasnt "no token in the stack files" 'ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}' "$all"

[[ "${KEEP:-0}" == 1 ]] && { echo "== KEEP=1: sandbox left at $SB"; echo "$PASS passed, $FAIL failed, $SKIP skipped"; exit 0; }
cleanup
echo "== isolation"
AFTER="$(snapshot)"
[[ "$BEFORE" == "$AFTER" ]] && t_ok "no container, network or volume of the toolkit's default prefix or of a foreign prefix changed" || { t_bad "docker resources changed"; diff <(echo "$BEFORE") <(echo "$AFTER"); }
[[ "$REAL_REG" == "$(cat "$HOME_DIR/registry/ports.tsv" 2>/dev/null || true)" ]] && t_ok "the real port registry is untouched" || t_bad "real registry changed"
[[ "$REAL_NOTES" == "$(ls -A "$HOME_DIR/projects-dev-notes" 2>/dev/null | sort)" ]] && t_ok "the real notes folder is untouched" || t_bad "real notes changed"
[[ "$REAL_MCP_META" == "$(stat -c '%Y %s' "$REAL_MCP" 2>/dev/null || echo none)" ]] && t_ok "the real MCP config file was not modified" || t_bad "real MCP config changed"
[[ ! -e "$HOME_DIR/dev-tools/vector/state/projects.json" && ! -e "$HOME_DIR/dev-tools/vector/state/compose.roots.yml" ]] && t_ok "the real toolkit has no vector state" || t_bad "real vector state written"
refute "the sandbox is gone" test -e "$SB"
echo "== result"
echo "$PASS passed, $FAIL failed, $SKIP skipped"
[[ $FAIL -eq 0 ]]
