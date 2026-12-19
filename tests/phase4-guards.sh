#!/usr/bin/env bash
# phase4-guards.sh: tests the guard hooks (aidev-guards.py G1-G9 and aidev-planner-guard.py) with real hook payloads.
#   usage: tests/phase4-guards.sh
# A sandbox copy of the toolkit and a fixture repository are built under tmp/phase4-sandbox; the hooks run with AIDEV_HOME pointing at the
# copy, so config/guards.conf and projects-dev-notes are the sandbox's. Nothing outside tmp/ is touched and no Docker is needed.
# Strings that a guard would refuse to read in this very file (a token, a review command) are built from parts.
set -uo pipefail
HOME_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
SB="$HOME_DIR/tmp/phase4-sandbox"
TK="$SB/ai-dev"
R="$SB/ws/app"
GUARD="$TK/dev-tools/core/hooks/aidev-guards.py"
PLANNER="$TK/dev-tools/core/hooks/aidev-planner-guard.py"
NOTES="$TK/projects-dev-notes"
PASS=0; FAIL=0
t_ok()  { printf '  PASS  %s\n' "$*"; PASS=$((PASS+1)); }
t_bad() { printf '  FAIL  %s\n' "$*"; FAIL=$((FAIL+1)); }
trap 'rm -rf "$SB"' EXIT; rm -rf "$SB"

hook() { printf '%s' "$2" | AIDEV_HOME="$TK" python3 "$1" 2>/dev/null; }
hook_dialect() { printf '%s' "$3" | AIDEV_HOME="$TK" python3 "$1" --dialect "$2" 2>/dev/null; }
decision() { jq -r '.hookSpecificOutput.permissionDecision // "none"' <<<"$1" 2>/dev/null; }
reason() { jq -r '.hookSpecificOutput.permissionDecisionReason // .systemMessage // ""' <<<"$1" 2>/dev/null; }
dialect_decision() {
  local dialect="$1" out="$2"
  case "$dialect" in
    copilot) jq -r '.permissionDecision // "none"' <<<"$out" 2>/dev/null ;;
    cursor) jq -r '.permission // "none"' <<<"$out" 2>/dev/null ;;
    antigravity|plugin-json) jq -r '.decision // "none"' <<<"$out" 2>/dev/null ;;
    *) jq -r '.hookSpecificOutput.permissionDecision // "none"' <<<"$out" 2>/dev/null ;;
  esac
}
dialect_reason() {
  local dialect="$1" out="$2"
  case "$dialect" in
    copilot) jq -r '.permissionDecisionReason // ""' <<<"$out" 2>/dev/null ;;
    cursor) jq -r '.user_message // ""' <<<"$out" 2>/dev/null ;;
    antigravity|plugin-json) jq -r '.reason // ""' <<<"$out" 2>/dev/null ;;
    *) jq -r '.hookSpecificOutput.permissionDecisionReason // ""' <<<"$out" 2>/dev/null ;;
  esac
}
# chk <name> <hook> <expected decision> <reason regex or -> <payload>
chk() {
  local n="$1" h="$2" want="$3" rx="$4" p="$5" out got why
  out="$(hook "$h" "$p")"; got="$(decision "$out")"; why="$(reason "$out")"
  if [[ "$got" == "$want" ]] && { [[ "$rx" == - ]] || grep -Eq -- "$rx" <<<"$why"; }; then t_ok "$n -> $got"; else t_bad "$n (wanted $want ${rx}; got $got: $why)"; fi
}
B() { jq -nc --arg c "$1" --arg d "$R" '{tool_name:"run_in_terminal",tool_input:{command:$c},cwd:$d}'; }                    # a command (VS Code shape)
E() { jq -nc --arg t "$1" --arg p "$2" --arg d "$R" '{tool_name:$t,tool_input:{filePath:$p,content:"x"},cwd:$d}'; }       # a file tool
T() { jq -nc --arg t "$1" --arg d "$R" '{tool_name:$t,tool_input:{},cwd:$d}'; }                                          # a tool without arguments
G() { jq -nc --arg t "$1" --arg d "$R" '{tool_name:$t,tool_input:{owner:"o",repo:"r"},cwd:$d}'; }                        # an MCP tool

