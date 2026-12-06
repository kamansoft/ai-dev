#!/usr/bin/env bash
# exclude-block.sh — one managed block in .git/info/exclude. Source after config.sh.
#
# .git/info/exclude is local to the clone and never committed, unlike .gitignore (which is tracked). Lines outside the block are kept
# exactly as written. A block written by a DIFFERENT toolkit is detected (eb_foreign) so a repository is never wired to two of them.
set -euo pipefail

EB_NAME="ai-dev"
EB_BEGIN="# >>> $EB_NAME managed (do not edit inside; rerun install.sh) >>>"
EB_END="# <<< $EB_NAME managed <<<"

eb_expected() { printf '%s\n' "$EB_BEGIN" "$@" "$EB_END"; }

eb_current() {
  [[ -f "$1" ]] || return 0
  awk -v b="$EB_BEGIN" -v e="$EB_END" '$0==b{f=1} f{print} $0==e{f=0}' "$1"
}

eb_in_sync() { local file="$1"; shift; [[ "$(eb_current "$file")" == "$(eb_expected "$@")" ]]; }

# eb_foreign <exclude-file> — names of managed blocks that are not ours, one per line.
eb_foreign() {
  [[ -f "$1" ]] || return 0
  sed -nE 's/^# >>> ([A-Za-z0-9._-]+) managed .*>>>$/\1/p' "$1" | grep -vx "$EB_NAME" || true
}

# eb_write <exclude-file> <pattern>... — create or replace the block. Exit 0 = changed, 3 = already in sync.
eb_write() {
  local file="$1"; shift
  eb_in_sync "$file" "$@" && return 3
  mkdir -p "$(dirname "$file")"
  [[ -f "$file" ]] || : > "$file"
  local tmp; tmp="$(mktemp "${file}.XXXXXX")"
  if grep -qxF "$EB_BEGIN" "$file"; then
    awk -v b="$EB_BEGIN" -v e="$EB_END" -v blk="$(eb_expected "$@")" '
      $0==b { print blk; skip=1; next }
      skip && $0==e { skip=0; next }
      !skip { print }' "$file" > "$tmp"
  else
    cat "$file" > "$tmp"
    [[ -s "$tmp" && "$(tail -c1 "$tmp" | wc -l)" -eq 0 ]] && printf '\n' >> "$tmp"
    [[ -s "$tmp" ]] && printf '\n' >> "$tmp"
    eb_expected "$@" >> "$tmp"
  fi
  mv "$tmp" "$file"
  return 0
}
