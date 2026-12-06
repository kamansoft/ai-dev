#!/usr/bin/env bash
# phase7-quality.sh: tests the workbench and the ub-mode quality tools on the sample projects (nest-api, python-api).
#   usage: tests/phase7-quality.sh          (PHASE7_KEEP=1 keeps the sandbox, images and volumes for debugging)
# Everything happens in a sandbox copy of the toolkit under tmp/phase7-sandbox, with fixture repositories copied from examples/,
# a throwaway workbench image and tools volume (spk7-*) and throwaway application images. Nothing of the real toolkit, registry or
# notes is written, and the examples themselves are never changed. The first run builds the tools volume (about 2-3 minutes).
set -uo pipefail
HOME_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
SB="$HOME_DIR/tmp/phase7-sandbox"
TK="$SB/ai-dev"
PASS=0; FAIL=0
t_ok()  { printf '  PASS  %s\n' "$*"; PASS=$((PASS+1)); }
t_bad() { printf '  FAIL  %s\n' "$*"; FAIL=$((FAIL+1)); }
expect() { local n="$1"; shift; if "$@" >/dev/null 2>&1; then t_ok "$n"; else t_bad "$n"; fi; }

export AIDEV_NETWORK=spk7-net AIDEV_SUBNET=172.31.237.0/24
export AIDEV_WORKBENCH_IMAGE=spk7-workbench:local AIDEV_WORKBENCH_VOLUME=spk7-workbench-tools AIDEV_PROBE_IMAGE=spk7-workbench:local
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@t GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@t
EXAMPLES=(nest-api python-api)

cleanup() {
  local e
  for e in "${EXAMPLES[@]}"; do
    docker rmi "spk7-$e-api" >/dev/null 2>&1
    docker volume rm "aidev-ub-node-spk7-$e" >/dev/null 2>&1
  done
  docker volume rm spk7-workbench-tools >/dev/null 2>&1
  docker rmi spk7-workbench:local >/dev/null 2>&1
  docker network rm spk7-net >/dev/null 2>&1
  rm -rf "$SB"
}
trap '[[ -n "${PHASE7_KEEP:-}" ]] || cleanup' EXIT; cleanup

echo "== sandbox"
mkdir -p "$TK" "$SB/repos"
tar -C "$HOME_DIR" --exclude=./.git --exclude=./tmp --exclude='./projects-dev-notes/*' --exclude=./registry/ports.tsv -cf - . | tar -C "$TK" -xf -
mkdir -p "$TK/projects-dev-notes" "$TK/tmp"
UB="$TK/dev-tools/workbench/bin/ub.sh"
for f in "$UB" "$TK"/dev-tools/workbench/bin/wb-init* "$TK"/dev-tools/workbench/lib/*.sh; do expect "syntax ${f#"$TK"/}" bash -n "$f"; done

echo "== workbench image and tools volume"
expect "ub.sh init --uml (fills the throwaway volume)" bash "$UB" init --uml
img_mb="$(docker image inspect -f '{{.Size}}' spk7-workbench:local 2>/dev/null | awk '{print int($1/1048576)}')"
if [[ -n "$img_mb" && "$img_mb" -lt 300 ]]; then t_ok "workbench image is minimal (${img_mb} MB)"; else t_bad "workbench image size ${img_mb:-?} MB"; fi
for i in node:24-alpine python:3.13-slim; do
  expect "tools launcher runs in $i" docker run --rm -v spk7-workbench-tools:/opt/ub:ro "$i" /opt/ub/bin/crapper --help
done

for e in "${EXAMPLES[@]}"; do
  echo "== $e"
  R="$SB/repos/spk7-$e"; cp -R "$HOME_DIR/examples/$e" "$R"
  git -C "$R" init -q -b main
  mapfile -t files < <(cd "$R" && git ls-files -o --exclude-standard)
  git -C "$R" add -- "${files[@]}" >/dev/null; git -C "$R" commit -q -m init
  expect "install.sh wires it" bash -c "cd '$R' && bash '$TK/dev-tools/core/bin/install.sh'"
  st="$TK/projects-dev-notes/spk7-$e/local-dev/project.env"
  expect "UB_* knobs in project.env" grep -q '^UB_TEST_CMD=' "$st"
  expect "exclude block hides .metrics/" grep -qx '.metrics/' "$R/.git/info/exclude"
  expect "ub compose file rendered" test -s "$R/docker-compose.override.ub.yaml"
  expect "git status clean after install" bash -c "[[ -z \$(git -C '$R' status --porcelain) ]]"
  expect "application image builds (docker compose build)" bash -c "cd '$R' && docker compose -f docker-compose.yaml build -q"
  expect "ub.sh crap (application image, LCOV present)" bash -c "cd '$R' && bash '$UB' crap"
  expect "crap.edn written" test -s "$R/.metrics/crap.edn"
  expect "ub.sh dry (workbench)" bash -c "cd '$R' && bash '$UB' dry"
  rc=0; (cd "$R" && bash "$UB" mutate) >"$SB/$e-mutate.txt" 2>&1 || rc=$?
  if [[ "$rc" -eq 0 || "$rc" -eq 3 ]] && grep -qE '^Total' "$SB/$e-mutate.txt"; then t_ok "ub.sh mutate ran (exit $rc, $(grep -E '^Total' "$SB/$e-mutate.txt" | tr -s ' '))"
  else t_bad "ub.sh mutate (exit $rc): $(tail -3 "$SB/$e-mutate.txt" | tr '\n' ' ')"; fi
  lang="$( [[ $e == python-api ]] && echo python || echo typescript )"
  pol="$SB/$e.policy.edn"
  if [[ $e == python-api ]]; then echo '{:title "python-api" :prefix "python_api" :lang :python :src "src" :hierarchical true}' > "$pol"
  else echo '{:title "nest-api" :prefix "api" :sources [{:lang :typescript :root "src" :prefix "api"}] :hierarchical true}' > "$pol"; fi
  expect "ub.sh uml ir ($lang, read-only scan)" bash -c "cd '$R' && bash '$UB' uml ir --policy '$pol' --out '$SB/uml-$e'"
  expect "ub.sh uml render --metrics" bash -c "cd '$R' && bash '$UB' uml render --ir '$SB/uml-$e/$e.edn' --metrics --out '$SB/uml-$e/c.md' && grep -q -- '-->' '$SB/uml-$e/c.md'"
  expect "git status clean after every tool" bash -c "[[ -z \$(git -C '$R' status --porcelain) ]]"
done

echo "== result"
echo "$PASS passed, $FAIL failed"
[[ $FAIL -eq 0 ]]
