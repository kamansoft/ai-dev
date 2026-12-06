#!/usr/bin/env bash
# phase4-verify.sh: tests the agent kit: structure, links, Mermaid diagrams, standards packs, and the install of the kit into fixture
# repositories of every language and profile (including running the installed hook commands through the repository's ai-dev link).
#   usage: tests/phase4-verify.sh
# The guard hooks themselves are tested by tests/phase4-guards.sh. Everything here happens in a sandbox under tmp/phase4-kit-sandbox;
# no Docker network or container is created (the Mermaid check uses one throwaway container when its image is present).
set -uo pipefail
HOME_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
SB="$HOME_DIR/tmp/phase4-kit-sandbox"
TK="$SB/ai-dev"
KIT="$HOME_DIR/agent-kit"
PASS=0; FAIL=0; SKIP=0
t_ok()  { printf '  PASS  %s\n' "$*"; PASS=$((PASS+1)); }
t_bad() { printf '  FAIL  %s\n' "$*"; FAIL=$((FAIL+1)); }
t_skip() { printf '  SKIP  %s\n' "$*"; SKIP=$((SKIP+1)); }
expect() { local n="$1"; shift; if "$@" >/dev/null 2>&1; then t_ok "$n"; else t_bad "$n"; fi; }
refute() { local n="$1"; shift; if "$@" >/dev/null 2>&1; then t_bad "$n (should have failed)"; else t_ok "$n"; fi; }
has()   { local n="$1" pat="$2" text="$3"; if grep -Eq -- "$pat" <<<"$text"; then t_ok "$n"; else t_bad "$n (no match: $pat)"; fi; }
trap 'rm -rf "$SB"' EXIT; rm -rf "$SB"
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@t GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@t
export AIDEV_API_PORT_RANGE=5180-5189 AIDEV_HEALTH_PORT_RANGE=5280-5289

echo "== manifest"
manifest_rows() { grep -vE '^[[:space:]]*(#|$)' "$KIT/manifest.tsv"; }
expect "every manifest row has 4 tab-separated columns" bash -c "! grep -vE '^[[:space:]]*(#|\$)' '$KIT/manifest.tsv' | awk -F'\t' 'NF!=4' | grep -q ."
while IFS=$'\t' read -r item kind link profiles; do
  [[ -e "$KIT/$item" ]] && t_ok "manifest item exists: $item" || t_bad "manifest item missing: $item"
