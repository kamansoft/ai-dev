#!/usr/bin/env bash
# ub-compose.sh — render / check the git-excluded docker-compose.override.ub.yaml (source this file).
#   ub_compose_render <repo-root> <dest>     writes the rendered file to <dest>
#   ub_compose_state  <repo-root>            prints ok | missing | outdated
# Inputs (project.env knobs, with defaults): UB_APP_SERVICE (AIDEV_APP_SERVICE), UB_APP_IMAGE (<compose project>-<service>),
# UB_APP_WORKDIR (/app), UB_KEEP_IMAGE_DIRS (folders of the image kept over the repository mount, e.g. node_modules),
# UB_COMPOSE_BASE (the repository's compose file), UB_NODE_VOLUME (aidev-ub-node-<project>), AIDEV_WORKBENCH_VOLUME.
UB_COMPOSE_FILE_NAME="docker-compose.override.ub.yaml"
_UBC_TMPL="$(cd "$(dirname "${BASH_SOURCE[0]}")/../templates" && pwd)/docker-compose.override.ub.yaml.tmpl"

ub_compose_base() { # <repo-root>
  local c; for c in docker-compose.yaml docker-compose.yml compose.yaml compose.yml; do [[ -f "$1/$c" ]] && { printf '%s\n' "$c"; return 0; }; done
  printf '%s\n' docker-compose.yaml
}

ub_compose_render() {
  local root="$1" dest="$2" project service image workdir keep="" d
  project="$(basename "$root")"
  service="${UB_APP_SERVICE:-${AIDEV_APP_SERVICE:-api}}"
  image="${UB_APP_IMAGE:-$(printf '%s' "$project" | tr '[:upper:]' '[:lower:]' | tr -c 'a-z0-9_.\n-' '-')-$service}"
  workdir="${UB_APP_WORKDIR:-/app}"
  for d in ${UB_KEEP_IMAGE_DIRS:-}; do keep+="      - { type: volume, target: $workdir/$d }\\n"; done
  sed -e "s|{{PROJECT_NAME}}|${AIDEV_PROJECT:-$project}|g" \
      -e "s|{{COMPOSE_BASE}}|${UB_COMPOSE_BASE:-$(ub_compose_base "$root")}|g" \
      -e "s|{{SERVICE}}|$service|g" \
      -e "s|{{APP_IMAGE}}|$image|g" \
      -e "s|{{WORKDIR}}|$workdir|g" \
      -e "s|{{TOOLS_VOLUME}}|${AIDEV_WORKBENCH_VOLUME:-aidev-workbench-tools}|g" \
      -e "s|{{NODE_VOLUME}}|${UB_NODE_VOLUME:-aidev-ub-node-$project}|g" \
      -e "s|^      {{KEEP_VOLUMES}}$|${keep%\\n}|" \
      "$_UBC_TMPL" | sed '/^$/d' > "$dest"
}

ub_compose_state() {
  local root="$1" f tmp
  f="$root/$UB_COMPOSE_FILE_NAME"
  [[ -f "$f" ]] || { echo missing; return 0; }
  tmp="$(mktemp)"; ub_compose_render "$root" "$tmp"
  if cmp -s "$tmp" "$f"; then echo ok; else echo outdated; fi
  rm -f "$tmp"
}
