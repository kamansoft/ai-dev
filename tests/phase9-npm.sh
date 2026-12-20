#!/usr/bin/env bash
# phase9-npm.sh — end-to-end verification of the globally npm-installed @kamansoft/ai-dev
# package. Mirrors tests/phase8-installer.sh but runs every scenario through the
# npm-installed `ai-dev` command with the source checkout NOT on PYTHONPATH and NOT
# referenced by AIDEV_TOOLKIT_ROOT. Requires node, npm, python3 >= 3.10.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
SB="$REPO_ROOT/tmp/phase9-npm"
NPM_DIR="$REPO_ROOT/dev-tools/installer/npm"
PREFIX="$SB/npm-prefix"
PROJECT="$SB/project"
rm -rf "$SB"
mkdir -p "$PROJECT" "$PREFIX"
trap 'rm -rf "$SB"' EXIT

# --- Build the vendor snapshot and pack the tarball ---
(
  cd "$NPM_DIR"
  npm run build >/dev/null 2>&1
  npm pack --pack-destination "$SB" >/dev/null 2>&1
)
TARBALL="$(ls "$SB"/*.tgz 2>/dev/null | head -1)"
[[ -n "$TARBALL" && -f "$TARBALL" ]] || { printf 'npm pack did not produce the tarball\n' >&2; exit 1; }

# --- Install into a scratch prefix (simulates a machine with no ai-dev checkout) ---
npm install --prefix "$PREFIX" "$TARBALL" >/dev/null 2>&1
NPM_BIN="$PREFIX/node_modules/.bin"
PATH="$NPM_BIN:$PATH" export PATH
PYTHONPATH="" unset PYTHONPATH || true
AIDEV_TOOLKIT_ROOT="" unset AIDEV_TOOLKIT_ROOT || true

# --- Confirm ai-dev is on PATH through the npm launcher ---
command -v ai-dev >/dev/null 2>&1 || { printf 'ai-dev not on PATH after install\n' >&2; exit 1; }

mapfile -t TOOL_IDS < <(ai-dev list-tools --json | python3 -c 'import json,sys; print("\n".join(item["id"] for item in json.load(sys.stdin)["tools"]))')
EXPECTED=(antigravity claude copilot cursor kilo opencode)
for tool_id in "${EXPECTED[@]}"; do
  printf '%s\n' "${TOOL_IDS[@]}" | grep -qx "$tool_id" || { printf 'missing strategy: %s\n' "$tool_id" >&2; exit 1; }
done
TOOLS="$(IFS=,; printf '%s' "${TOOL_IDS[*]}")"

# --- init ---
git -C "$PROJECT" init -q -b main
git -C "$PROJECT" config user.name "Phase9 Test"
git -C "$PROJECT" config user.email "phase9@example.invalid"
printf '# phase9 fixture\n' > "$PROJECT/README.md"
git -C "$PROJECT" add README.md
git -C "$PROJECT" commit -q -m "chore: PHASE-9 create fixture"

(cd "$PROJECT" && ai-dev init --yes --tools "$TOOLS" --profile plain --language none) >"$SB/init.txt" 2>&1 || { cat "$SB/init.txt" >&2; exit 1; }
[[ -f "$PROJECT/ai-dev/install.lock.json" ]] || { printf 'init did not write the lock\n' >&2; exit 1; }

# --- verify ---
(cd "$PROJECT" && ai-dev verify --json > "$SB/verify.json") || { printf 'verify failed\n' >&2; exit 1; }
python3 -c 'import json,sys; payload=json.load(open(sys.argv[1])); assert payload["exit_code"] == 0, payload' "$SB/verify.json"

# --- plan is read-only ---
(cd "$PROJECT" && ai-dev plan --json > "$SB/plan.json") || { printf 'plan failed\n' >&2; exit 1; }

# --- update ---
(cd "$PROJECT" && ai-dev update --yes --json > "$SB/update.json") >"$SB/update.txt" 2>&1 || { cat "$SB/update.txt" >&2; exit 1; }

# --- two-project independence: same globally-installed package, two separate projects ---
PROJECT_B="$SB/project-b"
mkdir -p "$PROJECT_B"
git -C "$PROJECT_B" init -q -b main
git -C "$PROJECT_B" config user.name "Phase9 Test"
git -C "$PROJECT_B" config user.email "phase9@example.invalid"
printf '# phase9 fixture b\n' > "$PROJECT_B/README.md"
git -C "$PROJECT_B" add README.md
git -C "$PROJECT_B" commit -q -m "chore: PHASE-9 create fixture b"

(cd "$PROJECT_B" && ai-dev init --yes --tools kilo --profile plain --language none) >"$SB/init-b.txt" 2>&1 || { cat "$SB/init-b.txt" >&2; exit 1; }

# Each project owns its own ai-dev/ copy; VERSION and lock files must live at project-local paths.
LOCK_A="$PROJECT/ai-dev/install.lock.json"
LOCK_B="$PROJECT_B/ai-dev/install.lock.json"
[[ -f "$LOCK_A" ]] || { printf "project-a lock missing: $LOCK_A\n" >&2; exit 1; }
[[ -f "$LOCK_B" ]] || { printf "project-b lock missing: $LOCK_B\n" >&2; exit 1; }
[[ "$(realpath "$LOCK_A")" != "$(realpath "$LOCK_B")" ]] || { printf 'two projects share the same lock file\n' >&2; exit 1; }

VERSION_A="$PROJECT/ai-dev/VERSION"
VERSION_B="$PROJECT_B/ai-dev/VERSION"
[[ -f "$VERSION_A" ]] || { printf "project-a VERSION missing: $VERSION_A\n" >&2; exit 1; }
[[ -f "$VERSION_B" ]] || { printf "project-b VERSION missing: $VERSION_B\n" >&2; exit 1; }

# --- uninstall ---
(cd "$PROJECT" && ai-dev uninstall --yes >"$SB/uninstall.txt" 2>&1) || { cat "$SB/uninstall.txt" >&2; exit 1; }

printf 'phase9-npm: PASS\n'