echo "== sandbox"
mkdir -p "$TK" "$R/src" "$SB/ws/other"
tar -C "$HOME_DIR" --exclude=./.git --exclude=./tmp --exclude='./projects-dev-notes/*' -cf - . | tar -C "$TK" -xf -
mkdir -p "$NOTES/app/local-dev/env" "$NOTES/app/EX-1/plans" "$NOTES/other/EX-9"
printf 'AIDEV_DEFAULT_BRANCH=trunk\n' > "$NOTES/app/local-dev/project.env"
: > "$NOTES/app/EX-1/EX-1.md"; : > "$NOTES/other/EX-9/EX-9.md"; : > "$NOTES/app/local-dev/env/database.env"
git -C "$R" init -q -b main; ln -s "$TK" "$R/ai-dev"
for f in src/main.ts src/app.service.ts docker-compose.yaml .env .env.example; do : > "$R/$f"; done
: > "$R/server.pem"; : > "$R/prod.tfvars"
for f in "$GUARD" "$PLANNER"; do python3 -c "import ast,sys; ast.parse(open(sys.argv[1]).read())" "$f" && t_ok "syntax $(basename "$f")" || t_bad "syntax $f"; done
TOKEN="$(printf 'gh%s_%s' p "$(printf 'a%.0s' $(seq 1 36))")"            # a token-shaped value
REVIEW="$(printf 'gh co%s re%s' pilot view)"                              # the review command

echo "== G1 approval for source edits"
chk "source edit without approval" "$GUARD" ask G1 "$(E edit_file "$R/src/main.ts")"
chk "the same through the Copilot CLI tool name" "$GUARD" ask G1 "$(E edit "$R/src/main.ts")"
chk "creating a source file without approval" "$GUARD" ask G1 "$(E create_file "$R/src/new.ts")"
chk ".git/info/exclude needs no approval" "$GUARD" allow - "$(E edit_file "$R/.git/info/exclude")"
chk "the agent cannot write the approval marker" "$GUARD" deny G1 "$(E create_file "$NOTES/app/.edit-approval")"
(cd "$R" && AIDEV_HOME="$TK" bash "$TK/dev-tools/core/hooks/approve.sh" 60 >/dev/null 2>&1)
chk "source edit inside the approval window" "$GUARD" allow - "$(E edit_file "$R/src/main.ts")"
echo $(( $(date +%s) - 10 )) > "$NOTES/app/.edit-approval"
chk "an expired approval asks again" "$GUARD" ask G1 "$(E edit_file "$R/src/main.ts")"
(cd "$R" && AIDEV_HOME="$TK" bash "$TK/dev-tools/core/hooks/approve.sh" 60 >/dev/null 2>&1)
(cd "$R" && AIDEV_HOME="$TK" bash "$TK/dev-tools/core/hooks/approve.sh" --revoke >/dev/null 2>&1)
chk "a revoked approval asks again" "$GUARD" ask G1 "$(E edit_file "$R/src/main.ts")"
(cd "$R" && AIDEV_HOME="$TK" bash "$TK/dev-tools/core/hooks/approve.sh" 60 >/dev/null 2>&1)

echo "== G7 and G5 scope (approval granted)"
chk "base compose file needs a yes" "$GUARD" ask G7 "$(E edit_file "$R/docker-compose.yaml")"
chk "an own notes file is free" "$GUARD" allow - "$(E create_file "$NOTES/app/EX-1/CONTEXT.md")"
chk "an own notes file through the ai-dev link is free" "$GUARD" allow - "$(E create_file "$R/ai-dev/projects-dev-notes/app/EX-1/plans/01-x.md")"
chk "another project's notes need a yes" "$GUARD" ask G7 "$(E create_file "$NOTES/other/EX-9/CONTEXT.md")"
chk "the human-owned story file is never edited" "$GUARD" deny G5 "$(E edit_file "$NOTES/app/EX-1/EX-1.md")"
chk "the shared toolkit needs a yes" "$GUARD" ask G7 "$(E edit_file "$TK/config/ai-dev.env")"
chk "the shared toolkit through the link needs a yes" "$GUARD" ask G7 "$(E edit_file "$R/ai-dev/config/ai-dev.env")"
printf 'protected src/main.ts\nask src/app.service.ts\nsecret secrets/*\n' > "$TK/config/guards.local.conf"
chk "a protected file (guards.local.conf) is never modified" "$GUARD" deny G5 "$(E edit_file "$R/src/main.ts")"
chk "an 'ask' entry from guards.local.conf" "$GUARD" ask G7 "$(E edit_file "$R/src/app.service.ts")"
chk "a 'secret' entry from guards.local.conf" "$GUARD" deny G2 "$(E view "$R/secrets/key.json")"
: > "$TK/config/guards.local.conf"
chk "a docker stop needs a yes" "$GUARD" ask G7 "$(B 'docker stop some-container')"
chk "docker compose down needs a yes" "$GUARD" ask G7 "$(B 'docker compose down')"

