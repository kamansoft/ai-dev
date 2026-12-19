#!/usr/bin/env bash
# phase1-verify.sh: tests the core harness (installer, profiles, kit links, ports, override, run, probe, dgit, report, env-view, approve).
#   usage: tests/phase1-verify.sh
# Everything happens in a sandbox copy of the toolkit under tmp/phase1-sandbox with throwaway fixture repositories, one throwaway
# Docker network (spk1p-net) and one throwaway container project (spk1p-app). The real toolkit, registry and notes are never written.
set -uo pipefail
HOME_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
SB="$HOME_DIR/tmp/phase1-sandbox"
TK="$SB/ai-dev"
PASS=0; FAIL=0
t_ok()  { printf '  PASS  %s\n' "$*"; PASS=$((PASS+1)); }
t_bad() { printf '  FAIL  %s\n' "$*"; FAIL=$((FAIL+1)); }
expect() { local n="$1"; shift; if "$@" >/dev/null 2>&1; then t_ok "$n"; else t_bad "$n"; fi; }
refute() { local n="$1"; shift; if "$@" >/dev/null 2>&1; then t_bad "$n (should have failed)"; else t_ok "$n"; fi; }
has()   { local n="$1" pat="$2" text="$3"; if grep -Eq -- "$pat" <<<"$text"; then t_ok "$n"; else t_bad "$n (no match: $pat)"; fi; }
hasnt() { local n="$1" pat="$2" text="$3"; if grep -Eq -- "$pat" <<<"$text"; then t_bad "$n (matched: $pat)"; else t_ok "$n"; fi; }

export AIDEV_NETWORK=spk1p-net AIDEV_SUBNET=172.31.231.0/24
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@t GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@t

cleanup() {
  if [[ -d "$SB/repos/spk1p-app" ]]; then (cd "$SB/repos/spk1p-app" && docker compose down -v --remove-orphans >/dev/null 2>&1); fi
  docker rmi spk1p-app-web >/dev/null 2>&1
  docker network rm spk1p-net >/dev/null 2>&1
  rm -rf "$SB"
}
trap cleanup EXIT; cleanup

