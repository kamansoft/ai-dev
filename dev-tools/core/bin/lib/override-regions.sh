#!/usr/bin/env bash
# override-regions.sh — managed regions inside docker-compose.override.yaml.
#
# A region is a block of comment-delimited lines that install.sh may rewrite:
#     # >>> ai-dev managed: <name> >>>
#     ...
#     # <<< ai-dev managed: <name> <<<
# Everything outside the markers (project extras) is left exactly as written.
set -euo pipefail

region_names() {
  awk '{ s=$0; sub(/^[ \t]+/, "", s) }
       s ~ /^# >>> ai-dev managed: .* >>>$/ { sub(/^# >>> ai-dev managed: /, "", s); sub(/ >>>$/, "", s); print s }' "$1"
}

# region_text <file> <name> — the region including its marker lines (indentation preserved).
region_text() {
  awk -v n="$2" '{ s=$0; sub(/^[ \t]+/, "", s) }
       s == "# >>> ai-dev managed: " n " >>>" { f=1 }
       f { print }
       s == "# <<< ai-dev managed: " n " <<<" { f=0 }' "$1"
}

# region_replace <file> <name> <new-text> — replace one region in place (atomic).
region_replace() {
  local file="$1" name="$2" tmp
  tmp="$(mktemp "${file}.XXXXXX")"
  NEW="$3" awk -v n="$name" '{ s=$0; sub(/^[ \t]+/, "", s) }
       s == "# >>> ai-dev managed: " n " >>>" { print ENVIRON["NEW"]; skip=1; next }
       skip && s == "# <<< ai-dev managed: " n " <<<" { skip=0; next }
       !skip { print }' "$file" > "$tmp"
  mv "$tmp" "$file"
}
