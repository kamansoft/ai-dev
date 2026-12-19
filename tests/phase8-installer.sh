#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
SB="$REPO_ROOT/tmp/phase8-installer"
PROJECT="$SB/project"
TOOLKIT_COPY="$SB/toolkit"
INSTALLER="$REPO_ROOT/dev-tools/installer"
rm -rf "$SB"
mkdir -p "$PROJECT"
trap 'rm -rf "$SB"' EXIT

git -C "$PROJECT" init -q -b main
git -C "$PROJECT" config user.name "Phase8 Test"
git -C "$PROJECT" config user.email "phase8@example.invalid"
printf '# phase8 fixture\n' > "$PROJECT/README.md"
git -C "$PROJECT" add README.md
git -C "$PROJECT" commit -q -m "chore: PHASE-8 create fixture"

mapfile -t TOOL_IDS < <(cd "$PROJECT" && PYTHONPATH="$INSTALLER" python3 -m aidev_installer list-tools --json | python3 -c 'import json,sys; print("\n".join(item["id"] for item in json.load(sys.stdin)["tools"]))')
EXPECTED=(antigravity claude copilot cursor kilo opencode)
for tool_id in "${EXPECTED[@]}"; do
  printf '%s\n' "${TOOL_IDS[@]}" | grep -qx "$tool_id" || { printf 'missing strategy: %s\n' "$tool_id" >&2; exit 1; }
done
TOOLS="$(IFS=,; printf '%s' "${TOOL_IDS[*]}")"

(cd "$PROJECT" && PYTHONPATH="$INSTALLER" python3 -m aidev_installer init --yes --tools "$TOOLS" --profile plain --language none)
[[ -f "$PROJECT/ai-dev/install.lock.json" ]] || { printf 'init did not write the lock\n' >&2; exit 1; }

BEFORE_PLAN="$(find "$PROJECT" -path "$PROJECT/.git" -prune -o -type f -print0 | sort -z | xargs -0 sha256sum)"
(cd "$PROJECT" && PYTHONPATH="$INSTALLER" python3 -m aidev_installer plan --json > "$SB/plan.json")
AFTER_PLAN="$(find "$PROJECT" -path "$PROJECT/.git" -prune -o -type f -print0 | sort -z | xargs -0 sha256sum)"
[[ "$BEFORE_PLAN" == "$AFTER_PLAN" ]] || { printf 'plan wrote files\n' >&2; exit 1; }

(cd "$PROJECT" && PYTHONPATH="$INSTALLER" python3 -m aidev_installer verify --json > "$SB/verify.json")
python3 -c 'import json,sys; payload=json.load(open(sys.argv[1])); assert payload["exit_code"] == 0, payload' "$SB/verify.json"

(cd "$PROJECT" && bash "$REPO_ROOT/dev-tools/core/bin/install.sh" --check) > "$SB/install-check.txt" 2>&1 || { cat "$SB/install-check.txt" >&2; exit 1; }
grep -q "managed by ai-dev CLI" "$SB/install-check.txt" || { cat "$SB/install-check.txt" >&2; exit 1; }

EDITED="$PROJECT/.github/agents/aidev-planner.agent.md"
[[ -f "$EDITED" ]] || { printf 'expected Copilot planner artifact is missing\n' >&2; exit 1; }
cp "$EDITED" "$SB/planner.original"
printf '\nlocal edit\n' >> "$EDITED"
set +e
(cd "$PROJECT" && PYTHONPATH="$INSTALLER" python3 -m aidev_installer update --yes --json > "$SB/update-local.json")
LOCAL_RC=$?
set -e
[[ "$LOCAL_RC" == 1 ]] || { cat "$SB/update-local.json" >&2; printf 'expected local-modified exit 1, got %s\n' "$LOCAL_RC" >&2; exit 1; }
grep -q "local-modified" "$SB/update-local.json" || { cat "$SB/update-local.json" >&2; exit 1; }

mkdir -p "$TOOLKIT_COPY"
tar -C "$REPO_ROOT" --exclude=./.git --exclude=./tmp --exclude=./projects-dev-notes -cf - . | tar -C "$TOOLKIT_COPY" -xf -
printf '\ntoolkit template bump\n' >> "$TOOLKIT_COPY/agent-kit/agents/aidev-planner.body.md"
set +e
(cd "$PROJECT" && PYTHONPATH="$TOOLKIT_COPY/dev-tools/installer" python3 -m aidev_installer update --yes --json > "$SB/update-conflict.json")
CONFLICT_RC=$?
set -e
[[ "$CONFLICT_RC" == 1 ]] || { cat "$SB/update-conflict.json" >&2; printf 'expected conflict exit 1, got %s\n' "$CONFLICT_RC" >&2; exit 1; }
grep -q '"action": "conflict"' "$SB/update-conflict.json" || { cat "$SB/update-conflict.json" >&2; exit 1; }
[[ -f "$EDITED.ai-dev-new" ]] || { printf 'conflict sidecar is missing\n' >&2; exit 1; }

cp "$SB/planner.original" "$EDITED"
rm -f "$EDITED.ai-dev-new"
(cd "$PROJECT" && PYTHONPATH="$INSTALLER" python3 -m aidev_installer uninstall --json > "$SB/uninstall.json")
[[ ! -e "$PROJECT/ai-dev/install.lock.json" ]] || { printf 'uninstall left the lock\n' >&2; exit 1; }
STATUS="$(git -C "$PROJECT" status --porcelain)"
[[ -z "$STATUS" ]] || { printf 'uninstall left a dirty tree:\n%s\n' "$STATUS" >&2; exit 1; }

printf 'phase8-installer: PASS\n'