echo "== G2 class-A secrets"
for pth in .env .env.local server.pem prod.tfvars; do chk "reading $pth" "$GUARD" deny G2 "$(E view "$R/$pth")"; done
chk "an .env.example file is fine" "$GUARD" allow - "$(E view "$R/.env.example")"
chk "the SSH folder" "$GUARD" deny G2 "$(E view "$HOME/.ssh/config")"
chk "the cloud credentials folder" "$GUARD" deny G2 "$(E view "$HOME/.aws/credentials")"
chk "the MCP user config" "$GUARD" deny G2 "$(E view "$HOME/.copilot/mcp-config.json")"
chk "the project's generated database password" "$GUARD" deny G2 "$(E view "$NOTES/app/local-dev/env/database.env")"
chk "the data stack's generated password" "$GUARD" deny G2 "$(E view "$TK/dev-tools/data/env/data.env")"
chk "editing a key file" "$GUARD" deny G2 "$(E edit_file "$R/server.pem")"
chk "cat .env" "$GUARD" deny G2 "$(B 'cat .env')"
chk "grep inside the generated password folder" "$GUARD" deny G2 "$(B 'grep x ai-dev/projects-dev-notes/app/local-dev/env/database.env')"
chk "printenv" "$GUARD" deny G2 "$(B 'printenv')"
chk "env" "$GUARD" deny G2 "$(B 'env')"
chk "echo of a password variable" "$GUARD" deny G2 "$(B 'echo $DB_PASSWORD')"
chk "printenv inside a container" "$GUARD" deny G2 "$(B 'docker exec web printenv')"
chk "env inside a compose service" "$GUARD" deny G2 "$(B 'docker compose exec web env')"
chk "docker inspect of the environment" "$GUARD" deny G2 "$(B "docker inspect -f '{{.Config.Env}}' web")"
chk "docker compose config prints env_file values" "$GUARD" deny G2 "$(B 'docker compose config')"
chk "docker compose config --quiet is fine" "$GUARD" allow - "$(B 'docker compose config --quiet')"
chk "the GitHub token" "$GUARD" deny G2 "$(B 'gh auth token')"
chk "the MCP register tool opens the user config" "$GUARD" deny G2 "$(B 'ai-dev/dev-tools/vector/bin/mcp-register.sh --check')"
chk "env-view.sh is the allowed way to look at .env" "$GUARD" allow - "$(B 'ai-dev/dev-tools/core/bin/env-view.sh .env')"
chk "a token-shaped value in a command" "$GUARD" deny G2 "$(B "curl -H 'Authorization: Bearer $TOKEN' https://x")"
chk "a token-shaped value written to a file" "$GUARD" deny G2 "$(jq -nc --arg c "$TOKEN" --arg d "$R" '{tool_name:"create_file",tool_input:{filePath:"x.md",content:$c},cwd:$d}')"
out="$(hook "$GUARD" "$(B "echo $TOKEN")")"
[[ "$out" != *"$TOKEN"* ]] && t_ok "a refusal never repeats the value" || t_bad "the refusal repeated the token"

echo "== G3 and G4 remote actions"
chk "git push needs a yes" "$GUARD" ask G3 "$(B 'git push origin feat/x')"
chk "a pull request create needs a yes" "$GUARD" ask G3 "$(B 'gh pr create --title x')"
chk "a pull request comment needs a yes" "$GUARD" ask G3 "$(B 'gh pr comment 5 -b hi')"
chk "a gh api write needs a yes" "$GUARD" ask G3 "$(B 'gh api -X POST repos/o/r/issues')"
chk "a gh api read is fine" "$GUARD" allow - "$(B 'gh api repos/o/r/pulls')"
chk "gh pr view is fine" "$GUARD" allow - "$(B 'gh pr view 5')"
chk "a deploy comment needs a yes" "$GUARD" ask G3 "$(B 'gh pr comment 5 -b /deploy')"
chk "an MCP tool that creates a pull request needs a yes" "$GUARD" ask G3 "$(G github-mcp-server-create_pull_request)"
chk "an MCP read tool is fine" "$GUARD" allow - "$(G github-mcp-server-pull_request_read)"
chk "an MCP merge tool is denied" "$GUARD" deny G4 "$(G github-mcp-server-merge_pull_request)"
chk "git merge" "$GUARD" deny G4 "$(B 'git merge feat/x')"
chk "gh pr merge" "$GUARD" deny G4 "$(B 'gh pr merge 5 --squash')"
chk "plain force push" "$GUARD" deny G4 "$(B 'git push --force origin feat/x')"
chk "force-with-lease only asks" "$GUARD" ask G3 "$(B 'git push --force-with-lease origin feat/x')"
chk "push to main" "$GUARD" deny G4 "$(B 'git push origin main')"
chk "push to HEAD:master" "$GUARD" deny G4 "$(B 'git push origin HEAD:master')"
chk "push to the project's own default branch (project.env)" "$GUARD" deny G4 "$(B 'git push origin trunk')"
chk "git pull without --rebase" "$GUARD" deny G4 "$(B 'git pull')"
chk "git pull --rebase" "$GUARD" allow - "$(B 'git pull --rebase origin main')"

