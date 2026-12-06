#!/usr/bin/env bash
# links.sh — link agent-kit items into a repository without touching a tracked file. Source after config.sh.
#
# Manifest: $AIDEV_HOME/agent-kit/manifest.tsv, tab-separated, '#' comments:
#   item                      kind   link_path                      profiles
#   skills/aidev-story-workflow  skill  .github/skills/aidev-story-workflow  *
# `item` is relative to agent-kit/, `link_path` to the repository root. `profiles` is a comma list of profile names, `lang:<language>`
# tokens, or `*`. A row applies when any token matches the repository's profile or language.
# Links go through the repository's own `ai-dev` link, so they stay valid when the toolkit folder is moved and the link is repaired.
set -euo pipefail

KIT_DIR="$AIDEV_HOME/agent-kit"
KIT_MANIFEST="$KIT_DIR/manifest.tsv"
KIT_PARENTS=".github/skills .github/agents .github/instructions .github/hooks"

# kit_rows <profile> <language> — "item<TAB>kind<TAB>link_path" for each applicable row.
kit_rows() {
  [[ -f "$KIT_MANIFEST" ]] || return 0
  awk -F'\t' -v p="$1" -v l="lang:$2" '
    /^[[:space:]]*#/ || NF < 4 { next }
    { n = split($4, a, ","); for (i = 1; i <= n; i++) if (a[i] == "*" || a[i] == p || a[i] == l) { print $1 "\t" $2 "\t" $3; break } }
  ' "$KIT_MANIFEST"
}

kit_link_target() { realpath -ms --relative-to="$1/$(dirname "$2")" "$1/ai-dev/agent-kit/$3"; }

link_is_tracked() { [[ -n "$(git -C "$1" ls-files -- "$2" 2>/dev/null)" ]]; }

# kit_link_state <repo> <link_path> <item> — ok | missing | wrong | blocked-tracked | blocked-exists | no-item
kit_link_state() {
  local root="$1" lp="$2" item="$3" want have
  [[ -e "$KIT_DIR/$item" ]] || { echo no-item; return 0; }
  if link_is_tracked "$root" "$lp"; then echo blocked-tracked; return 0; fi
  want="$(kit_link_target "$root" "$lp" "$item")"
  if [[ -L "$root/$lp" ]]; then
    have="$(readlink "$root/$lp")"
    if [[ "$have" == "$want" && -e "$root/$lp" ]]; then echo ok; else echo wrong; fi
  elif [[ -e "$root/$lp" ]]; then echo blocked-exists
  else echo missing
  fi
}

# kit_link_apply <repo> <link_path> <item> — create or repair; never over a tracked or real path. Prints the state it found.
kit_link_apply() {
  local root="$1" lp="$2" item="$3" st
  st="$(kit_link_state "$root" "$lp" "$item")"
  case "$st" in missing|wrong) mkdir -p "$root/$(dirname "$lp")"; ln -sfn "$(kit_link_target "$root" "$lp" "$item")" "$root/$lp" ;; esac
  printf '%s\n' "$st"
}

# kit_foreign_links <repo> — links under .github/{skills,agents,instructions,hooks} that point into SOME agent-kit that is not ours.
kit_foreign_links() {
  local root="$1" parent l target
  for parent in $KIT_PARENTS; do
    [[ -d "$root/$parent" ]] || continue
    for l in "$root/$parent"/*; do
      [[ -L "$l" && -e "$l" ]] || continue
      target="$(readlink -f "$l" 2>/dev/null || true)"
      if [[ -n "$target" && "$target" == */agent-kit/* && "$target" != "$AIDEV_HOME"/* ]]; then printf '%s\n' "${l#"$root"/}"; fi
    done
  done
  return 0
}
