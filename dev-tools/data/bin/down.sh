#!/usr/bin/env bash
# down.sh: stop the shared data stack. Databases are kept.
#   down.sh                    stop and remove the containers (the volume with every project's databases stays)
#   down.sh --volumes --yes    ALSO delete the volume: every project's database is lost
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
volumes=false; yes=false
for a in "$@"; do
  case "$a" in --volumes) volumes=true ;; --yes) yes=true ;; *) die "unknown option: $a" ;; esac
done
docker_ok
if [[ "$volumes" == true && "$yes" != true ]]; then die "--volumes deletes every project's database: re-run with --volumes --yes"; fi
profiles=(--profile redis --profile dynamodb)
if [[ "$volumes" == true ]]; then compose_data "${profiles[@]}" down --volumes --remove-orphans; info "stack and volume removed"
else compose_data "${profiles[@]}" down --remove-orphans; info "stack stopped (volume kept)"; fi