echo "== G5 git hygiene"
chk "git add -A" "$GUARD" deny G5 "$(B 'git add -A')"
chk "git add ." "$GUARD" deny G5 "$(B 'git add .')"
chk "git add --all" "$GUARD" deny G5 "$(B 'git add --all')"
chk "git add by name" "$GUARD" allow - "$(B 'git add src/a.ts')"
chk "a commit with a bad subject" "$GUARD" deny G5 "$(B 'git commit -m "fixed stuff"')"
chk "a commit with a good subject" "$GUARD" allow - "$(B 'git commit -m "feat(api): EX-1 add health check"')"
chk "a commit subject longer than 72" "$GUARD" deny G5 "$(B "git commit -m \"feat(api): EX-1 $(printf 'x%.0s' $(seq 1 80))\"")"
chk "a commit message that names the toolkit" "$GUARD" deny G5 "$(B 'git commit -m "feat(api): EX-1 follow ai-dev rules"')"
chk "a commit message that names story notes" "$GUARD" deny G5 "$(B 'git commit -m "docs: EX-1 see projects-dev-notes"')"
chk "a raw commit is fine when dgit is not required" "$GUARD" allow - "$(B 'git commit -m "fix(api): EX-1 null check"')"
printf 'require-dgit yes\n' > "$TK/config/guards.local.conf"
chk "a raw commit is denied when dgit is required" "$GUARD" deny G5 "$(B 'git commit -m "fix(api): EX-1 null check"')"
chk "a commit through dgit.sh is fine" "$GUARD" allow - "$(B 'ai-dev/dev-tools/core/bin/dgit.sh commit -m "fix(api): EX-1 null check"')"
: > "$TK/config/guards.local.conf"

echo "== G6 host tooling"
for c in 'npm test' 'npx jest' 'node app.js' 'pnpm install' 'yarn build' 'python3 manage.py test' 'pip install x' 'pytest' 'composer install' 'php artisan test' 'phpunit' 'cd src && npm ci'; do
  chk "host tool: $c" "$GUARD" deny G6 "$(B "$c")"; done
chk "the same tool inside Docker" "$GUARD" allow - "$(B 'docker compose exec api npm test')"
chk "a toolkit script that needs python" "$GUARD" allow - "$(B 'python3 ai-dev/dev-tools/core/report/render-report.py --help')"
printf 'allow-host-tool python3\nhost-tool make\n' > "$TK/config/guards.local.conf"
chk "allow-host-tool lets a project run it" "$GUARD" allow - "$(B 'python3 build.py')"
chk "host-tool adds a project-specific tool" "$GUARD" deny G6 "$(B 'make test')"
: > "$TK/config/guards.local.conf"

echo "== G8, G9, harmless actions, payload shapes"
chk "an automated assistant review" "$GUARD" deny G8 "$(B "$REVIEW")"
for c in 'ls' 'git status' 'git log --oneline -3' 'docker compose ps' 'git diff'; do chk "harmless: $c" "$GUARD" allow - "$(B "$c")"; done
chk "reading a source file" "$GUARD" allow - "$(E view "$R/src/main.ts")"
chk "a Copilot CLI payload (toolArgs as a JSON string)" "$GUARD" deny G5 "$(jq -nc --arg d "$R" '{toolName:"bash",toolArgs:"{\"command\":\"git add -A\"}",cwd:$d}')"
chk "a Copilot CLI payload with a plain-string argument" "$GUARD" deny G5 "$(jq -nc --arg d "$R" '{toolName:"bash",toolArgs:"git add -A",cwd:$d}')"
chk "a prompt with a token only warns" "$GUARD" none G9 "$(jq -nc --arg p "here: $TOKEN" '{hook_event_name:"UserPromptSubmit",prompt:$p}')"
chk "a normal prompt passes silently" "$GUARD" none - "$(jq -nc '{hook_event_name:"UserPromptSubmit",prompt:"add a health check"}')"
out="$(printf 'not json' | AIDEV_HOME="$TK" python3 "$GUARD" 2>/dev/null)"; rc=$?
[[ $rc -eq 0 && "$out" == "{}" ]] && t_ok "unreadable input exits 0 with an empty decision" || t_bad "bad input: rc=$rc out=$out"
out="$(B 'git add -A' | python3 "$R/ai-dev/dev-tools/core/hooks/aidev-guards.py" 2>/dev/null)"
[[ "$(decision "$out")" == deny ]] && t_ok "the hook works when started through the repository's ai-dev link (no AIDEV_HOME)" || t_bad "link start: $out"

