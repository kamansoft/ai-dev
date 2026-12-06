#!/bin/sh
# mcp-project.sh: sourced by the mcp-* wrappers. Resolves and validates the project key.
#   usage: . /usr/local/lib/mcp-project.sh "$@"        (accepts --project <name> | --project=<name>)
# Falls back to $AIDEV_PROJECT. Exports PROJECT and COLLECTION (<prefix>-<project>).
PROJECT="${AIDEV_PROJECT:-}"
while [ $# -gt 0 ]; do
  case "$1" in
    --project) PROJECT="${2:-}"; shift 2 ;;
    --project=*) PROJECT="${1#--project=}"; shift ;;
    *) shift ;;
  esac
done

case "$PROJECT" in
  "" | *[!A-Za-z0-9._-]* | .*)
    echo "[vector-stack] ERROR: a valid project is required (--project <repo-folder-name>); got '${PROJECT}'." >&2
    exit 1
    ;;
esac
export PROJECT
export COLLECTION="${AIDEV_PREFIX:-aidev}-${PROJECT}"
export OLLAMA_URL="http://host.docker.internal:${AIDEV_OLLAMA_PORT:-11434}"
export EMBED_MODEL="${AIDEV_EMBEDDING_MODEL:-nomic-embed-text:v1.5}"
