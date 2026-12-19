#!/usr/bin/env bash
# lib.sh: shared helpers of the vector stack scripts (source, don't run). Loads the toolkit config and names the pieces of the stack.
set -euo pipefail
VS_BIN="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
VS_DIR="$(cd "$VS_BIN/.." && pwd -P)"
CORE_LIB="$VS_DIR/../core/bin/lib"
# shellcheck disable=SC1091
source "$CORE_LIB/config.sh"
source "$CORE_LIB/project-root.sh"
source "$CORE_LIB/network.sh"

VS_COMPOSE_PROJECT="${AIDEV_PREFIX}-vector"
VS_COMPOSE_FILE="$VS_DIR/docker-compose.vector.yml"
VS_STATE_DIR="$VS_DIR/state"
VS_ROOTS_OVERRIDE="$VS_STATE_DIR/compose.roots.yml"
VS_ROOTS_LIST="$VS_STATE_DIR/roots.list"
VS_REGISTRY="$VS_STATE_DIR/projects.json"
VS_CONTAINER="${AIDEV_PREFIX}-vector"
VS_EXCLUDES_FILE="$AIDEV_HOME/config/index-excludes.txt"
QDRANT_HOST_URL="http://127.0.0.1:${AIDEV_QDRANT_HTTP_PORT}"
OLLAMA_PORT="${AIDEV_OLLAMA_PORT:-11434}"

# Variables the compose file interpolates.
export AIDEV_PREFIX AIDEV_NETWORK AIDEV_SUBNET AIDEV_QDRANT_HTTP_PORT AIDEV_QDRANT_GRPC_PORT AIDEV_OLLAMA_PORT AIDEV_EMBEDDING_MODEL
# The notes folder the vector stack mounts: in the toolkit when it is still on this machine,
# in the runtime copy's own local-dev folder when it is not.
if [[ -n "${AIDEV_TOOLKIT_HOME:-}" ]]; then
  AIDEV_NOTES_DIR="$AIDEV_TOOLKIT_HOME/projects-dev-notes"
elif [[ "${AIDEV_RUNTIME_COPY:-false}" == true ]]; then
  AIDEV_NOTES_DIR="$AIDEV_HOME/local-dev/notes"
else
  AIDEV_NOTES_DIR="$AIDEV_HOME/projects-dev-notes"
fi
export AIDEV_NOTES_DIR

vs_info() { echo "[vector-stack] $*" >&2; }
vs_die() { echo "[vector-stack] ERROR: $*" >&2; exit 1; }
vs_docker_ok() { docker info >/dev/null 2>&1 || vs_die "Docker daemon not reachable"; }

vs_compose() {
  local files=(-f "$VS_COMPOSE_FILE"); [[ -f "$VS_ROOTS_OVERRIDE" ]] && files+=(-f "$VS_ROOTS_OVERRIDE")
  docker compose -p "$VS_COMPOSE_PROJECT" "${files[@]}" "$@"
}
vs_container_running() { [[ "$(docker inspect -f '{{.State.Running}}' "$VS_CONTAINER" 2>/dev/null || true)" == true ]]; }
vs_container_healthy() { [[ "$(docker inspect -f '{{.State.Health.Status}}' "$VS_CONTAINER" 2>/dev/null || true)" == healthy ]]; }

vs_require_yes() { [[ "${VS_CONFIRM:-}" == true ]] || vs_die "$1 is destructive and requires --yes."; }
vs_valid_project() { [[ "$1" =~ ^[A-Za-z0-9][A-Za-z0-9._-]*$ ]]; }
vs_collection_for() { printf '%s-%s\n' "$AIDEV_PREFIX" "$1"; }

# ---- exclusions -------------------------------------------------------------------------------------------------------------------