echo "== planner hard limit"
chk "creating a plan in the own notes" "$PLANNER" allow - "$(E create_file "$NOTES/app/EX-1/plans/01-plan.md")"
chk "the same with a Copilot CLI tool name" "$PLANNER" allow - "$(E create "$NOTES/app/EX-1/CONTEXT.md")"
chk "the same through the ai-dev link, relative path" "$PLANNER" allow - "$(jq -nc --arg d "$R" '{tool_name:"create_file",tool_input:{filePath:"ai-dev/projects-dev-notes/app/EX-1/logs/a.md",content:"x"},cwd:$d}')"
chk "editing source" "$PLANNER" deny 'outside the notes' "$(E edit_file "$R/src/main.ts")"
chk "editing the toolkit config" "$PLANNER" deny 'outside the notes' "$(E edit_file "$TK/config/ai-dev.env")"
chk "editing another project's notes" "$PLANNER" deny 'outside the notes' "$(E create_file "$NOTES/other/EX-9/CONTEXT.md")"
chk "editing the tool-owned local-dev" "$PLANNER" deny 'local-dev' "$(E create_file "$NOTES/app/local-dev/project.env")"
chk "editing the human-owned story file" "$PLANNER" deny 'human-owned' "$(E edit_file "$NOTES/app/EX-1/EX-1.md")"
chk "writing the approval marker" "$PLANNER" deny 'approval|outside' "$(E create_file "$NOTES/app/.edit-approval")"
chk "writing .git/info/exclude" "$PLANNER" deny 'outside the notes' "$(E edit_file "$R/.git/info/exclude")"
chk "a path that climbs out of the notes folder" "$PLANNER" deny 'outside the notes' "$(E create_file "$NOTES/app/../other/EX-9/x.md")"
ln -s "$SB" "$NOTES/app/escape"
chk "a symlink inside the notes that points outside" "$PLANNER" deny 'outside the notes' "$(E create_file "$NOTES/app/escape/x.md")"
rm -f "$NOTES/app/escape"
chk "an edit with no path" "$PLANNER" deny 'cannot tell' "$(T create_file)"
chk "a multi-edit where one path is outside" "$PLANNER" deny 'outside the notes' "$(jq -nc --arg a "$NOTES/app/EX-1/a.md" --arg b "$R/src/main.ts" --arg d "$R" '{tool_name:"multi_replace_string_in_file",tool_input:{replacements:[{filePath:$a},{filePath:$b}]},cwd:$d}')"
chk "reading source is fine" "$PLANNER" allow - "$(E read_file "$R/src/main.ts")"
chk "reading .env is not" "$PLANNER" deny 'secret' "$(E read_file "$R/.env")"
chk "searching is fine" "$PLANNER" allow - "$(T grep_search)"
chk "loading a skill is fine (a skill load must not be blocked)" "$PLANNER" allow - "$(T skill)"
chk "a read-only MCP tool is fine" "$PLANNER" allow - "$(G github-mcp-server-get_file_contents)"
chk "an MCP tool that writes is not" "$PLANNER" deny 'not on the planner allowlist' "$(G github-mcp-server-create_pull_request)"
chk "an unknown tool is not" "$PLANNER" deny 'not on the planner allowlist' "$(T mystery_tool)"
for c in "mkdir -p $NOTES/app/EX-2/plans $NOTES/app/EX-2/logs" 'ls' 'ls -la src' 'ls *.md' 'pwd' 'date' 'git status' 'git --no-pager log --oneline -3' 'git diff main' 'git show HEAD' 'git blame src/main.ts' 'git grep -n health' \
         'git ls-files' 'git branch --list' 'git branch -a' 'git tag --list' 'git stash list' 'git remote -v' 'git config --get remote.origin.url' 'git rev-parse HEAD' \
         'gh pr view 5' 'gh pr diff 5' 'gh run list' 'gh issue view 3' 'gh repo view' 'gh search prs health' 'gh api repos/o/r/pulls' 'gh api -X GET repos/o/r' \
         'docker ps' 'docker ps -a' 'docker images' 'docker compose ps' 'docker compose -f docker-compose.yaml ps' 'docker compose logs api' 'docker logs web' \
         'docker compose config --quiet' 'docker network ls' 'docker volume inspect x' "docker inspect -f '{{.State.Status}}' web" \
         'cat README.md' 'head -n 20 src/main.ts' 'tail -n 5 README.md' 'wc -l README.md' 'grep -n health README.md' 'diff README.md src/main.ts' 'jq .name package.json' \
         'find . -name "*.ts" -type f' 'du -sh src' 'stat README.md' 'echo hello' \
         'cat README.md | grep health' "jq '.a | .b' package.json" 'git log --oneline | head -5' 'git diff | wc -l' 'ls src | sort' \
         'curl -s http://localhost:3000/health' 'curl -i -X GET http://localhost:3000/health' 'curl -sI http://localhost:3000/health' 'curl -s http://localhost:3000/db | jq .' \
         'ai-dev/dev-tools/core/bin/env-view.sh .env' 'ai-dev/dev-tools/core/bin/install.sh --check' 'ai-dev/dev-tools/vector/bin/status.sh --json'; do
  chk "research allowed: $c" "$PLANNER" allow - "$(B "$c")"; done
