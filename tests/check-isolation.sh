#!/usr/bin/env bash
# check-isolation.sh — proves ai-dev is self-contained (plan AC1, AC9).
#   usage: tests/check-isolation.sh
# Fails when any toolkit file (tracked or not ignored) mentions another toolkit, a company-specific name, a tunnel component,
# or a machine-specific absolute path, or when a script uses an AIDEV_* key that config/ai-dev.env does not document.
# The patterns use one-letter character classes ([x]) so this file does not match itself.
set -uo pipefail
HOME_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
cd "$HOME_DIR"
fail=0
files() { if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then git ls-files -co --exclude-standard; else find . -type f -not -path './.git/*' | sed 's|^\./||'; fi; }

PATTERNS=(
  'acc[e]lerate'          # the other toolkit's family name
  '(^|[^a-z])[a]li-'      # its prefix
  '\b[A]LI\b'             # company acronym
  '[o]ne-platform'
  '\bO[N]E-[0-9]'         # company ticket keys
  'full-doc-noti[o]n'
  '\.[a]li/'
  '\b[v]pn\b'             # no tunnel component in this toolkit
  '/home/[a-z]'           # machine-specific absolute paths
)
for p in "${PATTERNS[@]}"; do
  hits="$(files | grep -v '^tests/check-isolation\.sh$' | xargs -r grep -nEi -- "$p" 2>/dev/null)"
  if [[ -n "$hits" ]]; then echo "FAIL pattern '$p':"; echo "$hits" | sed 's/^/  /' | head -20; fail=1; else echo "ok   no match for '$p'"; fi
done

used="$(files | grep -E '\.(sh|py|ya?ml|tmpl)$' | xargs -r grep -ohE '\bAIDEV_[A-Z0-9_]+' 2>/dev/null | sort -u)"
documented="$( { grep -oE '^AIDEV_[A-Z0-9_]+' config/ai-dev.env; grep -oE 'AIDEV_[A-Z0-9_]+' dev-tools/core/templates/project.env.tmpl; } | sort -u)"
runtime_only='^(AIDEV_HOME|AIDEV_REPO_ROOT|AIDEV_PROJECT)$'
missing="$(comm -23 <(echo "$used" | grep -vE "$runtime_only" | grep .) <(echo "$documented") 2>/dev/null)"
if [[ -n "$missing" ]]; then echo "FAIL keys used but documented neither in config/ai-dev.env nor in the project.env template: $(echo "$missing" | tr '\n' ' ')"; fail=1; else echo "ok   every AIDEV_* key used by a script is documented (config/ai-dev.env or project.env.tmpl)"; fi

[[ $fail -eq 0 ]] && echo "isolation: PASS" || echo "isolation: FAIL"
exit $fail
