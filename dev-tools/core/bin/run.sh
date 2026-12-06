#!/usr/bin/env bash
# run.sh — start, stop and inspect the application of a compose-app repository, from anywhere inside it.
#   run.sh up [--build]     make sure the shared network exists, then start the application service (docker compose up -d)
#   run.sh stop             stop the application service
#   run.sh logs [service]   follow the logs (default: the application service)
#   run.sh status           containers of this project, with the host port and the network alias
#   run.sh doctor           check the prerequisites and say what to fix
# Needs the repository to be wired (install.sh) with profile compose-app. Never prints environment values.
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
# shellcheck disable=SC1091
for lib in config project-root state-dir profile network; do source "$SCRIPT_DIR/lib/$lib.sh"; done

die() { echo "[run] ERROR: $*" >&2; exit 1; }
REPO_ROOT="$(resolve_project_root)" || exit 1
STATE_DIR="$(resolve_state_dir "$REPO_ROOT")"
[[ -f "$STATE_DIR/project.env" ]] || die "this repository is not wired yet. Run: ai-dev/dev-tools/core/bin/install.sh"
load_project_env "$STATE_DIR/project.env"
[[ "${AIDEV_PROFILE:-}" == compose-app ]] || die "profile is '${AIDEV_PROFILE:-unknown}': run.sh only starts compose-app repositories (a compose file with a service built from source)"
SERVICE="${AIDEV_APP_SERVICE:?AIDEV_APP_SERVICE missing in project.env}"
docker info >/dev/null 2>&1 || die "Docker daemon not reachable"
cd "$REPO_ROOT"

cmd="${1:-help}"; shift || true
case "$cmd" in
  up)
    build=""; for a in "$@"; do [[ "$a" == --build ]] && build="--build" || die "unknown option: $a"; done
    compose_version_ok || die "Docker Compose 2.24 or newer is required (found: $(docker compose version --short 2>/dev/null || echo none))"
    [[ -f docker-compose.override.yaml ]] || die "docker-compose.override.yaml is missing. Run: ai-dev/dev-tools/core/bin/install.sh"
    ensure_network || exit 1
    # The database of this project: create it when the data stack is running, otherwise say how to start it.
    if [[ "$(docker inspect -f '{{.State.Health.Status}}' "${AIDEV_PREFIX}-postgres" 2>/dev/null || true)" == healthy ]]; then
      bash "$SCRIPT_DIR/../../data/bin/seed.sh" "${AIDEV_PGDATABASE:-}" --quiet || echo "[run] WARNING: could not prepare the database (continuing)" >&2
    else
      echo "[run] note: the data stack is not running, so no database was prepared. If the application needs one: ai-dev/dev-tools/data/bin/up.sh, then run.sh up again" >&2
    fi
    docker compose up -d $build "$SERVICE"
    # Return only when the application answers (any HTTP status), so the next command can use it. Skip with AIDEV_UP_WAIT_SECONDS=0.
    wait_s="${AIDEV_UP_WAIT_SECONDS:-60}"
    if [[ "$wait_s" =~ ^[0-9]+$ && "$wait_s" -gt 0 && -n "${AIDEV_API_PORT:-}" ]]; then
      echo "[run] waiting for $SERVICE to answer on port $AIDEV_API_PORT (up to ${wait_s}s) ..." >&2
      answered=false
      for _ in $(seq 1 "$wait_s"); do
        code="$(curl -s -o /dev/null -m 2 -w '%{http_code}' "http://127.0.0.1:$AIDEV_API_PORT/" 2>/dev/null || true)"
        if [[ -n "$code" && "$code" != 000 ]]; then answered=true; break; fi
        sleep 1
      done
      $answered || echo "[run] note: $SERVICE did not answer HTTP within ${wait_s}s (not an HTTP service, or still starting): see run.sh logs" >&2
    fi
    echo "[run] $SERVICE is up: http://localhost:${AIDEV_API_PORT:-?} (host) and http://${AIDEV_APP_ALIAS:-$SERVICE}:${AIDEV_APP_PORT:-?} (from other projects on $AIDEV_NETWORK)"
    ;;
  stop) docker compose stop "$SERVICE" ;;
  logs) exec docker compose logs -f "${1:-$SERVICE}" ;;
  status)
    docker compose ps
    echo "host port ${AIDEV_API_PORT:-?} -> ${AIDEV_APP_PORT:-?}; health ${AIDEV_HEALTH_PORT:-?} -> ${AIDEV_APP_HEALTH_PORT:-?}; alias ${AIDEV_APP_ALIAS:-?} on $AIDEV_NETWORK"
    ;;
  doctor)
    bad=0
    ok() { printf '  ✓ %s\n' "$*"; }; no() { printf '  ✗ %s\n      hint: %s\n' "$1" "$2"; bad=$((bad + 1)); }
    echo "run.sh doctor ($(basename "$REPO_ROOT"))"
    compose_version_ok && ok "Docker Compose $(docker compose version --short) (>= 2.24)" || no "Docker Compose older than 2.24" "upgrade Docker Compose"
    network_exists && ok "network $AIDEV_NETWORK exists" || no "network $AIDEV_NETWORK is missing" "run.sh up creates it"
    [[ -f docker-compose.override.yaml ]] && ok "docker-compose.override.yaml present" || no "override missing" "run install.sh"
    docker compose config --services 2>/dev/null | grep -qx "$SERVICE" && ok "compose service '$SERVICE' exists" || no "compose service '$SERVICE' not found" "set AIDEV_APP_SERVICE in project.env"
    [[ -n "${AIDEV_API_PORT:-}" ]] && ok "host port $AIDEV_API_PORT (registry)" || no "no host port in project.env" "run install.sh"
    [[ $bad -eq 0 ]] && echo "doctor: no problems" || echo "doctor: $bad problem(s)"
    [[ $bad -eq 0 ]]
    ;;
  *) sed -n '2,8p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//' ;;
esac
