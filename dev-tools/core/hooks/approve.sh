#!/usr/bin/env bash
# approve.sh: the developer grants the agent a time-limited window for source edits (guard G1).
#   usage: approve.sh [minutes]        default 240; run from the repository
#          approve.sh --revoke
# Run this yourself AFTER you approved the plan. The agent cannot write the marker (guard G1 blocks it).
# Marker: ai-dev/projects-dev-notes/<project>/.edit-approval (an expiry timestamp only).
set -euo pipefail
root="$(git rev-parse --show-toplevel)"; project="$(basename "$root")"
home="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd -P)"
dir="${AIDEV_HOME:-$home}/projects-dev-notes/$project"
[[ -d "$dir" ]] || { echo "[approve] no notes folder for $project; run ai-dev install.sh first" >&2; exit 1; }
if [[ "${1:-}" == "--revoke" ]]; then rm -f "$dir/.edit-approval"; echo "[approve] revoked for $project"; exit 0; fi
min="${1:-240}"; [[ "$min" =~ ^[0-9]+$ ]] || { echo "[approve] minutes must be a number" >&2; exit 2; }
echo $(( $(date +%s) + min * 60 )) > "$dir/.edit-approval"
echo "[approve] source edits for $project allowed until $(date -d "+$min minutes" '+%F %H:%M')"
