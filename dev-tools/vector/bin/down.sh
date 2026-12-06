#!/usr/bin/env bash
# down.sh: stop and remove the vector stack container. Volumes (indexes and memory) are kept.
#   down.sh                   stop
#   down.sh --volumes --yes   ALSO delete the volumes: every project's index and memory is lost
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
volumes=false
for a in "$@"; do
  case "$a" in --volumes|-v) volumes=true ;; --yes) VS_CONFIRM=true ;; *) vs_die "unknown option: $a" ;; esac
done
vs_docker_ok
if [[ "$volumes" == true ]]; then
  vs_require_yes "removing the volumes (every project's index and aperio memory)"
  vs_compose down -v --remove-orphans >&2; rm -f "$VS_REGISTRY"; vs_info "stopped; volumes removed"
else
  vs_compose down --remove-orphans >&2; vs_info "stopped; volumes kept (indexes and memory preserved)"
fi
