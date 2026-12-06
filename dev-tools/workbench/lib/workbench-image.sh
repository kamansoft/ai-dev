#!/usr/bin/env bash
# workbench-image.sh — build the shared workbench image when missing or out of date (source this file).
#   wb_ensure_image [--rebuild]
# The image carries a label with a hash of its build inputs (Dockerfile, bin/wb-init*, versions.env);
# a changed input rebuilds it, so the baked-in init scripts never go stale.
WB_HOME="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
WB_IMAGE="${AIDEV_WORKBENCH_IMAGE:-aidev-workbench:local}"
export WB_VOLUME="${AIDEV_WORKBENCH_VOLUME:-aidev-workbench-tools}"

wb_inputs_hash() { cat "$WB_HOME/Dockerfile" "$WB_HOME/bin/wb-init" "$WB_HOME/bin/wb-init-uml" "$WB_HOME/versions.env" | sha256sum | cut -c1-16; }

wb_ensure_image() {
  local want have uv
  want="$(wb_inputs_hash)"
  have="$(docker image inspect -f '{{index .Config.Labels "aidev.workbench.inputs"}}' "$WB_IMAGE" 2>/dev/null || true)"
  if [[ "${1:-}" == "--rebuild" || "$have" != "$want" ]]; then
    echo "[workbench] building $WB_IMAGE from $WB_HOME ..." >&2
    uv="$(sed -n 's/^UB_UV_IMAGE=//p' "$WB_HOME/versions.env")"
    docker build -q --build-arg "UV_IMAGE=$uv" --label "aidev.workbench.inputs=$want" -t "$WB_IMAGE" "$WB_HOME" >/dev/null
  fi
}