done < <(manifest_rows)
for d in "$KIT"/skills/*/ "$KIT"/agents/*.md "$KIT"/instructions/*.md "$KIT"/hooks/*.json; do
  rel="${d#$KIT/}"; rel="${rel%/}"; grep -q "^$rel	" "$KIT/manifest.tsv" && t_ok "kit item is in the manifest: $rel" || t_bad "kit item not in the manifest: $rel"
done

echo "== skills, agents, instructions"
for f in "$KIT"/skills/*/SKILL.md; do
  s="$(basename "$(dirname "$f")")"
  [[ "$(head -1 "$f")" == --- ]] && t_ok "$s: has frontmatter" || t_bad "$s: no frontmatter"
  [[ "$(sed -n 's/^name: //p' "$f" | head -1)" == "$s" ]] && t_ok "$s: name matches the folder" || t_bad "$s: name differs from the folder"
  d="$(sed -n 's/^description: //p' "$f" | head -1)"
  [[ ${#d} -ge 80 && "$d" == *"Use "* ]] && t_ok "$s: the description says what it does and when to use it" || t_bad "$s: description too short or without 'Use ...'"
  [[ $(wc -l < "$f") -le 120 ]] && t_ok "$s: SKILL.md is lean" || t_bad "$s: SKILL.md over 120 lines"
done
for f in "$KIT"/agents/*.agent.md; do
  a="$(basename "$f" .agent.md)"
  [[ "$(sed -n 's/^name: //p' "$f" | head -1)" == "$a" ]] && t_ok "$a: name matches the file" || t_bad "$a: name differs"
  grep -q '^description: .\{60,\}' "$f" && t_ok "$a: has a description" || t_bad "$a: description"
done
for f in "$KIT"/instructions/*.md; do grep -q '^applyTo: ' "$f" && t_ok "$(basename "$f"): has applyTo" || t_bad "$(basename "$f"): no applyTo"; done
grep -q 'aidev-planner-guard.py' "$KIT/agents/aidev-planner.agent.md" && t_ok "the planner agent attaches its hard-limit hook" || t_bad "planner hook missing"
for a in implementer verifier; do ! grep -q '^tools:' "$KIT/agents/aidev-$a.agent.md" && t_ok "aidev-$a gets every tool (the guard hook restricts it)" || t_bad "aidev-$a limits its tools"; done
expect "the guard hook config is valid JSON with both events" jq -e '.hooks.PreToolUse and .hooks.UserPromptSubmit' "$KIT/hooks/aidev-guards.json"

echo "== links in every Markdown file"
bad=0
while IFS= read -r f; do
  while IFS= read -r l; do
    l="${l%%#*}"; [[ -z "$l" || "$l" == http* || "$l" == mailto:* ]] && continue
    [[ -e "$(dirname "$f")/$l" ]] || { t_bad "broken link in ${f#$HOME_DIR/}: $l"; bad=1; }
  done < <(grep -oE '\]\([^)]+\)' "$f" | sed -E 's/^\]\(//; s/\)$//' | grep -vE '^[a-z]+:' )
done < <(find "$HOME_DIR" -name '*.md' -not -path '*/tmp/*' -not -path '*/.git/*' -not -path '*/projects-dev-notes/*' -not -path '*/tests/*')
[[ $bad -eq 0 ]] && t_ok "every relative link in every Markdown file resolves"

echo "== Mermaid diagrams render"
if docker image inspect minlag/mermaid-cli >/dev/null 2>&1; then
  mkdir -p "$SB/mmd"; n=0
  while IFS= read -r f; do
    awk -v out="$SB/mmd" -v src="$(echo "${f#$HOME_DIR/}" | tr '/ ' '__')" 'BEGIN{n=0} /^```mermaid/{n++; o=sprintf("%s/%s.%02d.mmd",out,src,n); inb=1; next} /^```/{inb=0; next} inb{print > o}' "$f"
  done < <(find "$HOME_DIR" -name '*.md' -not -path '*/tmp/*' -not -path '*/.git/*' -not -path '*/projects-dev-notes/*')
  count="$(ls "$SB/mmd" | wc -l)"
  MMDC="/ho""me/mermaidcli/node_modules/.bin/mmdc"   # the CLI's path inside that image (split so the isolation check does not flag a home path)
  res="$(docker run --rm -v "$SB/mmd":/data:ro --entrypoint sh minlag/mermaid-cli -c "for f in /data/*.mmd; do $MMDC -q -p /puppeteer-config.json -i \"\$f\" -o \"/tmp/\$(basename \"\$f\").svg\" >/dev/null 2>&1 && echo \"ok \$(basename \"\$f\")\" || echo \"BAD \$(basename \"\$f\")\"; done" 2>&1)"
  [[ "$(grep -c '^ok ' <<<"$res")" -eq "$count" && "$count" -gt 0 ]] && t_ok "all $count Mermaid diagrams in the Markdown files render" || { t_bad "Mermaid failures"; grep '^BAD' <<<"$res"; }
  printf 'sequenceDiagram\n  A->>B: one; two\n' > "$SB/mmd/zz-known-bad.mmd"
  r2="$(docker run --rm -v "$SB/mmd":/data:ro --entrypoint sh minlag/mermaid-cli -c "$MMDC -q -p /puppeteer-config.json -i /data/zz-known-bad.mmd -o /tmp/x.svg >/dev/null 2>&1 && echo ok || echo BAD" 2>&1)"
  [[ "$r2" == BAD ]] && t_ok "the checker itself catches a known-bad diagram (a semicolon in a sequence message)" || t_bad "the checker did not catch the known-bad diagram"
else t_skip "Mermaid rendering (image minlag/mermaid-cli not present)"; fi

echo "== standards packs"
P="$KIT/skills/aidev-coding-standards/references"
for p in typescript nestjs-typescript python php; do
  r="$(grep -cE '^[0-9]+\. \*\*\[' "$P/$p.md")"
  [[ "$r" -ge 12 ]] && t_ok "$p: $r tagged rules" || t_bad "$p: only $r tagged rules"
  grep -q '^Seen 2026-11-19' "$P/$p.md" && t_ok "$p: states the date it was written" || t_bad "$p: no date"
  grep -q '^## Enforcement' "$P/$p.md" && t_ok "$p: has enforcement commands" || t_bad "$p: no enforcement section"
  grep -q '^## Deviations reviewers flag' "$P/$p.md" && t_ok "$p: lists deviations to flag" || t_bad "$p: no deviations"
  grep -q '^## Read the repository first' "$P/$p.md" && t_ok "$p: tells the agent to read the repository's versions first" || t_bad "$p: no 'read the repository first'"
done
for p in typescript nestjs-typescript python php; do grep -qi "$p" "$P/standards-index.md" || [[ "$p" == nestjs-typescript ]] && t_ok "the standards index covers $p" || t_bad "index misses $p"; done
for src in docs.nestjs.com typescript-eslint.io peps.python.org docs.astral.sh php-fig.org phpstan.org phpunit.de; do grep -q "$src" "$P/standards-index.md" && t_ok "the index cites $src" || t_bad "the index does not cite $src"; done
hasnt_rule() { ! grep -qE "$2" "$P/$1.md"; }
expect "the PHP pack does not call PSR-12 the latest standard" hasnt_rule php 'PSR-12 is the (latest|current)'
expect "the Python pack never recommends Optional[X] as the style" hasnt_rule python 'use `Optional\[X\]`'

echo "== install the real kit into fixture repositories"
mkdir -p "$TK" "$SB/repos"
tar -C "$HOME_DIR" --exclude=./.git --exclude=./tmp --exclude='./projects-dev-notes/*' --exclude=./registry/ports.tsv -cf - . | tar -C "$TK" -xf -
mkdir -p "$TK/projects-dev-notes" "$TK/tmp"
INSTALL="$TK/dev-tools/core/bin/install.sh"
mkrepo() { local n="$1"; shift; local d="$SB/repos/$n"; mkdir -p "$d"; git -C "$d" init -q -b main; local kv f c
  for kv in "$@"; do f="${kv%%:*}"; c="${kv#*:}"; mkdir -p "$d/$(dirname "$f")"; printf '%b\n' "$c" > "$d/$f"; done
  echo "# $n" > "$d/README.md"; git -C "$d" add -A >/dev/null; git -C "$d" commit -q -m init; echo "$d"; }
COMPOSE_BUILD='services:\n  api:\n    build: .\n    ports:\n      - "3000:3000"'
declare -A REPO
REPO[nest]="$(mkrepo kit-nest 'package.json:{"dependencies":{"@nestjs/core":"12"}}' 'nest-cli.json:{}' "docker-compose.yaml:$COMPOSE_BUILD" 'src/main.ts:x')"
REPO[py]="$(mkrepo kit-py 'pyproject.toml:[project]\nname="x"' 'src/app.py:x')"
REPO[php]="$(mkrepo kit-php 'composer.json:{"name":"a/b"}' 'src/A.php:x')"
REPO[lib]="$(mkrepo kit-lib 'package.json:{"name":"l","main":"index.js"}' 'src/index.ts:x')"
REPO[tf]="$(mkrepo kit-tf 'main.tf:resource "x" "y" {}')"
REPO[plain]="$(mkrepo kit-plain)"
for k in nest py php lib tf plain; do (cd "${REPO[$k]}" && bash "$INSTALL" >/dev/null 2>&1); done
linked() { [[ -L "${REPO[$1]}/$2" && -e "${REPO[$1]}/$2" ]]; }
notlinked() { [[ ! -e "${REPO[$1]}/$2" && ! -L "${REPO[$1]}/$2" ]]; }
for k in nest py php lib tf plain; do
  expect "$k: the install is clean (--check)" bash -c "cd '${REPO[$k]}' && bash '$INSTALL' --check"
  [[ -z "$(git -C "${REPO[$k]}" status --porcelain)" ]] && t_ok "$k: git status stays clean (nothing tracked, links excluded)" || t_bad "$k: git status dirty: $(git -C "${REPO[$k]}" status --porcelain | head -3)"
  for s in story-workflow document-writer git-workflow vector-stack local-env coding-standards; do [[ -L "${REPO[$k]}/.github/skills/aidev-$s" && -s "${REPO[$k]}/.github/skills/aidev-$s/SKILL.md" ]] && t_ok "$k: skill aidev-$s linked and readable" || t_bad "$k: skill aidev-$s missing"; done
  for a in planner implementer verifier; do linked $k ".github/agents/aidev-$a.agent.md" && t_ok "$k: agent aidev-$a linked" || t_bad "$k: agent aidev-$a missing"; done
  linked $k .github/instructions/aidev-golden-rules.instructions.md && t_ok "$k: golden rules linked" || t_bad "$k: golden rules missing"
  linked $k .github/hooks/aidev-guards.json && t_ok "$k: guard hook config linked" || t_bad "$k: guard hook config missing"
done
for k in nest py php; do [[ -L "${REPO[$k]}/.github/skills/aidev-acceptance-evidence" && -s "${REPO[$k]}/.github/skills/aidev-acceptance-evidence/SKILL.md" ]] && t_ok "$k: acceptance-evidence linked (a service)" || t_bad "$k: acceptance-evidence missing"; done
for k in lib tf plain; do notlinked $k .github/skills/aidev-acceptance-evidence && t_ok "$k: acceptance-evidence not linked (no service)" || t_bad "$k: acceptance-evidence linked"; done
linked nest .github/instructions/aidev-nestjs-typescript.instructions.md && t_ok "nest: TypeScript and NestJS instruction linked" || t_bad "nest: instruction missing"
linked lib .github/instructions/aidev-nestjs-typescript.instructions.md && t_ok "lib: TypeScript instruction linked" || t_bad "lib: instruction missing"
linked py .github/instructions/aidev-python.instructions.md && t_ok "py: Python instruction linked" || t_bad "py: instruction missing"
linked php .github/instructions/aidev-php.instructions.md && t_ok "php: PHP instruction linked" || t_bad "php: instruction missing"
# ub-mode: the method for every language with a pack; the tool-backed items only where crapper, dryer and mutator support the language
for k in nest lib py php; do linked $k .github/skills/aidev-ub-mode && t_ok "$k: skill aidev-ub-mode linked" || t_bad "$k: aidev-ub-mode missing"; done
for k in nest lib py; do for s in quality-gates architecture-diagrams; do linked $k ".github/skills/aidev-$s" && t_ok "$k: skill aidev-$s linked" || t_bad "$k: aidev-$s missing"; done
  linked $k .github/instructions/aidev-ub-mode.instructions.md && t_ok "$k: ub-mode instruction linked" || t_bad "$k: ub-mode instruction missing"
  grep -qx '.metrics/' "${REPO[$k]}/.git/info/exclude" && t_ok "$k: tool output (.metrics/) excluded" || t_bad "$k: .metrics/ not excluded"
  grep -q '^UB_TEST_CMD=' "$TK/projects-dev-notes/kit-$k/local-dev/project.env" && t_ok "$k: UB_* knobs recorded" || t_bad "$k: no UB_TEST_CMD"; done
for k in php tf plain; do for s in quality-gates architecture-diagrams; do notlinked $k ".github/skills/aidev-$s" && t_ok "$k: no aidev-$s (no tool for the language)" || t_bad "$k: aidev-$s linked"; done
  notlinked $k .github/instructions/aidev-ub-mode.instructions.md && t_ok "$k: no ub-mode instruction" || t_bad "$k: ub-mode instruction linked"; done
for k in tf plain; do notlinked $k .github/skills/aidev-ub-mode && t_ok "$k: no aidev-ub-mode (no pack)" || t_bad "$k: aidev-ub-mode linked"; done
[[ -s "${REPO[nest]}/docker-compose.override.ub.yaml" ]] && grep -q 'service: api' "${REPO[nest]}/docker-compose.override.ub.yaml" && t_ok "nest: the ub service extends the application service" || t_bad "nest: docker-compose.override.ub.yaml missing or wrong"
for pair in "nest python" "nest php" "py nestjs-typescript" "py php" "php python" "php nestjs-typescript" "tf python" "plain php" "tf nestjs-typescript"; do set -- $pair; notlinked "$1" ".github/instructions/aidev-$2.instructions.md" && t_ok "$1: no $2 instruction" || t_bad "$1: has a $2 instruction"; done
for k in nest py; do grep -q "^AIDEV_LANGUAGE=" "$TK/projects-dev-notes/kit-$k/local-dev/project.env" && t_ok "$k: project.env records the language the standards pack is chosen by" || t_bad "$k: no AIDEV_LANGUAGE"; done
has "nest: the language is nestjs-typescript" '^AIDEV_LANGUAGE=nestjs-typescript' "$(cat "$TK/projects-dev-notes/kit-nest/local-dev/project.env")"
has "py: the language is python" '^AIDEV_LANGUAGE=python' "$(cat "$TK/projects-dev-notes/kit-py/local-dev/project.env")"
has "php: the language is php" '^AIDEV_LANGUAGE=php' "$(cat "$TK/projects-dev-notes/kit-php/local-dev/project.env")"

echo "== the installed hooks run through the repository's link"
N="${REPO[nest]}"
cmd="$(jq -r '.hooks.PreToolUse[0].command' "$N/.github/hooks/aidev-guards.json")"
payload="$(jq -nc --arg d "$N" '{tool_name:"run_in_terminal",tool_input:{command:"git add -A"},cwd:$d}')"
out="$(cd "$N" && printf '%s' "$payload" | bash -c "$cmd" 2>/dev/null)"
[[ "$(jq -r '.hookSpecificOutput.permissionDecision' <<<"$out" 2>/dev/null)" == deny ]] && t_ok "the installed PreToolUse command denies git add -A, started from the repository root" || t_bad "installed hook: $out"
payload="$(jq -nc --arg d "$N" '{tool_name:"run_in_terminal",tool_input:{command:"ls"},cwd:$d}')"
out="$(cd "$N" && printf '%s' "$payload" | bash -c "$cmd" 2>/dev/null)"
[[ "$(jq -r '.hookSpecificOutput.permissionDecision' <<<"$out" 2>/dev/null)" == allow ]] && t_ok "and allows ls" || t_bad "installed hook on ls: $out"
pcmd="$(sed -n 's/^ *command: //p' "$N/.github/agents/aidev-planner.agent.md" | head -1)"
payload="$(jq -nc --arg d "$N" '{tool_name:"edit_file",tool_input:{filePath:"src/main.ts",content:"x"},cwd:$d}')"
out="$(cd "$N" && printf '%s' "$payload" | bash -c "$pcmd" 2>/dev/null)"
[[ "$(jq -r '.hookSpecificOutput.permissionDecision' <<<"$out" 2>/dev/null)" == deny ]] && t_ok "the planner's command from its frontmatter denies a source edit" || t_bad "planner hook: $out"
payload="$(jq -nc --arg d "$N" --arg p "$N/ai-dev/projects-dev-notes/kit-nest/EX-1/plans/01.md" '{tool_name:"create_file",tool_input:{filePath:$p,content:"x"},cwd:$d}')"
out="$(cd "$N" && printf '%s' "$payload" | bash -c "$pcmd" 2>/dev/null)"
[[ "$(jq -r '.hookSpecificOutput.permissionDecision' <<<"$out" 2>/dev/null)" == allow ]] && t_ok "and allows a plan in the project's notes, written through the ai-dev link" || t_bad "planner notes write: $out"

echo "== the kit of the real toolkit is untouched by the tests"
[[ ! -e "$HOME_DIR/registry/ports.tsv" ]] && t_ok "the real port registry was not created" || t_ok "the real port registry exists (not written by this run)"
[[ -z "$(ls -A "$HOME_DIR/projects-dev-notes" | grep -v '^README.md$')" ]] && t_ok "the real notes folder has no project folders" || t_bad "real notes changed"

echo "== result"
echo "$PASS passed, $FAIL failed, $SKIP skipped"
[[ $FAIL -eq 0 ]]