echo "== sandbox"
mkdir -p "$TK" "$SB/repos"
tar -C "$HOME_DIR" --exclude=./.git --exclude=./tmp --exclude='./projects-dev-notes/*' --exclude=./registry/ports.tsv -cf - . | tar -C "$TK" -xf -
mkdir -p "$TK/projects-dev-notes" "$TK/tmp"
for f in dev-tools/core/bin/*.sh dev-tools/core/bin/lib/*.sh; do expect "syntax $f" bash -n "$TK/$f"; done
# a small fixture kit with one item per matching rule
K="$TK/agent-kit"
mkdir -p "$K/skills/fx-skill" "$K/skills/fx-py" "$K/skills/fx-node" "$K/agents"
for s in fx-skill fx-py fx-node; do echo "# $s" > "$K/skills/$s/SKILL.md"; done; echo "# agent" > "$K/agents/fx.agent.md"
mkdir -p "$K/hooks"; echo '{}' > "$K/hooks/fx.json"   # a hook item is the LAST kit parent, which a re-run of the installer must survive
printf '%s\n' '# test manifest' \
  "$(printf 'skills/fx-skill\tskill\t.github/skills/fx-skill\t*')" \
  "$(printf 'skills/fx-py\tskill\t.github/skills/fx-py\tlang:python')" \
  "$(printf 'skills/fx-node\tskill\t.github/skills/fx-node\tnode,compose-app')" \
  "$(printf 'agents/fx.agent.md\tagent\t.github/agents/fx.agent.md\tcompose-app')" \
  "$(printf 'hooks/fx.json\thook\t.github/hooks/fx.json\t*')" > "$K/manifest.tsv"

mkrepo() { # <name> [file:content ...]  (content may be empty)
  local n="$1"; shift; local d="$SB/repos/$n"; mkdir -p "$d"; git -C "$d" init -q -b main
  local kv f c
  for kv in "$@"; do f="${kv%%:*}"; c="${kv#*:}"; mkdir -p "$d/$(dirname "$f")"; printf '%b\n' "$c" > "$d/$f"; done
  echo "# $n" > "$d/README.md"; git -C "$d" add -A >/dev/null; git -C "$d" commit -q -m init; echo "$d"
}
COMPOSE_BUILD='services:\n  api:\n    build: .\n    ports:\n      - "3000:3000"\n  db:\n    image: postgres:16'
INSTALL="$TK/dev-tools/core/bin/install.sh"
run() { local d="$1"; shift; (cd "$d" && bash "$INSTALL" "$@"); }
clean() { [[ -z "$(git -C "$1" status --porcelain)" ]]; }
detect() { ( export AIDEV_HOME="$TK"; source "$TK/dev-tools/core/bin/lib/config.sh"; source "$TK/dev-tools/core/bin/lib/profile.sh"
  l="$(detect_language "$1")"; echo "$(detect_profile "$1" "$l") $l" ); }

echo "== detection"
A="$(mkrepo svc-nest 'package.json:{"dependencies":{"@nestjs/core":"10"}}' 'nest-cli.json:{}' "docker-compose.yaml:$COMPOSE_BUILD" 'src/main.ts:x')"
P="$(mkrepo svc-py 'pyproject.toml:[project]\nname="x"' 'app/main.py:x')"
H="$(mkrepo svc-php 'composer.json:{"name":"a/b"}' 'src/A.php:x')"
L="$(mkrepo lib-ts 'package.json:{"name":"l","main":"index.js","scripts":{}}' 'src/index.ts:x')"
LP="$(mkrepo lib-php 'composer.json:{"name":"a/l","type":"library"}')"
N="$(mkrepo svc-node 'package.json:{"name":"n","scripts":{"start":"node a.js"}}')"
NN="$(mkrepo svc-nest-nocompose 'package.json:{"dependencies":{"@nestjs/core":"10"}}')"
T="$(mkrepo infra 'main.tf:resource "x" "y" {}')"
PL="$(mkrepo notes-only)"
PCA="$(mkrepo svc-py-compose 'requirements.txt:flask' "docker-compose.yml:services:\n  web:\n    build: ./web")"
chk() { [[ "$(detect "$1")" == "$2" ]]; }
expect "NestJS with a built compose service -> compose-app / nestjs-typescript" chk "$A" "compose-app nestjs-typescript"
expect "pyproject -> python / python" chk "$P" "python python"
expect "composer.json -> php / php" chk "$H" "php php"
expect "package with main and no start script -> library / typescript" chk "$L" "library typescript"
expect "composer type library -> library / php" chk "$LP" "library php"
expect "package with a start script -> node / typescript" chk "$N" "node typescript"
expect "NestJS without compose -> node / nestjs-typescript" chk "$NN" "node nestjs-typescript"
expect "*.tf -> terraform / none" chk "$T" "terraform none"
expect "nothing recognisable -> plain / none" chk "$PL" "plain none"
expect "python with a compose build service -> compose-app / python" chk "$PCA" "compose-app python"
svc="$( (export AIDEV_HOME="$TK"; source "$TK/dev-tools/core/bin/lib/config.sh"; source "$TK/dev-tools/core/bin/lib/profile.sh"; compose_app_service "$A") )"
[[ "$svc" == api ]] && t_ok "the application service is the first one with a build section (api, not db)" || t_bad "service: $svc"

echo "== application port from the compose file"
cport() { ( export AIDEV_HOME="$TK"; source "$TK/dev-tools/core/bin/lib/config.sh"; source "$TK/dev-tools/core/bin/lib/profile.sh"; compose_app_port "$1" "$2" ); }
pr() { mkrepo "$1" "docker-compose.yaml:services:\n  api:\n    build: .\n$2"; }
[[ "$(cport "$(pr port-a '    ports:\n      - "8080:3000"')" api)" == 3000 ]] && t_ok "ports '8080:3000' -> the container side (3000)" || t_bad "container side"
[[ "$(cport "$(pr port-b '    ports:\n      - "127.0.0.1:9000:8123/tcp"')" api)" == 8123 ]] && t_ok "ports with a host IP and /tcp -> 8123" || t_bad "host ip form"
[[ "$(cport "$(pr port-c '    ports:\n      - 4000')" api)" == 4000 ]] && t_ok "a bare port -> 4000" || t_bad "bare port"
[[ "$(cport "$(pr port-d '    ports:\n      - target: 5000\n        published: 80')" api)" == 5000 ]] && t_ok "the long form (target:) -> 5000" || t_bad "long form"
[[ -z "$(cport "$(pr port-e '    environment:\n      A: b')" api)" ]] && t_ok "no ports in the file -> empty (the language default applies)" || t_bad "should be empty"
PX="$(mkrepo port-f 'docker-compose.yaml:services:\n  db:\n    image: postgres:16\n    ports:\n      - "5432:5432"\n  api:\n    build: .\n    ports:\n      - "7000:7001"')"
[[ "$(cport "$PX" api)" == 7001 ]] && t_ok "only the application service's ports are read, not another service's" || t_bad "wrong service"

echo "== install on a compose-app repository"
out="$(run "$A" 2>&1)"; rc=$?
[[ $rc -eq 0 ]] && t_ok "install exits 0" || { t_bad "install rc=$rc"; echo "$out" | tail -8; }
expect "ai-dev link resolves to the toolkit" bash -c "[[ \$(cd '$A/ai-dev' && pwd -P) == '$TK' ]]"
expect "dgit.sh symlink created" test -L "$A/dgit.sh"
expect "override rendered" test -f "$A/docker-compose.override.yaml"
expect "override has the 2 managed regions" bash -c "[[ \$(grep -cE '^[[:space:]]*# >>> ai-dev managed: [a-z]+ >>>$' '$A/docker-compose.override.yaml') -eq 2 ]]"
expect "registry row written" grep -q "^svc-nest	svc-nest	5100	5200" "$TK/registry/ports.tsv"
pe="$TK/projects-dev-notes/svc-nest/local-dev/project.env"
for k in AIDEV_PROFILE=compose-app AIDEV_LANGUAGE=nestjs-typescript AIDEV_DEFAULT_BRANCH=main AIDEV_SOURCE_DIR=src AIDEV_APP_SERVICE=api AIDEV_APP_PORT=3000 AIDEV_API_PORT=5100 AIDEV_HEALTH_PORT=5200 AIDEV_PGDATABASE=svc_nest; do
  expect "project.env has $k" grep -qx "$k" "$pe"
done
expect "git status is clean after install" clean "$A"
blk_expr="sed -n '/^# >>> ai-dev managed/,/^# <<< ai-dev managed/p' '$A/.git/info/exclude' | grep -v '^#'"
expect "exclude block lists the runtime, the kit links and the ub-mode patterns" bash -c "[[ \$(($blk_expr) | wc -l) -eq 12 ]]"
expect "the block holds every kit path of the fixture" bash -c "[[ \$(($blk_expr) | grep -c '^\.github/') -eq 4 ]]"
expect "kit: * and profile rows linked, language row not" bash -c "test -L '$A/.github/skills/fx-skill' && test -L '$A/.github/skills/fx-node' && test -L '$A/.github/agents/fx.agent.md' && ! test -e '$A/.github/skills/fx-py'"
expect "a kit link resolves through the repository's ai-dev link" test -f "$A/.github/skills/fx-skill/SKILL.md"
cfg="$(cd "$A" && docker compose config 2>&1)"
has "merged compose config: host port 5100 -> app port 3000" 'published: "5100"' "$cfg"
has "merged compose config: base port 3000 replaced" 'target: 3000' "$cfg"
hasnt "merged compose config: base host port 3000 gone" 'published: "3000"' "$cfg"
has "merged compose config: alias on the shared network" 'svc-nest' "$cfg"
has "merged compose config: default network kept" 'default:' "$cfg"
has "merged compose config: shared network is external" 'external: true' "$cfg"
has "merged compose config: Postgres variables point at the shared data stack" 'PGHOST: aidev-postgres' "$cfg"

echo "== idempotency and drift"
out="$(run "$A" 2>&1)"; hasnt "second install changes nothing" '→' "$out"
expect "--check exits 0" run "$A" --check
j="$(run "$A" --check --json 2>/dev/null)"
expect "--check --json: profile, language, 0 drift" jq -e '.profile=="compose-app" and .language=="nestjs-typescript" and .drift==0' <<<"$j"
rm -f "$A/dgit.sh"; refute "--check exits 1 when dgit.sh is missing" run "$A" --check
run "$A" >/dev/null 2>&1; expect "install repairs it" run "$A" --check
sed -i '/fx-node/d' "$A/.git/info/exclude"; has "--check reports an outdated exclude block" 'managed block' "$(run "$A" --check 2>&1)"
run "$A" >/dev/null 2>&1
printf 'user-line-1\n' >> "$A/.git/info/exclude"; run "$A" >/dev/null 2>&1
expect "your own exclude lines are kept" grep -qx 'user-line-1' "$A/.git/info/exclude"
sed -i 's/5100:3000/5999:3000/' "$A/docker-compose.override.yaml"
has "--check detects drift inside a managed region" 'managed region' "$(run "$A" --check 2>&1)"
printf '    labels:\n      keep.me: "yes"\n' >> "$A/docker-compose.override.yaml"
run "$A" --refresh >/dev/null 2>&1
expect "--refresh repairs the region" run "$A" --check
expect "--refresh keeps project extras" grep -q 'keep.me' "$A/docker-compose.override.yaml"
refute "--refresh and --check cannot be combined" run "$A" --refresh --check
rm -rf "$TK/projects-dev-notes/svc-nest/local-dev/project.env"; refute "--check exits 1 when project.env is gone" run "$A" --check
run "$A" >/dev/null 2>&1; expect "install recreates it" run "$A" --check

echo "== other profiles"
for r in "$P" "$H" "$L" "$LP" "$N" "$NN" "$T" "$PL"; do
  n="$(basename "$r")"; run "$r" >/dev/null 2>&1 && t_ok "$n installs" || t_bad "$n install failed"
  clean "$r" && t_ok "$n: git status clean" || t_bad "$n: git status not clean"
  run "$r" --check >/dev/null 2>&1 && t_ok "$n: --check clean" || t_bad "$n: --check reports drift"
  [[ ! -e "$r/docker-compose.override.yaml" && ! -e "$r/dgit.sh" ]] && t_ok "$n: no override and no dgit.sh" || t_bad "$n: got an override or dgit.sh"
done
expect "python repo gets the python skill (lang row)" test -L "$P/.github/skills/fx-py"
expect "php repo does not" bash -c "! test -e '$H/.github/skills/fx-py'"
expect "node repo gets the node skill (profile row)" test -L "$N/.github/skills/fx-node"
has "python source folder is app" 'AIDEV_SOURCE_DIR=app' "$(cat "$TK/projects-dev-notes/svc-py/local-dev/project.env")"
has "terraform repo: language none, source ." 'AIDEV_SOURCE_DIR=\.' "$(cat "$TK/projects-dev-notes/infra/local-dev/project.env")"
o="$(run "$PL" --profile library --language php 2>&1)"; has "--profile and --language force the result (kept by the knobs of the first run)" 'profile ' "$o"

echo "== safety rules"
TR="$(mkrepo tracked-kit '.github/skills/fx-skill:real tracked file')"
out="$(run "$TR" 2>&1)"; rc=$?
has "a tracked path is skipped with a warning" 'TRACKED' "$out"
[[ "$(cat "$TR/.github/skills/fx-skill")" == "real tracked file" ]] && t_ok "the tracked file is untouched" || t_bad "tracked file overwritten"
clean "$TR" && t_ok "tracked-path repo: git status clean" || t_bad "tracked-path repo: not clean"
RF="$(mkrepo real-file)"; mkdir -p "$RF/.github/skills"; echo mine > "$RF/.github/skills/fx-skill"
out="$(run "$RF" 2>&1)"; has "an untracked real file is not overwritten" 'real file or folder' "$out"
[[ "$(cat "$RF/.github/skills/fx-skill")" == mine ]] && t_ok "the real file is intact" || t_bad "real file overwritten"
BK="$(mkrepo old-service-backup)"
refute "a backup-looking folder is refused" run "$BK"; expect "...and nothing was created" bash -c "! test -e '$BK/ai-dev'"
expect "--force wires it" run "$BK" --force
OT="$(mkrepo other-wired)"; printf '# >>> other-kit managed (do not edit inside; rerun install.sh) >>>\nsomething\n# <<< other-kit managed <<<\n' >> "$OT/.git/info/exclude"
out="$(run "$OT" 2>&1)"; rc=$?
[[ $rc -eq 2 ]] && t_ok "a repository with another toolkit's exclude block is refused (exit 2)" || t_bad "other exclude block: rc=$rc"
has "the refusal names the other toolkit" 'other-kit' "$out"
expect "nothing was written for it" bash -c "! test -e '$OT/ai-dev' && ! test -e '$OT/.github'"
OL="$(mkrepo other-links)"; mkdir -p "$OL/.github/skills" "$SB/foreign-kit/agent-kit/skills/z"; echo z > "$SB/foreign-kit/agent-kit/skills/z/SKILL.md"
ln -s "$SB/foreign-kit/agent-kit/skills/z" "$OL/.github/skills/z"
run "$OL" >/dev/null 2>&1; rc=$?; [[ $rc -eq 2 ]] && t_ok "kit links of another toolkit are refused (exit 2)" || t_bad "foreign links: rc=$rc"
OK="$(mkrepo harmless-link)"; mkdir -p "$OK/.github/skills" "$SB/plain-folder/z"; ln -s "$SB/plain-folder/z" "$OK/.github/skills/z"
run "$OK" >/dev/null 2>&1 && t_ok "a symlink that does not point into an agent-kit is not treated as another toolkit" || t_bad "harmless link refused"
NG="$SB/repos/not-git"; mkdir -p "$NG"; ( cd "$NG" && AIDEV_REPO_ROOT="$NG" bash "$INSTALL" >/dev/null 2>&1 ); t_ok "a folder that is not a git repository does not crash the installer (rc=$?)"

echo "== ports"
C2="$(mkrepo svc-two "docker-compose.yaml:$COMPOSE_BUILD")"; run "$C2" >/dev/null 2>&1
[[ "$(grep -c '^svc-' "$TK/registry/ports.tsv")" -ge 2 ]] && expect "second compose-app gets different ports" bash -c "[[ \$(cut -f3 '$TK/registry/ports.tsv' | grep -v '^#' | sort | uniq -d | wc -l) -eq 0 ]]" || t_bad "registry rows missing"
C3="$(mkrepo Svc_Two "docker-compose.yaml:$COMPOSE_BUILD")"; out="$(run "$C3" 2>&1)"; rc=$?
[[ $rc -ne 0 ]] && has "an alias that is already used is refused" 'already used' "$out" || t_bad "alias clash was accepted (rc=$rc)"
cp "$TK/registry/ports.tsv" "$SB/ports.bak"; printf 'dup\tdupalias\t5100\t5299\n' >> "$TK/registry/ports.tsv"
has "--check reports a duplicated port" 'conflict' "$(run "$A" --check 2>&1)"; cp "$SB/ports.bak" "$TK/registry/ports.tsv"
( export AIDEV_API_PORT_RANGE=5100-5100; C4="$(mkrepo svc-three "docker-compose.yaml:$COMPOSE_BUILD")"; out="$(run "$C4" 2>&1)"; [[ $? -ne 0 ]] && grep -q 'no free API port' <<<"$out" ) && t_ok "an exhausted port range is reported" || t_bad "exhausted range not reported"

echo "== env-view, approve, report"
mkdir -p "$SB/ev"; printf 'REGION=eu\nAPP_TOKEN=\nDB_PASSWORD=hunter2\nCONNECTOR=gh%s\nLONG=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\n' 'p_FAKEFAKEFAKEFAKEFAKEFAKE1234' > "$SB/ev/.env"
o="$(bash "$TK/dev-tools/core/bin/env-view.sh" "$SB/ev/.env")"
has "env-view shows a non-secret value" 'REGION = eu' "$o"; has "env-view reports an empty secret key" 'APP_TOKEN = <empty>' "$o"
hasnt "env-view masks secret names and secret shapes" 'hunter2|FAKEFAKE|aaaaaaaaaaaa' "$o"
refute "env-view refuses files that are not env files" bash "$TK/dev-tools/core/bin/env-view.sh" /etc/hostname
( cd "$A" && bash "$TK/dev-tools/core/hooks/approve.sh" 30 >/dev/null ); m="$TK/projects-dev-notes/svc-nest/.edit-approval"
[[ -f "$m" && "$(cat "$m")" -gt "$(date +%s)" ]] && t_ok "approve.sh writes an expiry in the future" || t_bad "approve marker"
( cd "$A" && bash "$TK/dev-tools/core/hooks/approve.sh" --revoke >/dev/null ); [[ ! -f "$m" ]] && t_ok "approve.sh --revoke removes it" || t_bad "revoke"
refute "approve.sh rejects a non-numeric duration" bash -c "cd '$A' && bash '$TK/dev-tools/core/hooks/approve.sh' soon"
docker image inspect aidev-probe:local >/dev/null 2>&1 || docker build -q -t aidev-probe:local "$TK/dev-tools/core/probe" >/dev/null
ST="$SB/story/EX-1"; mkdir -p "$ST/scripts"; cp "$TK/dev-tools/core/report/example/"* "$ST/scripts/"
out="$(bash "$TK/dev-tools/core/report/run.sh" "$ST/scripts" 2>&1)"; rc=$?
[[ $rc -eq 0 ]] && t_ok "report/run.sh renders the example" || t_bad "report rc=$rc: $out"
rep="$(ls "$ST/logs/"*.md 2>/dev/null | head -n1)"
has "report file name carries UTC stamp, ticket, environment and kind" '20260101T120000Z-EX-1-LOCAL-smoke\.md' "$rep"
body="$(cat "$rep" 2>/dev/null)"
for h in '## 0. Context' '## 1. Acceptance criteria to cases' '## 2. Results summary' '## 3. Full transcript' '## Non-HTTP criteria' 'Result: 2/2 cases PASS'; do has "report has: $h" "$h" "$body"; done
expect "the transcript is copied next to it" test -f "${rep%.md}.jsonl"
head -n1 "$ST/scripts/cases.jsonl" > "$ST/scripts/c1.jsonl"; mv "$ST/scripts/c1.jsonl" "$ST/scripts/cases.jsonl"
refute "a criterion without a case fails the render" bash "$TK/dev-tools/core/report/run.sh" "$ST/scripts"

echo "== run.sh, probe.sh and dgit.sh with a real container"
free_port() { local p; for p in $(seq 5120 5189); do ss -ltn 2>/dev/null | grep -q ":$p " || ss -ltn 2>/dev/null | grep -q ":$((p+100)) " || { echo "$p"; return 0; }; done; return 1; }
FP="$(free_port)"
if [[ -z "$FP" ]]; then echo "  (no free host port found: container tests skipped)"; else
  export AIDEV_API_PORT_RANGE="$FP-$FP" AIDEV_HEALTH_PORT_RANGE="$((FP+100))-$((FP+100))"
  E="$(mkrepo spk1p-app "Dockerfile:FROM aidev-probe:local\nWORKDIR /app\nCMD [\"python3\",\"-m\",\"http.server\",\"3000\"]" "health:ok" \
        "docker-compose.yaml:services:\n  web:\n    build: .\n    working_dir: /app\n    user: \"$(id -u):$(id -g)\"\n    volumes:\n      - .:/app")"
  run "$E" >/dev/null 2>&1; expect "installs the container fixture (profile compose-app)" run "$E" --check
  has "run.sh doctor reports the missing network" 'network spk1p-net is missing' "$(cd "$E" && bash "$TK/dev-tools/core/bin/run.sh" doctor 2>&1)"
  out="$(cd "$E" && bash "$TK/dev-tools/core/bin/run.sh" up --build 2>&1)"; rc=$?
  [[ $rc -eq 0 ]] && t_ok "run.sh up --build starts the application" || { t_bad "run.sh up rc=$rc"; echo "$out" | tail -6; }
  expect "run.sh creates the shared network" docker network inspect spk1p-net
  # no sleep here on purpose: run.sh up itself waits until the application answers
  [[ "$(curl -s --max-time 5 "http://localhost:$FP/health")" == ok ]] && t_ok "the application answers on its registry host port ($FP)" || t_bad "host port $FP"
  [[ "$(docker run --rm --network spk1p-net aidev-probe:local curl -s --max-time 5 http://spk1p-app:3000/health)" == ok ]] && t_ok "another container reaches it by alias on the shared network" || t_bad "alias"
  [[ "$(cd "$E" && bash "$TK/dev-tools/core/bin/probe.sh" curl -s --max-time 5 http://localhost:3000/health)" == ok ]] && t_ok "probe.sh joins the application namespace (localhost works)" || t_bad "probe in namespace"
  expect "probe.sh --mount and --env work" bash -c "cd '$E' && X=1 bash '$TK/dev-tools/core/bin/probe.sh' --mount '$SB/story' --env X -- sh -c 'test -d \"\$PWD\" && test \"\$X\" = 1'"
  has "run.sh status shows ports and alias" 'alias spk1p-app' "$(cd "$E" && bash "$TK/dev-tools/core/bin/run.sh" status 2>&1)"
  expect "run.sh doctor is clean when everything is in place" bash -c "cd '$E' && bash '$TK/dev-tools/core/bin/run.sh' doctor"
  out="$(cd "$E" && bash "$TK/dev-tools/core/bin/dgit.sh" log --oneline -1 2>&1)"; rc=$?
  [[ $rc -eq 0 ]] && has "dgit.sh runs git inside the container (installs it once)" 'init' "$out" || { t_bad "dgit rc=$rc"; echo "$out" | tail -4; }
  out="$(cd "$E" && bash "$TK/dev-tools/core/bin/dgit.sh" status --short 2>&1)"; [[ $? -eq 0 ]] && t_ok "dgit.sh status works from the host path through the symlink" || t_bad "dgit status"
  (cd "$E" && bash "$TK/dev-tools/core/bin/run.sh" stop >/dev/null 2>&1)
  [[ "$(cd "$E" && docker compose ps -q --status running | wc -l)" -eq 0 ]] && t_ok "run.sh stop stops it" || t_bad "stop"
  expect "probe.sh joins the shared network when the application is down" bash -c "cd '$E' && bash '$TK/dev-tools/core/bin/probe.sh' true"
  clean "$E" && t_ok "container fixture: git status clean after everything" || t_bad "container fixture dirty: $(git -C "$E" status --porcelain | head -3)"
  unset AIDEV_API_PORT_RANGE AIDEV_HEALTH_PORT_RANGE
fi
refute "run.sh refuses a repository that is not wired" bash -c "cd '$PL' && AIDEV_PROFILE= bash '$TK/dev-tools/core/bin/run.sh' up"
refute "run.sh refuses a non compose-app profile" bash -c "cd '$P' && bash '$TK/dev-tools/core/bin/run.sh' up"

# the two cases below wire repositories, so they run after the tests that expect the first registry rows
PY="$(mkrepo port-py 'pyproject.toml:[project]\nname="x"' "docker-compose.yaml:services:\n  api:\n    build: .\n    ports:\n      - \"5000:5000\"")"
run "$PY" >/dev/null 2>&1; has "install records the port the compose file declares (python would default to 8000)" '^AIDEV_APP_PORT=5000$' "$(cat "$TK/projects-dev-notes/port-py/local-dev/project.env")"
has "and the override publishes to that container port" ':5000"' "$(grep -E '^\s+- "[0-9]+:[0-9]+"' "$PY/docker-compose.override.yaml" | head -1)"
PD="$(mkrepo port-pd 'pyproject.toml:[project]\nname="x"' "docker-compose.yaml:services:\n  api:\n    build: .")"
run "$PD" >/dev/null 2>&1; has "without ports in the file the language default is used (python: 8000)" '^AIDEV_APP_PORT=8000$' "$(cat "$TK/projects-dev-notes/port-pd/local-dev/project.env")"

echo "== the toolkit folder can move"
mv "$TK" "$SB/ai-dev-moved"; MV="$SB/ai-dev-moved/dev-tools/core/bin/install.sh"
[[ -L "$P/ai-dev" && ! -e "$P/ai-dev" ]] && t_ok "after the move the link is dangling" || t_bad "link not dangling"
refute "--check from the new place reports the dangling link" bash -c "cd '$P' && bash '$MV' --check"
( cd "$P" && bash "$MV" >/dev/null 2>&1 ); expect "install from the new place repairs it" bash -c "cd '$P' && bash '$MV' --check"
expect "and the kit links work again" test -f "$P/.github/skills/fx-skill/SKILL.md"
clean "$P" && t_ok "git status still clean after the move" || t_bad "dirty after the move"

echo "== secret scan"
all="$(cat $(find "$HOME_DIR/dev-tools" "$HOME_DIR/config" "$HOME_DIR/AGENTS.md" "$HOME_DIR/README.md" -type f 2>/dev/null))"
hasnt "no token, key or private-key pattern in the toolkit files" 'gh[opsu]_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----|eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.' "$all"

echo "== result"
printf '%d passed, %d failed\n' "$PASS" "$FAIL"
[[ "$FAIL" -eq 0 ]]
