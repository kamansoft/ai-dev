#!/usr/bin/env bash
# mcp-register.sh: manage the three vector stack entries in the user-level Copilot MCP file.
#   usage: mcp-register.sh --check                   report whether <prefix>-qdrant / -better-qdrant / -aperio are correct
#          mcp-register.sh --apply                   add or fix only those three entries (backup first)
#          mcp-register.sh --remove <prefix>-<name>  delete one entry whose name starts with "<prefix>-" (backup first)
#
# File: ${COPILOT_HOME:-~/.copilot}/mcp-config.json (top-level "mcpServers"). It can hold OTHER servers' credentials, so this script
# never prints it: the output is entry names and statuses only. Run it yourself; agents must not (it opens a class A file).
# After moving the toolkit folder, run --apply again: the entries hold the absolute path of mcp-launch.sh.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
source "$HERE/lib.sh"
LAUNCH="$HERE/mcp-launch.sh"
FILE="${COPILOT_HOME:-$HOME/.copilot}/mcp-config.json"
NAMES=("${AIDEV_PREFIX}-qdrant" "${AIDEV_PREFIX}-better-qdrant" "${AIDEV_PREFIX}-aperio")
command -v jq >/dev/null || { echo "[mcp-register] jq is required" >&2; exit 1; }

# aperio also ships run_python_script / run_node_script / fetch_url / db_* tools that ignore its folder list: a script written into the
# notes folder could read anything the container mounts, including the .env files of every repository under the workspace roots.
# The client-side tool list below therefore exposes only memory, wiki and notes-file tools.
APERIO_TOOLS='["remember","propose_memory","recall","update_memory","forget","self_remember","self_recall","self_update","self_forget","wiki_write","wiki_search","wiki_list","wiki_get","propose_wiki","read_file","grep_files","write_file","append_file","edit_file"]'

want() { # <name> -> the JSON entry it should have
  local tools='["*"]'; [[ "$1" == "${AIDEV_PREFIX}-aperio" ]] && tools="$APERIO_TOOLS"
  jq -nc --arg c "$LAUNCH" --arg a "${1#"${AIDEV_PREFIX}"-}" --argjson t "$tools" '{type:"stdio",command:$c,args:[$a],tools:$t}'
}
backup() { cp -p "$FILE" "$FILE.bak-$(date +%Y%m%d-%H%M%S)"; }
write() { local tmp; tmp="$(mktemp "$FILE.XXXXXX")"; chmod 600 "$tmp"; cat > "$tmp"; mv "$tmp" "$FILE"; }
state() { # ok | missing | differs
  local have; have="$(jq -c --arg n "$1" '.mcpServers[$n] // empty' "$FILE" 2>/dev/null)"
  [[ -n "$have" ]] || { echo missing; return; }
  [[ "$(jq -cS . <<<"$have")" == "$(want "$1" | jq -cS .)" ]] && echo ok || echo differs
}

case "${1:-}" in
  --check)
    [[ -f "$FILE" ]] || { for n in "${NAMES[@]}"; do echo "  $n: missing (no config file)"; done; exit 1; }
    bad=0; for n in "${NAMES[@]}"; do s="$(state "$n")"; echo "  $n: $s"; [[ "$s" == ok ]] || bad=1; done; exit "$bad" ;;
  --apply)
    if [[ -f "$FILE" ]]; then jq -e 'type=="object"' "$FILE" >/dev/null 2>&1 || { echo "[mcp-register] $FILE is not a JSON object; fix it by hand" >&2; exit 1; }; backup
    else mkdir -p "$(dirname "$FILE")"; echo '{}' | write; fi
    for n in "${NAMES[@]}"; do
      jq --arg n "$n" --argjson e "$(want "$n")" '.mcpServers = ((.mcpServers // {}) + {($n): $e})' "$FILE" | write
      echo "  $n: set"
    done
    echo "[mcp-register] done. Restart the editor's MCP servers to pick the change up." ;;
  --remove)
    n="${2:-}"; [[ "$n" == "${AIDEV_PREFIX}"-* ]] || { echo "[mcp-register] --remove only deletes entries named ${AIDEV_PREFIX}-*" >&2; exit 1; }
    [[ -f "$FILE" ]] || { echo "[mcp-register] no config file"; exit 0; }
    if jq -e --arg n "$n" '.mcpServers[$n]' "$FILE" >/dev/null 2>&1; then
      backup; jq --arg n "$n" 'del(.mcpServers[$n])' "$FILE" | write; echo "  $n: removed"
    else echo "  $n: not present"; fi ;;
  *) sed -n 2,9p "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 2 ;;
esac
