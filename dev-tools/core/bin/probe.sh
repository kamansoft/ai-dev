#!/usr/bin/env bash
# probe.sh — run a command in a throwaway container that shares the network of the application, so API calls and their jq, bash and
# python3 tooling run in Docker instead of on the host.
set -euo pipefail

usage() {
  cat <<'EOF'
Usage: probe.sh [--mount <dir>]... [--env <NAME>]... [--rebuild] [--] <command> [args...]

Runs <command> in a throwaway aidev-workbench container (bash, curl, jq, python3, git). When the application container of this repository is
running, the probe joins ITS network namespace, so localhost:<application port> is the application. Otherwise it joins the shared
network, where other projects answer at http://<alias>:<port>.

  --mount <dir>  Bind-mount <dir> (its real path) at the same absolute path, read-write.
                 The first mount is the working directory. Nothing else from the host is visible.
  --env <NAME>   Pass the variable NAME from this shell (its value never appears on the command line).
  --rebuild      Rebuild the image before running (it is built automatically on first use).
  -h, --help     Show this help.

Examples:
  probe.sh sh -c 'curl -s http://localhost:3000/health | jq'
  probe.sh curl -s -o /dev/null -w '%{http_code}\n' http://other-project:3000/health
  probe.sh --mount "$STORY_DIR" --env TEST_USER_TOKEN -- bash scripts/cases.sh

Knobs: AIDEV_PROBE_IMAGE (default: the shared workbench, aidev-workbench:local).
EOF
}

die() { echo "[probe] ERROR: $*" >&2; exit 1; }

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
# shellcheck disable=SC1091
source "$SCRIPT_DIR/lib/config.sh"
source "$SCRIPT_DIR/lib/project-root.sh"
source "$SCRIPT_DIR/lib/state-dir.sh"
IMAGE="${AIDEV_PROBE_IMAGE:-aidev-workbench:local}"
# shellcheck source=../../workbench/lib/workbench-image.sh
source "$SCRIPT_DIR/../../workbench/lib/workbench-image.sh"

mounts=(); envs=(); rebuild=false
while [[ $# -gt 0 ]]; do
  case "$1" in
    --mount)   [[ $# -ge 2 ]] || die "--mount needs a directory"; mounts+=("$2"); shift 2 ;;
    --env)     [[ $# -ge 2 ]] || die "--env needs a variable name"; envs+=("$2"); shift 2 ;;
    --rebuild) rebuild=true; shift ;;
    -h|--help) usage; exit 0 ;;
    --)        shift; break ;;
    *)         break ;;
  esac
done
[[ $# -gt 0 ]] || die "no command given (see --help)"
docker info >/dev/null 2>&1 || die "Docker daemon not reachable"

# Where does the probe run? The application's namespace when it is up, else the shared network.
net="$AIDEV_NETWORK"
if root="$(resolve_project_root 2>/dev/null)"; then
  state="$(resolve_state_dir "$root")"
  [[ -f "$state/project.env" ]] && load_project_env "$state/project.env"
  if [[ -n "${AIDEV_APP_SERVICE:-}" ]]; then
    cid="$(cd "$root" && docker compose ps -q --status running "$AIDEV_APP_SERVICE" 2>/dev/null | head -n1 || true)"
    [[ -n "$cid" ]] && net="container:$cid"
  fi
fi
[[ "$net" == container:* ]] || docker network inspect "$net" >/dev/null 2>&1 || die "network $net does not exist yet (start an application with run.sh up first)"

if [[ "$IMAGE" == "$WB_IMAGE" ]]; then
  if [[ "$rebuild" == true ]]; then wb_ensure_image --rebuild; else wb_ensure_image; fi
elif [[ "$rebuild" == true ]] || ! docker image inspect "$IMAGE" >/dev/null 2>&1; then
  echo "[probe] building $IMAGE ..." >&2
  docker build -q -t "$IMAGE" "$SCRIPT_DIR/../probe" >/dev/null
fi

args=(--rm -i --network "$net" --user "$(id -u):$(id -g)")
workdir=""
for dir in "${mounts[@]}"; do
  real="$(realpath -e -- "$dir" 2>/dev/null)" || die "--mount path not found: $dir"
  [[ -d "$real" ]] || die "--mount path is not a directory: $dir"
  args+=(-v "$real:$real")
  [[ -n "$workdir" ]] || workdir="$real"
done
[[ -z "$workdir" ]] || args+=(-w "$workdir")
for name in "${envs[@]}"; do
  [[ "$name" =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]] || die "invalid --env name: $name"
  args+=(-e "$name")
done

exec docker run "${args[@]}" "$IMAGE" "$@"