# vs_excludes_json [extra-comma-list] — the exclusion patterns as a JSON array: config/index-excludes.txt plus the project's extras.
vs_excludes_json() {
  { grep -vE '^[[:space:]]*(#|$)' "$VS_EXCLUDES_FILE" 2>/dev/null || true; tr ',' '\n' <<<"${1:-}" | sed '/^[[:space:]]*$/d'; } | jq -R . | jq -sc .
}

# ---- workspace roots --------------------------------------------------------------------------------------------------------------

# vs_root_refusal <absolute-real-path> — prints why a folder must not be mounted into the container; prints nothing when it is fine.
vs_root_refusal() {
  local d="$1"
  case "$d" in
    /|/home|/tmp) echo "too broad"; return ;;
    /bin|/bin/*|/boot|/boot/*|/dev|/dev/*|/etc|/etc/*|/lib|/lib/*|/lib64|/lib64/*|/proc|/proc/*|/root|/root/*|/run|/run/*|/sbin|/sbin/*|/sys|/sys/*|/usr|/usr/*|/var|/var/*|/opt|/opt/*|/qdrant|/qdrant/*|/data|/data/*|/notes|/notes/*)
      echo "a system folder, or one the container uses itself"; return ;;
  esac
  if [[ "$d" == "$HOME" || "$HOME" == "$d"/* ]]; then echo "it contains your home folder (keys, tokens)"; return; fi
  [[ "$d" == *[:\"\']* ]] && echo "the path contains a character that cannot be mounted" || true
}

# vs_collect_roots [repo-root] — prints the folders to mount, one per line. Configured roots win; when none are configured the roots
# are the parents of the repositories the stack was started from (remembered in roots.list), the given repository's parent included.
vs_collect_roots() {
  local repo="${1:-}" r d why list=()
  if [[ -n "${AIDEV_WORKSPACE_ROOTS:-}" ]]; then
    IFS=':' read -ra cfg <<<"$AIDEV_WORKSPACE_ROOTS"
    for r in "${cfg[@]}"; do
      [[ -z "$r" ]] && continue
      d="$(cd "$r" 2>/dev/null && pwd -P)" || vs_die "AIDEV_WORKSPACE_ROOTS: '$r' is not a folder"
      why="$(vs_root_refusal "$d")"; [[ -z "$why" ]] || vs_die "AIDEV_WORKSPACE_ROOTS: '$d' is refused: $why"
      list+=("$d")
    done
  else
    if [[ -f "$VS_ROOTS_LIST" ]]; then
      while IFS= read -r r; do
        [[ -z "$r" ]] && continue
        d="$(cd "$r" 2>/dev/null && pwd -P)" || { vs_info "note: remembered root '$r' no longer exists, skipped"; continue; }
        list+=("$d")
      done < "$VS_ROOTS_LIST"
    fi
    if [[ -n "$repo" ]]; then
      d="$(dirname "$repo")"; why="$(vs_root_refusal "$d")"
      if [[ -n "$why" ]]; then
        vs_info "note: the parent folder of the repository ($d) is refused ($why): mounting the repository itself"
        d="$repo"; why="$(vs_root_refusal "$d")"; [[ -z "$why" ]] || vs_die "'$d' cannot be mounted: $why. Set AIDEV_WORKSPACE_ROOTS."
      fi
      list+=("$d")
    fi
  fi
  printf '%s\n' "${list[@]:-}" | sed '/^$/d' | sort -u
}

# vs_write_roots <roots...> — generates compose.roots.yml (read-only bind mounts at the same path) and remembers the roots.
vs_write_roots() {
  mkdir -p "$VS_STATE_DIR"
  if [[ $# -eq 0 ]]; then rm -f "$VS_ROOTS_OVERRIDE"; return 0; fi
  printf '%s\n' "$@" | jq -R '{type:"bind", source:., target:., read_only:true}' | jq -s '{services:{vector:{volumes:.}}}' > "$VS_ROOTS_OVERRIDE"
  [[ -n "${AIDEV_WORKSPACE_ROOTS:-}" ]] || printf '%s\n' "$@" > "$VS_ROOTS_LIST"
}

# vs_mounted_ro — the folders the running container has mounted read-only.
vs_mounted_ro() { docker inspect -f '{{range .Mounts}}{{if not .RW}}{{.Destination}}{{"\n"}}{{end}}{{end}}' "$VS_CONTAINER" 2>/dev/null || true; }

# vs_path_mounted <path> — 0 when the path is inside a folder the running container can read.
vs_path_mounted() {
  local m; while IFS= read -r m; do [[ -n "$m" && ( "$1" == "$m" || "$1" == "$m"/* ) ]] && return 0; done < <(vs_mounted_ro); return 1
}

# ---- Ollama -----------------------------------------------------------------------------------------------------------------------

# vs_ollama_ip — a host IP where Ollama answers FROM a container. `host.docker.internal` (the Docker bridge gateway) is often blocked by a
# firewall for native services while the machine's routable address works, so the host's addresses are probed. Prints the first that answers.
vs_ollama_ip() {
  local cand=() ip seen=" "
  [[ -n "${AIDEV_OLLAMA_HOST_IP:-}" ]] && cand+=("$AIDEV_OLLAMA_HOST_IP")
  ip="$(ip -4 route get 1.1.1.1 2>/dev/null | awk '{for (i = 1; i <= NF; i++) if ($i == "src") { print $(i + 1); exit }}')"
  [[ -n "$ip" ]] && cand+=("$ip")
  while IFS= read -r ip; do [[ -n "$ip" ]] && cand+=("$ip"); done < <(ip -4 -o addr show scope global 2>/dev/null | awk '{print $4}' | cut -d/ -f1)
  cand+=("172.17.0.1")
  for ip in "${cand[@]}"; do
    case "$seen" in *" $ip "*) continue ;; esac; seen+="$ip "
    if curl -sf --connect-timeout 2 -o /dev/null "http://$ip:$OLLAMA_PORT/api/tags" 2>/dev/null; then printf '%s\n' "$ip"; return 0; fi
  done
  return 1
}

# ---- bring the stack up -----------------------------------------------------------------------------------------------------------

# vs_ensure_up [repo-root] — idempotent. Creates the network, mounts the roots, finds Ollama, starts the container, waits for health.
vs_ensure_up() {
  local repo="${1:-}" ip roots
  vs_docker_ok
  mkdir -p "$AIDEV_NOTES_DIR"
  local roots_out; roots_out="$(vs_collect_roots "$repo")" || exit 1
  roots=(); [[ -z "$roots_out" ]] || mapfile -t roots <<<"$roots_out"
  ensure_network || vs_die "network not available"
  vs_write_roots "${roots[@]}"
  if ip="$(vs_ollama_ip)"; then
    export AIDEV_OLLAMA_HOST_IP="$ip"; vs_info "Ollama host IP: $ip (container host.docker.internal)"
  else
    vs_info "WARNING: Ollama is not reachable on port $OLLAMA_PORT from the host's addresses. The stack starts, but indexing and code search need it."
  fi
  local up=(up -d); [[ "${VS_FORCE_BUILD:-false}" == true ]] && up+=(--build)
  vs_info "Starting $VS_CONTAINER (builds the image the first time) ..."
  vs_compose "${up[@]}" >&2
  local i; for i in $(seq 1 60); do vs_container_healthy && break; sleep 2; done
  vs_container_healthy || vs_die "$VS_CONTAINER did not become healthy. Look at: docker logs $VS_CONTAINER"
}

# ---- project context --------------------------------------------------------------------------------------------------------------

# vs_env_get <file> <KEY> — a value from a project.env, without exporting anything.
vs_env_get() { sed -n "s/^$2=//p" "$1" 2>/dev/null | head -n1; }

# vs_resolve_project_context — sets VS_PROJECT, VS_REPO, VS_SOURCE_PATH (unless given) and VS_EXTRA_EXCLUDES. The project must be wired.
vs_resolve_project_context() {
  local cwd_mode=false pe src
  if [[ -z "${VS_PROJECT:-}" ]]; then
    VS_REPO="$(resolve_project_root)" || exit 1
    VS_PROJECT="$(resolve_project_name "$VS_REPO")"; cwd_mode=true
  fi
  vs_valid_project "$VS_PROJECT" || vs_die "invalid project name: '$VS_PROJECT'"
  pe="$(resolve_state_dir_for_project "$VS_PROJECT")/project.env"
  [[ -f "$pe" ]] || vs_die "'$VS_PROJECT' is not wired (no $pe). Run dev-tools/core/bin/install.sh in the repository."
  [[ -n "${VS_REPO:-}" ]] || VS_REPO="$(vs_env_get "$pe" AIDEV_REPO_PATH)"
  if [[ -z "${VS_SOURCE_PATH:-}" ]]; then
    [[ -n "$VS_REPO" && -d "$VS_REPO" ]] || vs_die "the repository of '$VS_PROJECT' is not known or not a folder (AIDEV_REPO_PATH in its project.env). Pass --path."
    src="$(vs_env_get "$pe" AIDEV_SOURCE_DIR)"; [[ "$cwd_mode" == true && -n "${AIDEV_SOURCE_DIR:-}" ]] && src="$AIDEV_SOURCE_DIR"
    if [[ -z "$src" || "$src" == . ]]; then VS_SOURCE_PATH="$VS_REPO"; else VS_SOURCE_PATH="$VS_REPO/$src"; fi
  fi
  VS_EXTRA_EXCLUDES="$(vs_env_get "$pe" AIDEV_INDEX_EXCLUDES_EXTRA)"
}

# ---- Qdrant and registry ----------------------------------------------------------------------------------------------------------

# vs_freshness <folder> <iso-timestamp> — prints "<state> <files-changed-since>": fresh, stale, never (no timestamp), unknown (no folder).
vs_freshness() {
  local dir="$1" ts="${2:-}" n
  [[ -n "$ts" ]] || { echo "never 0"; return; }
  [[ -d "$dir" ]] || { echo "unknown 0"; return; }
  n="$(find "$dir" \( -name node_modules -o -name dist -o -name .git -o -name vendor -o -name .venv \) -prune -o -type f -newermt "$ts" -print 2>/dev/null | wc -l)"
  if [[ "$n" -eq 0 ]]; then echo "fresh 0"; else echo "stale $n"; fi
}

vs_collections() { curl -sf "${QDRANT_HOST_URL}/collections" | jq -r '.result.collections[].name' 2>/dev/null || true; }
vs_delete_collection() {
  local code; code="$(curl -s -o /dev/null -w '%{http_code}' -X DELETE "${QDRANT_HOST_URL}/collections/$1" || true)"
  if [[ "$code" == 200 ]]; then vs_info "  deleted collection: $1"; else vs_info "  warning: DELETE $1 gave HTTP $code"; fi
}

vs_registry_set() { # <project> <collection> <source-path>
  mkdir -p "$VS_STATE_DIR"; [[ -s "$VS_REGISTRY" ]] || echo '{}' > "$VS_REGISTRY"
  local tmp; tmp="$(mktemp "$VS_STATE_DIR/.projects.XXXXXX")"
  jq --arg p "$1" --arg c "$2" --arg s "$3" --arg t "$(date -u +%Y-%m-%dT%H:%M:%SZ)" '.[$p] = {collection:$c, sourcePath:$s, lastIndexedAt:$t}' "$VS_REGISTRY" > "$tmp" && mv "$tmp" "$VS_REGISTRY"
}
vs_registry_unset() {
  [[ -s "$VS_REGISTRY" ]] || return 0
  local tmp; tmp="$(mktemp "$VS_STATE_DIR/.projects.XXXXXX")"; jq --arg p "$1" 'del(.[$p])' "$VS_REGISTRY" > "$tmp" && mv "$tmp" "$VS_REGISTRY"
}
