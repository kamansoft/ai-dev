#!/usr/bin/env bash
#
# dgit.sh — run git INSIDE the running project container, from your host.
#
# Why: many of these projects run git hooks (e.g. husky pre-commit: prettier +
# eslint --fix + pnpm audit) that need the container's toolchain (Node, pnpm).
# Running git on the host (different toolchain) fails. This wrapper forwards any
# git command into the running app container so hooks execute correctly.
#
# Generic by design: nothing about a specific project is hardcoded. The service
# name, compose profile(s), repo root and in-container working directory are all
# discovered from the project's docker compose configuration, so you can drop
# this script into any compose-based repo (or move it around) and it still works.
#
# Optional overrides (env vars) if auto-detection ever guesses wrong:
#   AIDEV_DGIT_SERVICE=<service>   force the compose service to exec into
#   AIDEV_DGIT_WORKDIR=<path>      force the in-container working directory
#   AIDEV_DGIT_NO_INSTALL=1        never auto-install git/ssh in the container
#
# Usage (run from anywhere inside the repo):
#   ./path/to/dgit.sh status
#   ./path/to/dgit.sh add -A
#   ./path/to/dgit.sh commit -m "feat(scope): TICKET ..."
#   ./path/to/dgit.sh --no-pager log --oneline -5
#
set -euo pipefail

die() { printf '\033[31m[dgit] %s\033[0m\n' "$*" >&2; exit 1; }
info() { printf '\033[36m[dgit] %s\033[0m\n' "$*"; }
ok() { printf '\033[32m[dgit] %s\033[0m\n' "$*"; }

