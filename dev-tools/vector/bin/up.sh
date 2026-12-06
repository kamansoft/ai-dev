#!/usr/bin/env bash
# up.sh: start the shared vector stack (idempotent).
#   up.sh [--rebuild]
# Run it from a wired repository the first time: the parent folder of that repository becomes a read-only workspace root (or set
# AIDEV_WORKSPACE_ROOTS in config/ai-dev.local.env). --rebuild rebuilds the image and recreates the container (volumes are kept).
# Needs host Ollama with the embedding model (AIDEV_EMBEDDING_MODEL) for indexing and code search.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

for arg in "$@"; do
  case "$arg" in
    --rebuild) VS_FORCE_BUILD=true ;;
    -h|--help) sed -n '2,6p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) vs_die "unknown option: $arg" ;;
  esac
done
export VS_FORCE_BUILD="${VS_FORCE_BUILD:-false}"

repo=""; repo="$(resolve_project_root 2>/dev/null)" || repo=""
vs_ensure_up "$repo"

echo "[vector-stack] container   -> $VS_CONTAINER (on $AIDEV_NETWORK as $VS_CONTAINER:6333)"
echo "[vector-stack] qdrant HTTP -> $QDRANT_HOST_URL   (gRPC 127.0.0.1:$AIDEV_QDRANT_GRPC_PORT)"
roots="$(vs_mounted_ro | paste -sd' ' -)"
echo "[vector-stack] readable    -> ${roots:-nothing yet: start it from a wired repository, or set AIDEV_WORKSPACE_ROOTS}"
echo "[vector-stack] per project -> collection ${AIDEV_PREFIX}-<project>, aperio database /data/aperio/<project>/aperio.db"
echo "[vector-stack] next: reindex.sh (from a wired repository), then mcp-register.sh --check"