for c in 'mkdir -p src/x' "mkdir -p $NOTES/app/../x" 'mkdir src' 'git commit -m x' 'git push' 'git checkout -b x' 'git add a' 'git reset --hard' 'git clean -fd' 'git stash' 'git stash pop' 'git branch newbranch' 'git branch -D x' \
         'git tag v1' 'git tag -d v1' 'git remote add o u' 'git config user.name x' 'git -c core.pager=sh log' 'git diff --output=x.patch' 'git fetch' 'git pull' 'git merge x' 'git rebase main' \
         'gh pr create' 'gh pr merge 5' 'gh pr comment 5 -b x' 'gh api -X POST repos/o/r/issues' 'gh api repos/o/r/issues -f title=x' 'gh api graphql' 'gh auth token' 'gh issue create' \
         'echo hi > x.md' 'echo hi >> x.md' 'cat README.md > copy.md' 'cat < README.md' 'tee x.md' 'sed -i s/a/b/ README.md' 'sed -n 1p README.md' 'awk 1 README.md' 'xargs rm' 'rm x' 'rm -rf src' 'cp a b' 'mv a b' 'touch x' 'chmod +x a' 'ln -s a b' \
         'ls; rm -rf x' 'git status && git push' 'ls || rm x' 'ls &' 'ls $(whoami)' 'ls `whoami`' 'echo $HOME' 'cat ${HOME}/x' 'ls | rm x' 'ls |' \
         'npm test' 'npx jest' 'node app.js' 'python3 x.py' 'pip install x' 'composer install' 'php -v' 'make' 'sh -c ls' 'bash -c ls' 'eval ls' 'env' 'printenv' \
         'docker compose exec web sh' 'docker compose up' 'docker compose down' 'docker run alpine ls' 'docker exec web ls' 'docker stop x' 'docker rm x' 'docker compose config' 'docker inspect web' \
         "docker inspect -f '{{json .Config}}' web" "docker inspect -f '{{.Config.Env}}' web" 'docker logs -f web' 'docker network create x' 'docker volume rm x' 'docker cp a b' \
         'find . -delete' 'find . -exec rm {} ;' 'find . -name x -fprint out.txt' 'sort -o out.txt README.md' 'tail -f README.md' 'grep -r health .' 'grep -rn health src' 'grep health *.md' 'cat *.md' 'cat .e*' \
         'curl -X POST http://localhost:3000/x' 'curl -X DELETE http://localhost:3000/x' 'curl -d a=b http://localhost:3000/x' 'curl --data a=b http://localhost:3000/x' 'curl -F f=@x http://localhost:3000/x' 'curl -T x http://localhost:3000/x' \
         'curl -o out.txt http://localhost:3000/x' 'curl -O http://localhost:3000/x' 'curl -sSo out.txt http://localhost:3000/x' 'curl file:///etc/hosts' 'curl --json {} http://localhost:3000/x' \
         'ls .env' 'cat .env' 'cat .env.local' 'cat server.pem' 'cat prod.tfvars' 'git show HEAD:.env' 'grep x ai-dev/projects-dev-notes/app/local-dev/env/database.env' 'cat ~/.ssh/id_rsa' 'cat ~/.aws/credentials' \
         'ai-dev/dev-tools/core/bin/install.sh' 'ai-dev/dev-tools/core/bin/run.sh up' 'ai-dev/dev-tools/vector/bin/mcp-register.sh --check' 'ai-dev/dev-tools/core/hooks/approve.sh' 'ai-dev/dev-tools/data/bin/reset.sh app --yes' 'date -s 2020-01-01'; do
  chk "modification or unsafe refused: $c" "$PLANNER" deny - "$(B "$c")"; done
