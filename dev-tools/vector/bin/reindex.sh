#!/usr/bin/env bash
# reindex.sh: (re)index ONE project's source into its own collection <prefix>-<project>.
#   reindex.sh [--project <name>] [--path <folder>]
# Defaults come from the wired repository you run it in: project = its notes folder name, path = <repository>/<AIDEV_SOURCE_DIR>.
# The folder must be inside a workspace root the container mounts. Files that must not become vectors are excluded before chunking
# (config/index-excludes.txt plus AIDEV_INDEX_EXCLUDES_EXTRA of the project).
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

VS_PROJECT=""; VS_SOURCE_PATH=""; VS_REPO=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --project) VS_PROJECT="${2:?--project needs a value}"; shift 2 ;;
    --path) VS_SOURCE_PATH="${2:?--path needs a value}"; shift 2 ;;
    -h|--help) sed -n '2,7p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) vs_die "unknown option: $1" ;;
  esac
done

vs_docker_ok
vs_resolve_project_context
VS_SOURCE_PATH="$(cd "$VS_SOURCE_PATH" 2>/dev/null && pwd -P)" || vs_die "the source folder does not exist: $VS_SOURCE_PATH"
vs_container_healthy || vs_die "the vector stack is not running. Start it: dev-tools/vector/bin/up.sh (from the repository)"
vs_path_mounted "$VS_SOURCE_PATH" || vs_die "$VS_SOURCE_PATH is not inside a folder the container can read ($(vs_mounted_ro | paste -sd' ' -)). Run up.sh from this repository, or add its folder to AIDEV_WORKSPACE_ROOTS."
docker exec "$VS_CONTAINER" index-project --capabilities 2>/dev/null | grep -q ignorePatterns \
  || vs_die "the image predates the exclusion list. Rebuild it: up.sh --rebuild (volumes are kept)."
docker exec "$VS_CONTAINER" curl -sf --max-time 5 -o /dev/null "http://host.docker.internal:${OLLAMA_PORT}/api/tags" \
  || vs_die "Ollama is not reachable from $VS_CONTAINER (port $OLLAMA_PORT). Start Ollama bound to all interfaces and pull ${AIDEV_EMBEDDING_MODEL}; then run up.sh again."

collection="$(vs_collection_for "$VS_PROJECT")"
vs_info "indexing '$VS_PROJECT' -> collection '$collection' from $VS_SOURCE_PATH"
docker exec -e "INDEX_IGNORE_PATTERNS=$(vs_excludes_json "$VS_EXTRA_EXCLUDES")" "$VS_CONTAINER" index-project "$VS_PROJECT" "$VS_SOURCE_PATH"
vs_registry_set "$VS_PROJECT" "$collection" "$VS_SOURCE_PATH"
vs_info "reindex done"
