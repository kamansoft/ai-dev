#!/usr/bin/env bash
# phase6-docs.sh: tests the documentation by following it. A reader with no context must be able to wire a sample from the README alone.
#   usage: tests/phase6-docs.sh
# 1. every file path that README.md and docs/*.md mention exists;
# 2. the five commands of README.md ("Wire a repository in 5 commands") are extracted from between their markers and executed exactly
#    as written, in a sandbox (only the placeholders /path/to/ai-dev and ~/projects are replaced), and the last one answers;
# 3. the claims the adoption guide makes about the result hold (the rendered configuration is there and is not excluded, the machine
#    state is excluded, the CLI reports no drift);
# 4. the guide's "Remove ai-dev from a repository" step is executed, leaves nothing behind, and the repository can be wired again.
# Everything runs under tmp/phase6-sandbox with throwaway names (prefix spk6p); no Docker resource outside that prefix is touched.
set -uo pipefail
HOME_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
SB="$HOME_DIR/tmp/phase6-sandbox"; TK="$SB/ai-dev"; REPO="$SB/fakehome/projects/python-api"
PASS=0; FAIL=0
t_ok()  { printf '  PASS  %s\n' "$*"; PASS=$((PASS+1)); }
t_bad() { printf '  FAIL  %s\n' "$*"; FAIL=$((FAIL+1)); }
expect() { local n="$1"; shift; if "$@" >/dev/null 2>&1; then t_ok "$n"; else t_bad "$n"; fi; }
refute() { local n="$1"; shift; if "$@" >/dev/null 2>&1; then t_bad "$n (should have failed)"; else t_ok "$n"; fi; }
has()   { local n="$1" pat="$2" text="$3"; if grep -Eq -- "$pat" <<<"$text"; then t_ok "$n"; else t_bad "$n (no match: $pat)"; fi; }

port_free() { ! ss -ltn 2>/dev/null | grep -q ":$1 "; }
pick() { local p; for p in $(seq "$1" $(($1 + 300))); do port_free "$p" && { echo "$p"; return 0; }; done; return 1; }
PG="$(pick 28500)"; API="$(pick 5500)"; HEALTH="$(pick 5600)"
export AIDEV_PREFIX=spk6p AIDEV_NETWORK=spk6p-net AIDEV_SUBNET=172.31.236.0/24 AIDEV_POSTGRES_PORT="$PG"
export AIDEV_API_PORT_RANGE="$API-$API" AIDEV_HEALTH_PORT_RANGE="$HEALTH-$HEALTH"
export COMPOSE_PROJECT_NAME=spk6p-python-api      # so a real project of the same name can never be touched
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@t GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@t
unset AIDEV_WORKSPACE_ROOTS AIDEV_PROJECT AIDEV_REPO_ROOT AIDEV_HOME
README="$HOME_DIR/README.md"

cleanup() {
  [[ -d "$REPO" ]] && (cd "$REPO" && docker compose down -v --rmi local --remove-orphans >/dev/null 2>&1)
  [[ -f "$TK/dev-tools/data/docker-compose.data.yml" ]] && docker compose -p spk6p-data -f "$TK/dev-tools/data/docker-compose.data.yml" --profile redis --profile dynamodb down -v --remove-orphans >/dev/null 2>&1
  docker rm -f spk6p-postgres >/dev/null 2>&1; docker volume rm spk6p-pgdata >/dev/null 2>&1; docker network rm spk6p-net >/dev/null 2>&1
  rm -rf "$SB"
}
trap cleanup EXIT; cleanup

echo "== every path the documents mention exists"
missing=0
while IFS= read -r f; do
  while IFS= read -r p; do
    p="${p%.}"; [[ "$p" == *.local.* ]] && continue   # optional machine-local files: documented, created by the user
    [[ -e "$HOME_DIR/$p" ]] || { t_bad "$(basename "$f") mentions $p, which does not exist"; missing=1; }
  done < <(grep -oE '\b(dev-tools|agent-kit|config|tests|docs|examples)/[A-Za-z0-9_./-]+\.(sh|py|md|env|conf|tsv|json|yml|yaml|txt)\b' "$f" | sort -u)