chk "refusal of a write names a reason, not a secret" "$PLANNER" deny 'redirections|allowlist|not allowed' "$(B 'echo hi > x.md')"
chk "a Copilot CLI shell tool with a read command is allowed" "$PLANNER" allow - "$(jq -nc --arg d "$R" '{toolName:"bash",toolArgs:"{\"command\":\"git log --oneline -3\"}",cwd:$d}')"
chk "a Copilot CLI shell tool is held to the same list" "$PLANNER" deny - "$(jq -nc --arg d "$R" '{toolName:"bash",toolArgs:"{\"command\":\"npm test\"}",cwd:$d}')"
chk "unreadable input is denied" "$PLANNER" deny 'unreadable' 'not json'

echo "== workbench and ub-mode tools"
for c in 'crapper src' 'dryer src' 'mutator --scan src' 'clojure -M:ir' 'java -version' 'uv pip install x' 'cd src && crapper .'; do
  chk "skill tool on the host: $c" "$GUARD" deny G6 "$(B "$c")"; done
UB="ai-dev/dev-tools/workbench/bin/ub.sh"
chk "ub.sh gate goes through the workbench" "$GUARD" allow - "$(B "$UB gate --story ex-2")"
mkdir -p "$NOTES/app/ex-2/tmp"
chk "planner: ub.sh uml ir into a story tmp folder" "$PLANNER" allow - "$(B "$UB uml ir --policy $NOTES/app/ex-2/tmp/p.policy.edn --out $NOTES/app/ex-2/tmp/uml")"
chk "planner: ub.sh uml render into a story tmp folder" "$PLANNER" allow - "$(B "$UB uml render --ir $NOTES/app/ex-2/tmp/uml/p.edn --metrics --component orders --title t --out $NOTES/app/ex-2/tmp/uml/c.md")"
chk "planner: ub.sh uml render into the repository" "$PLANNER" deny 'outside the notes' "$(B "$UB uml render --ir x.edn --out src/c.md")"
chk "planner: ub.sh uml ir into another project" "$PLANNER" deny 'outside the notes' "$(B "$UB uml ir --policy p.edn --out $NOTES/other/ex-9/tmp")"
chk "planner: ub.sh uml ir into local-dev" "$PLANNER" deny 'local-dev' "$(B "$UB uml ir --policy p.edn --out $NOTES/app/local-dev/uml")"
chk "planner: ub.sh uml ir without --out" "$PLANNER" deny 'required' "$(B "$UB uml ir --policy p.edn")"
chk "planner: ub.sh uml ir with an unknown option" "$PLANNER" deny 'not allowed' "$(B "$UB uml ir --policy p.edn --out $NOTES/app/ex-2/tmp --exec x")"
for c in "$UB gate --story ex-2" "$UB crap" "$UB mutate src" "$UB init --uml" "$UB uml render --ir x --out $NOTES/app/ex-2/tmp/c.md | cat"; do
  chk "planner: refused $c" "$PLANNER" deny - "$(B "$c")"; done

echo "== guard dialects"
DC() {
  local dialect="$1" command="$2" d="$R"
  case "$dialect" in
    copilot) jq -nc --arg c "$command" --arg d "$d" '{toolName:"bash",toolArgs:{command:$c},cwd:$d}' ;;
    cursor) jq -nc --arg c "$command" --arg d "$d" '{tool_name:"bash",tool_input:{command:$c},cwd:$d}' ;;
    antigravity) jq -nc --arg c "$command" --arg d "$d" '{toolCall:{name:"run_command",args:{CommandLine:$c}},cwd:$d}' ;;
    plugin-json) jq -nc --arg c "$command" --arg d "$d" '{tool:"bash",args:{command:$c},cwd:$d}' ;;
  esac
}
DE() {
  local dialect="$1" path="$2" d="$R"
  case "$dialect" in
    copilot) jq -nc --arg p "$path" --arg d "$d" '{toolName:"Write",toolArgs:{filePath:$p,content:"x"},cwd:$d}' ;;
    cursor) jq -nc --arg p "$path" --arg d "$d" '{tool_name:"Write",tool_input:{filePath:$p,content:"x"},cwd:$d}' ;;
    antigravity) jq -nc --arg p "$path" --arg d "$d" '{toolCall:{name:"write_file",args:{filePath:$p,content:"x"}},cwd:$d}' ;;
    plugin-json) jq -nc --arg p "$path" --arg d "$d" '{tool:"write_file",args:{filePath:$p,content:"x"},cwd:$d}' ;;
  esac
}
chk_dialect() {
  local n="$1" h="$2" dialect="$3" want="$4" rx="$5" payload="$6" out got why
  out="$(hook_dialect "$h" "$dialect" "$payload")"; got="$(dialect_decision "$dialect" "$out")"; why="$(dialect_reason "$dialect" "$out")"
  if [[ "$got" == "$want" ]] && grep -Eq -- "$rx" <<<"$why"; then t_ok "$n -> $got"; else t_bad "$n (wanted $want $rx; got $got: $why)"; fi
}
for dialect in copilot cursor antigravity plugin-json; do
  chk_dialect "$dialect G2 secret path" "$GUARD" "$dialect" deny G2 "$(DC "$dialect" 'cat .env')"
  chk_dialect "$dialect G4 merge" "$GUARD" "$dialect" deny G4 "$(DC "$dialect" 'git merge feat/x')"
  chk_dialect "$dialect G5 staging" "$GUARD" "$dialect" deny G5 "$(DC "$dialect" 'git add -A')"
  chk_dialect "$dialect planner limit" "$PLANNER" "$dialect" deny 'outside the notes' "$(DE "$dialect" "$R/src/main.ts")"
