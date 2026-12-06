#!/usr/bin/env bash
# reset.sh: clear a project's vector data. Scoped to ONE project by default.
#   reset.sh [--project <name>]                   delete the project's collection <prefix>-<name>
#   reset.sh [--project <name>] --memory --yes    also delete the project's aperio memory and wiki
#   reset.sh --all --yes                          every project: all <prefix>-* collections and all aperio databases
# --project defaults to the wired repository you run it in.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
ALL=false; MEMORY=false; VS_PROJECT=""; VS_SOURCE_PATH="-"; VS_REPO=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --project) VS_PROJECT="${2:?--project needs a value}"; shift 2 ;;
    --all) ALL=true; shift ;;
    --memory) MEMORY=true; shift ;;
    --yes) VS_CONFIRM=true; shift ;;
    -h|--help) sed -n '2,7p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) vs_die "unknown option: $1" ;;
  esac
done
vs_docker_ok

if [[ "$ALL" == true ]]; then
  vs_require_yes "resetting ALL projects"
  vs_info "deleting every ${AIDEV_PREFIX}-* collection ..."
  while IFS= read -r col; do [[ "$col" == "${AIDEV_PREFIX}"-* ]] && vs_delete_collection "$col"; done < <(vs_collections)
  if vs_container_running; then docker exec "$VS_CONTAINER" sh -c 'rm -rf /data/aperio/* && echo "  aperio memory cleared (all projects)"' >&2; fi
  rm -f "$VS_REGISTRY"; exit 0
fi

vs_resolve_project_context
[[ "$MEMORY" == true ]] && vs_require_yes "deleting the aperio memory of '$VS_PROJECT'"
collection="$(vs_collection_for "$VS_PROJECT")"
vs_info "project '$VS_PROJECT': deleting collection '$collection' ..."
if vs_collections | grep -qx "$collection"; then vs_delete_collection "$collection"; else vs_info "  collection not found, nothing to delete"; fi
vs_registry_unset "$VS_PROJECT"
if [[ "$MEMORY" == true ]]; then
  docker exec "$VS_CONTAINER" rm -rf "/data/aperio/${VS_PROJECT}" || vs_die "could not clear the aperio data: is $VS_CONTAINER running?"
  vs_info "aperio memory of '$VS_PROJECT' cleared"
fi
