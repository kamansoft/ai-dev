#!/usr/bin/env bash
# ports.sh — host-port registry for this machine. Source after config.sh.
#
# $AIDEV_HOME/registry/ports.tsv, tab-separated, '#' comments:   project  alias  api  health
# Host ports come from the ranges in config/ai-dev.env (AIDEV_API_PORT_RANGE, AIDEV_HEALTH_PORT_RANGE). The alias is the name other
# projects use on the shared network. install.sh appends one row per wired project and never changes an existing row.
set -euo pipefail

# The registry is machine state: it stays in the toolkit that produced the runtime copy. A copy without
# its toolkit keeps its own registry in local-dev, and AIDEV_PORTS_FILE overrides both.
if [[ -n "${AIDEV_PORTS_FILE:-}" ]]; then
  PORTS_FILE="$AIDEV_PORTS_FILE"
elif [[ -n "${AIDEV_TOOLKIT_HOME:-}" ]]; then
  PORTS_FILE="$AIDEV_TOOLKIT_HOME/registry/ports.tsv"
elif [[ "${AIDEV_RUNTIME_COPY:-false}" == true ]]; then
  PORTS_FILE="$AIDEV_HOME/local-dev/ports.tsv"
else
  PORTS_FILE="$AIDEV_HOME/registry/ports.tsv"
fi
PORTS_EXAMPLE="$(dirname "$PORTS_FILE")/ports.tsv.example"

ports_row() { [[ -f "$PORTS_FILE" ]] && awk -F'\t' -v p="$1" '!/^[[:space:]]*#/ && $1==p {print; exit}' "$PORTS_FILE" || true; }

# ports_field <project> <alias|api|health>
ports_field() {
  local row col; row="$(ports_row "$1")"; [[ -n "$row" ]] || return 0
  case "$2" in alias) col=2;; api) col=3;; health) col=4;; *) return 1;; esac
  printf '%s\n' "$row" | cut -f"$col"
}

# ports_alias_for <project> — lower case, letters, digits and hyphens only.
ports_alias_for() { printf '%s\n' "$1" | tr '[:upper:]' '[:lower:]' | sed -E 's/[^a-z0-9]+/-/g; s/^-+//; s/-+$//'; }

_ports_used() { [[ -f "$PORTS_FILE" ]] && awk -F'\t' -v c="$1" '!/^[[:space:]]*#/ && NF>=4 {print $c}' "$PORTS_FILE" || true; }

# ports_conflicts — "<port> used by a and b" for duplicates in the api or health columns, and aliases used twice.
ports_conflicts() {
  [[ -f "$PORTS_FILE" ]] || return 0
  awk -F'\t' '!/^[[:space:]]*#/ && NF>=4 { for (c=2;c<=4;c++) { k=c ":" $c; if (k in s) print $c " used by " s[k] " and " $1; else s[k]=$1 } }' "$PORTS_FILE"
}

_first_free() { # <column> <min-max>
  local col="$1" min="${2%-*}" max="${2#*-}" p
  for ((p = min; p <= max; p++)); do _ports_used "$col" | grep -qx "$p" || { echo "$p"; return 0; }; done
  return 1
}

# ports_allocate <project> <alias> — append a row with the first free ports; prints the row.
ports_allocate() {
  local project="$1" alias="$2" api health
  [[ -n "$(ports_row "$project")" ]] && { ports_row "$project"; return 0; }
  _ports_used 2 | grep -qx "$alias" && { echo "[ports] ERROR: alias '$alias' is already used by another project" >&2; return 1; }
  api="$(_first_free 3 "${AIDEV_API_PORT_RANGE:-5100-5199}")" || { echo "[ports] ERROR: no free API port in ${AIDEV_API_PORT_RANGE:-5100-5199}" >&2; return 1; }
  health="$(_first_free 4 "${AIDEV_HEALTH_PORT_RANGE:-5200-5299}")" || { echo "[ports] ERROR: no free health port in ${AIDEV_HEALTH_PORT_RANGE:-5200-5299}" >&2; return 1; }
  mkdir -p "$(dirname "$PORTS_FILE")"
  [[ -f "$PORTS_FILE" ]] || printf '# project\talias\tapi\thealth\n' > "$PORTS_FILE"
  printf '%s\t%s\t%s\t%s\n' "$project" "$alias" "$api" "$health" >> "$PORTS_FILE"
  ports_row "$project"
}