done
out="$(hook_dialect "$GUARD" copilot 'not json')"; got="$(dialect_decision copilot "$out")"
[[ "$got" == deny ]] && t_ok "copilot crash fails closed" || t_bad "copilot crash: $out"
out="$(hook_dialect "$GUARD" antigravity 'not json')"; got="$(dialect_decision antigravity "$out")"
[[ "$got" == deny ]] && t_ok "antigravity internal error self-denies" || t_bad "antigravity crash: $out"
out="$(hook_dialect "$GUARD" copilot "$(DC copilot 'git add -A')")"
[[ "$(jq -r 'keys | sort | join(",")' <<<"$out" 2>/dev/null)" == "permissionDecision,permissionDecisionReason" ]] && t_ok "copilot denial has the exact schema" || t_bad "copilot schema: $out"
out="$(hook_dialect "$GUARD" cursor "$(DC cursor 'git add -A')")"
[[ "$(jq -r 'keys | sort | join(",")' <<<"$out" 2>/dev/null)" == "agent_message,permission,user_message" ]] && t_ok "cursor denial has the exact schema" || t_bad "cursor schema: $out"
out="$(hook_dialect "$GUARD" antigravity "$(DC antigravity 'git add -A')")"
[[ "$(jq -r 'keys | sort | join(",")' <<<"$out" 2>/dev/null)" == "decision,reason" ]] && t_ok "antigravity denial has the exact schema" || t_bad "antigravity schema: $out"
out="$(hook_dialect "$GUARD" plugin-json "$(DC plugin-json 'git add -A')")"
[[ "$(jq -r 'keys | sort | join(",")' <<<"$out" 2>/dev/null)" == "decision,reason" ]] && t_ok "plugin-json denial has the exact schema" || t_bad "plugin-json schema: $out"
if python3 - "$TK/dev-tools/core/hooks/aidev_guard_io.py" <<'PY'
import importlib.util
import sys
spec = importlib.util.spec_from_file_location("aidev_guard_io", sys.argv[1])
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
assert module.normalize_tool_name("BASH") == "shell"
assert module.normalize_tool_name("PowerShell") == "shell"
assert module.normalize_tool_name("Shell") == "shell"
assert module.normalize_tool_name("run_command") == "shell"
assert module.normalize_tool_name("EDIT") == "edit"
assert module.normalize_tool_name("Create") == "edit"
assert module.normalize_tool_name("write") == "edit"
assert module.normalize_tool_name("Write") == "edit"
assert module.normalize_tool_name("Edit") == "edit"
assert module.normalize_tool_name("apply_patch") == "edit"
assert module.normalize_tool_name("str_replace_editor") == "edit"
assert module.normalize_tool_name("write_file") == "edit"
assert module.normalize_tool_name("edit_file") == "edit"
assert module.normalize_tool_name("Delete") == "edit"
assert module.normalize_tool_name("mcp__server__tool") == "mcp"
assert module.normalize_tool_name("MCP:server:tool") == "mcp"
assert module.normalize_tool_name("mcp_server_tool") == "mcp"
assert module.normalize_tool_name("call_mcp_tool") == "mcp"
assert module.normalize_tool_name("github-mcp-server-create_issue", ("github-mcp-server",)) == "mcp"
PY
then t_ok "tool names normalize case-insensitively by category"; else t_bad "tool-name normalization"; fi

echo "== result"
echo "$PASS passed, $FAIL failed"
[[ $FAIL -eq 0 ]]
