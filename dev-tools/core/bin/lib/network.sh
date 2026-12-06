#!/usr/bin/env bash
# network.sh — the shared Docker network every wired project and stack joins. Source after config.sh.
set -euo pipefail

# network_exists — 0 when the network is there.
network_exists() { docker network inspect "$AIDEV_NETWORK" >/dev/null 2>&1; }

# ensure_network — create the network with the configured subnet when missing. Idempotent. Fails with a hint when the subnet is taken.
ensure_network() {
  network_exists && return 0
  docker network create --subnet "$AIDEV_SUBNET" "$AIDEV_NETWORK" >/dev/null 2>&1 \
    || { echo "[network] ERROR: could not create $AIDEV_NETWORK on $AIDEV_SUBNET (range in use?). Set AIDEV_SUBNET in config/ai-dev.local.env." >&2; return 1; }
  echo "[network] created $AIDEV_NETWORK ($AIDEV_SUBNET)" >&2
}

# compose_version_ok — Docker Compose 2.24 or newer (needed for the !override tag in the override file).
compose_version_ok() {
  local v; v="$(docker compose version --short 2>/dev/null || true)"; v="${v#v}"
  [[ -n "$v" ]] && [[ "$(printf '%s\n2.24\n' "$v" | sort -V | head -n1)" == "2.24" ]]
}