done < <(ls "$README" "$HOME_DIR"/docs/*.md)
[[ $missing -eq 0 ]] && t_ok "all file paths in README.md and docs/*.md resolve"
expect "the README carries the walkthrough markers" bash -c "grep -q 'walkthrough:start' '$README' && grep -q 'walkthrough:end' '$README'"

echo "== the five commands, exactly as written"
mkdir -p "$TK" "$SB/fakehome/projects"
tar -C "$HOME_DIR" --exclude=./.git --exclude=./tmp --exclude='./projects-dev-notes/*' --exclude=./registry/ports.tsv -cf - . | tar -C "$TK" -xf -
mkdir -p "$TK/projects-dev-notes" "$TK/tmp"
script="$SB/walkthrough.sh"
sed -n '/walkthrough:start/,/walkthrough:end/p' "$README" | sed -n '/^```bash$/,/^```$/p' | sed '1d;$d' \
  | sed -e "s|/path/to/ai-dev|$TK|g" -e "s|~/projects|$SB/fakehome/projects|g" > "$script"
n="$(grep -c . "$script")"
[[ "$n" -eq 5 ]] && t_ok "the block holds five commands" || t_bad "the block holds $n lines, not five"
HOME_FAKE="$SB/fakehome"
out="$(HOME="$HOME_FAKE" bash -e "$script" 2>&1)"; rc=$?
[[ $rc -eq 0 ]] && t_ok "all five commands succeed" || { t_bad "the walkthrough failed (exit $rc)"; echo "$out" | tail -15; }
has "the last command answers with the database of the project and a vector (it reached aidev-postgres by name)" '"database": ?"python_api".*"vector": ?"\[1,2,3\]"' "$(tail -n 3 <<<"$out" | tr -d '\n')"

echo "== what the guide says happened"
expect "ai-dev is a real folder, not a link to the toolkit" test -d "$REPO/ai-dev"
refute "ai-dev is not a symlink" test -L "$REPO/ai-dev"
for item in .github/agents/aidev-planner.agent.md .github/skills/aidev-story-workflow/SKILL.md .github/instructions/aidev-python.instructions.md .github/hooks/aidev-guards.json .mcp.json AGENTS.md; do
  [[ -f "$REPO/$item" ]] && t_ok "$item was rendered" || t_bad "$item is missing"
  git -C "$REPO" check-ignore -q "$item" && t_bad "$item is excluded (the guide says it is committed)" || t_ok "$item is not excluded"
done
for item in ai-dev/backups/ ai-dev/local-dev/ ai-dev/config/ai-dev.local.env; do
  git -C "$REPO" check-ignore -q "$item" && t_ok "$item is excluded (machine state)" || t_bad "$item is not excluded"
done
expect "the lock file is there" test -f "$REPO/ai-dev/install.lock.json"
expect "the runtime descriptor records the toolkit" bash -c "grep -q '^toolkit=' '$REPO/ai-dev/VERSION'"
expect "the notes folder exists outside the repository" test -f "$TK/projects-dev-notes/python-api/local-dev/project.env"
expect "ai-dev verify reports no drift" bash -c "cd '$REPO' && '$TK/dev-tools/core/bin/ai-dev' verify"
expect "install.sh --check exits 0" bash -c "cd '$REPO' && '$TK/dev-tools/core/bin/install.sh' --check"
has "run.sh status shows the container with its host port and alias" "alias python-api" "$(cd "$REPO" && bash ./ai-dev/dev-tools/core/bin/run.sh status 2>&1)"
refute "the guide's blocked command: docker compose config is denied by the guard" bash -c "[[ \$(printf '%s' '{\"toolName\":\"run_in_terminal\",\"toolArgs\":{\"command\":\"docker compose config\"},\"cwd\":\"$REPO\"}' | python3 '$REPO/ai-dev/hooks/aidev-guards.py' --dialect copilot | jq -r .permissionDecision) != deny ]]"

echo "== the guide's step to remove ai-dev"
(cd "$REPO" && docker compose down >/dev/null 2>&1; "$TK/dev-tools/core/bin/ai-dev" uninstall --yes >/dev/null 2>&1)
left="$(find "$REPO" -path "$REPO/.git" -prune -o \( -name 'aidev-*' -o -name '.mcp.json' \) -print | head -3)"
[[ -z "$left" ]] && t_ok "no rendered artifact is left in the repository" || t_bad "left behind: $left"
[[ ! -e "$REPO/dgit.sh" ]] && t_ok "the dangling dgit.sh link is gone" || t_bad "dgit.sh is still there"
[[ -f "$REPO/docker-compose.override.yaml" ]] && t_ok "the compose override is kept (it may hold project extras)" || t_bad "the compose override was removed"
! grep -q 'ai-dev:backups' "$REPO/.gitignore" && t_ok "the managed block is gone from .gitignore" || t_bad "block still there"
rm -f "$REPO/docker-compose.override.yaml" "$REPO/docker-compose.override.ub.yaml"
[[ -z "$(git -C "$REPO" status --porcelain)" ]] && t_ok "git status is empty after the harness wiring is removed too" || t_bad "git status after removal: $(git -C "$REPO" status --porcelain | head -3)"
expect "the project's notes were kept (the toolkit never deletes stories)" test -d "$TK/projects-dev-notes/python-api"
(cd "$REPO" && "$TK/dev-tools/core/bin/ai-dev" init --yes --tools copilot >/dev/null 2>&1 && "$TK/dev-tools/core/bin/install.sh" >/dev/null 2>&1)
expect "the repository can be wired again" bash -c "cd '$REPO' && '$TK/dev-tools/core/bin/ai-dev' verify"
expect "and install.sh --check is clean" bash -c "cd '$REPO' && '$TK/dev-tools/core/bin/install.sh' --check"

echo "== result"
echo "$PASS passed, $FAIL failed"
[[ $FAIL -eq 0 ]]