# --- preconditions ----------------------------------------------------------
command -v docker >/dev/null 2>&1 || die "Docker is not installed or not on PATH."
docker info >/dev/null 2>&1 || die "Docker daemon is not reachable. Start Docker and retry."
[[ $# -gt 0 ]] || die "No git command given. Example: $(basename "$0") status"

# --- 1. locate the repo root (dir that holds the compose file) --------------
resolve_dir() {
  # resolve symlinks so the script works even if invoked through one
  local src="${BASH_SOURCE[0]}"
  while [[ -h "$src" ]]; do
    local dir; dir="$(cd -P "$(dirname "$src")" && pwd)"
    src="$(readlink "$src")"; [[ "$src" != /* ]] && src="$dir/$src"
  done
  cd -P "$(dirname "$src")" && pwd
}
SCRIPT_DIR="$(resolve_dir)"

# Repo = where the user stands (git toplevel of $PWD); the script itself lives in the shared folder.
# shellcheck source=./lib/config.sh
source "$SCRIPT_DIR/lib/config.sh"
# shellcheck source=./lib/project-root.sh
source "$SCRIPT_DIR/lib/project-root.sh"
REPO_ROOT="$(resolve_project_root)" || die "Run dgit.sh from inside a project repo (or set AIDEV_REPO_ROOT)."
cd "$REPO_ROOT"

# --- 2. silence compose interpolation warnings (generic + safe) -------------
# Scan the compose files for ${VAR} references and default any that are BOTH
# unset in the shell AND not defined in .env to an empty string (which is exactly
# what compose would use anyway). We never override real values, and we only grep
# .env for the KEY name — never its value — so no secret is read.
ENV_FILE="$REPO_ROOT/.env"
while IFS= read -r _var; do
  [[ -z "$_var" ]] && continue
  [[ -n "${!_var:-}" ]] && continue
  [[ -f "$ENV_FILE" ]] && grep -qE "^[[:space:]]*${_var}=" "$ENV_FILE" && continue
  export "${_var}="
done < <(grep -rhoE '\$\{[A-Za-z_][A-Za-z0-9_]*' \
  "$REPO_ROOT"/docker-compose*.y*ml "$REPO_ROOT"/compose*.y*ml 2>/dev/null \
  | sed -E 's/^\$\{//' | sort -u)

# --- 3. enable ALL declared profiles so any service is resolvable -----------
PROFILE_FLAGS=()
while IFS= read -r _p; do
  [[ -n "$_p" ]] && PROFILE_FLAGS+=(--profile "$_p")
done < <(docker compose config --profiles 2>/dev/null || true)

compose() { docker compose "${PROFILE_FLAGS[@]}" "$@"; }

container_id() { compose ps -q "$1" 2>/dev/null || true; }
is_running() {
  local cid; cid="$(container_id "$1")"
  [[ -n "$cid" ]] && [[ "$(docker inspect -f '{{.State.Running}}' "$cid" 2>/dev/null)" == "true" ]]
}

# Ensure a git binary exists inside the container. Slim images (e.g. Alpine node)
# ship without git, which breaks `git exec`. Install it once for the running
# container instance (as root, regardless of the service's runtime user), using
# whichever package manager the image provides. Idempotent: a no-op when git is
# already present. Set AIDEV_DGIT_NO_INSTALL=1 to skip and fail fast instead.
ensure_git_in_container() {
  local cid="$1"
  docker exec "$cid" sh -c 'command -v git >/dev/null 2>&1' && return 0
  [[ "${AIDEV_DGIT_NO_INSTALL:-0}" == "1" ]] \
    && die "git is not installed in the container and AIDEV_DGIT_NO_INSTALL=1. Install it in the image, or unset the flag."
  info "git not found in the container image; installing it (one-time for this container instance)…"
  if docker exec -u 0 "$cid" sh -c 'command -v apk >/dev/null 2>&1'; then
    docker exec -u 0 "$cid" sh -c 'apk add --no-cache git' >/dev/null 2>&1
  elif docker exec -u 0 "$cid" sh -c 'command -v apt-get >/dev/null 2>&1'; then
    docker exec -u 0 "$cid" sh -c 'apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq git' >/dev/null 2>&1
  elif docker exec -u 0 "$cid" sh -c 'command -v dnf >/dev/null 2>&1'; then
    docker exec -u 0 "$cid" sh -c 'dnf install -y -q git' >/dev/null 2>&1
  else
    die "No supported package manager (apk/apt-get/dnf) found to install git in the container."
  fi
  docker exec "$cid" sh -c 'command -v git >/dev/null 2>&1' \
    || die "git installation in the container did not succeed."
  ok "git installed in the container."
}

# Ensure an ssh client exists inside the container. Slim images (e.g. Alpine
# node) ship without it, which breaks `git push`/`git fetch` over SSH remotes
# ("cannot run ssh: No such file or directory"). Install it once for the running
# container instance (as root), using whichever package manager the image
# provides. Idempotent: a no-op when ssh is already present. Set
# AIDEV_DGIT_NO_INSTALL=1 to skip and fail fast instead.
ensure_ssh_in_container() {
  local cid="$1"
  docker exec "$cid" sh -c 'command -v ssh >/dev/null 2>&1' && return 0
  [[ "${AIDEV_DGIT_NO_INSTALL:-0}" == "1" ]] \
    && die "ssh is not installed in the container and AIDEV_DGIT_NO_INSTALL=1. Install openssh-client in the image, or unset the flag."
  info "ssh client not found in the container image; installing it (one-time for this container instance)…"
  if docker exec -u 0 "$cid" sh -c 'command -v apk >/dev/null 2>&1'; then
    docker exec -u 0 "$cid" sh -c 'apk add --no-cache openssh-client' >/dev/null 2>&1
  elif docker exec -u 0 "$cid" sh -c 'command -v apt-get >/dev/null 2>&1'; then
    docker exec -u 0 "$cid" sh -c 'apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq openssh-client' >/dev/null 2>&1
  elif docker exec -u 0 "$cid" sh -c 'command -v dnf >/dev/null 2>&1'; then
    docker exec -u 0 "$cid" sh -c 'dnf install -y -q openssh-clients' >/dev/null 2>&1
  else
    die "No supported package manager (apk/apt-get/dnf) found to install ssh in the container."
  fi
  docker exec "$cid" sh -c 'command -v ssh >/dev/null 2>&1' \
    || die "ssh installation in the container did not succeed."
  ok "ssh client installed in the container."
}

# --- 4. detect the app service ----------------------------------------------
# Priority: explicit override → a running container that is a git worktree →
# compose service whose build target is "development" → first service with a
# build section → first service overall.
detect_service_from_config() {
  local json svc
  json="$(compose config --format json 2>/dev/null || true)"
  [[ -z "$json" ]] && return 1
  if command -v jq >/dev/null 2>&1; then
    svc="$(printf '%s' "$json" | jq -r '
      (.services // {}) | to_entries
      | (map(select(.value.build.target == "development")) as $d
         | if ($d | length) > 0 then $d
           else map(select(.value.build != null)) end)
      | (.[0].key // empty)')"
    [[ -n "$svc" ]] && { printf '%s\n' "$svc"; return 0; }
  fi
  return 1
}

detect_running_git_service() {
  local svc cid
  while IFS= read -r svc; do
    [[ -z "$svc" ]] && continue
    is_running "$svc" || continue
    cid="$(container_id "$svc")"
    docker exec "$cid" git rev-parse --show-toplevel >/dev/null 2>&1 || continue
    printf '%s\n' "$svc"; return 0
  done < <(compose config --services 2>/dev/null)
  return 1
}

SERVICE="${AIDEV_DGIT_SERVICE:-}"
[[ -z "$SERVICE" ]] && SERVICE="$(detect_running_git_service || true)"
[[ -z "$SERVICE" ]] && SERVICE="$(detect_service_from_config || true)"
[[ -z "$SERVICE" ]] && SERVICE="$(compose config --services 2>/dev/null | head -1 || true)"
[[ -n "$SERVICE" ]] || die "Could not determine the app service. Set AIDEV_DGIT_SERVICE=<service>."
info "Service: $SERVICE"

# --- 5. ensure the container is running -------------------------------------
start_stack() {
  info "Starting '$SERVICE' (compose resolves its declared dependencies)..."
  local runner="$SCRIPT_DIR/run.sh"
  if [[ -x "$runner" ]]; then
    info "Using the toolkit launcher: ai-dev/dev-tools/core/bin/run.sh up"
    "$runner" up
  else
    compose up --build -d "$SERVICE"
  fi
}

if ! is_running "$SERVICE"; then
  info "The '$SERVICE' container is not running."
  reply=""
  [[ -t 0 ]] && read -r -p "[dgit] Start it now with the project's local rules? [y/N] " reply < /dev/tty || true
  case "$reply" in
    [yY] | [yY][eE][sS])
      start_stack
      info "Waiting for '$SERVICE' to become ready..."
      for _ in $(seq 1 30); do is_running "$SERVICE" && break; sleep 2; done
      is_running "$SERVICE" || die "'$SERVICE' did not come up. Check: docker compose ${PROFILE_FLAGS[*]} logs $SERVICE"
      ;;
    *)
      cat >&2 <<EOF
[dgit] Not started. Start it with the project's local rules, then re-run. Typically:

  docker compose ${PROFILE_FLAGS[*]} up --build -d $SERVICE

(See the project's docs and ai-dev/README.md for prerequisites.)
EOF
      exit 1
      ;;
  esac
fi
ok "'$SERVICE' container is running."

# --- 6. detect the in-container working directory (git worktree root) -------
CID="$(container_id "$SERVICE")"
ensure_git_in_container "$CID"
ensure_ssh_in_container "$CID"
CONTAINER_WORKDIR="${AIDEV_DGIT_WORKDIR:-}"
if [[ -z "$CONTAINER_WORKDIR" ]]; then
  CONTAINER_WORKDIR="$(docker exec "$CID" git rev-parse --show-toplevel 2>/dev/null || true)"
fi
[[ -z "$CONTAINER_WORKDIR" ]] && CONTAINER_WORKDIR="$(docker inspect -f '{{.Config.WorkingDir}}' "$CID" 2>/dev/null || true)"
[[ -n "$CONTAINER_WORKDIR" ]] || die "Could not determine the in-container repo path. Set AIDEV_DGIT_WORKDIR=<path>."
info "Workdir: $CONTAINER_WORKDIR"

# --- 7. forward git into the container with the host identity ---------------
GIT_NAME="$(git config user.name 2>/dev/null || true)"
GIT_EMAIL="$(git config user.email 2>/dev/null || true)"

git_opts=(-C "$CONTAINER_WORKDIR")
[[ -n "$GIT_NAME" ]] && git_opts+=(-c "user.name=$GIT_NAME")
[[ -n "$GIT_EMAIL" ]] && git_opts+=(-c "user.email=$GIT_EMAIL")
[[ -z "$GIT_NAME" || -z "$GIT_EMAIL" ]] && info "Host git user.name/user.email not fully set; the container's git config will be used."

# Allocate a TTY only when interactive (needed for e.g. commit editor).
exec_flags=()
[[ -t 0 && -t 1 ]] || exec_flags+=(-T)

info "Running: git ${*}"
compose exec "${exec_flags[@]}" "$SERVICE" git "${git_opts[@]}" "$@"
