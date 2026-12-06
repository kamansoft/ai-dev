#!/usr/bin/env bash
# profile.sh — what kind of repository this is, and which language standards apply. Source after config.sh.
#
# PROFILE (the kind of repository; decides which parts of the toolkit apply):
#   compose-app  has a compose file with a service that is built from source -> override, ports, dgit.sh, run.sh
#   terraform    infrastructure code (*.tf), no app container
#   library      a package that other code depends on (package.json with main/exports and no start script, composer type library)
#   node | python | php   an application project without a compose file
#   plain        a git repository with nothing recognisable
# LANGUAGE (decides the standards pack and the source folder to index):
#   nestjs-typescript | typescript | python | php | none
# Both can be forced with `install.sh --profile / --language`, or by AIDEV_PROFILE / AIDEV_LANGUAGE in the project's project.env.
set -euo pipefail

KNOWN_PROFILES="compose-app terraform library node python php plain"
KNOWN_LANGUAGES="nestjs-typescript typescript python php none"
_PROFILE_TEMPLATES="$AIDEV_HOME/dev-tools/core/templates"

# compose_file <repo-root> — the first compose file that exists (empty when none).
compose_file() {
  local c; for c in docker-compose.yaml docker-compose.yml compose.yaml compose.yml; do [[ -f "$1/$c" ]] && { printf '%s\n' "$c"; return 0; }; done
  return 0
}

# compose_app_service <repo-root> — name of the first service that has a build section (empty when none).
compose_app_service() {
  local f; f="$(compose_file "$1")"; [[ -n "$f" ]] || return 0
  awk '
    /^services:[[:space:]]*$/ { in_s = 1; next }
    in_s && /^[^[:space:]#]/ { in_s = 0 }
    in_s && /^  [A-Za-z0-9_.-]+:[[:space:]]*$/ { name = $1; sub(/:$/, "", name); next }
    in_s && name != "" && /^    build:/ { print name; exit }
  ' "$1/$f"
}

# compose_app_port <repo-root> <service> — the CONTAINER port of the first published port of that service, from its own compose file
# ("3000:3000", "127.0.0.1:8080:80/tcp", "3000", or the long form with target:). Empty when the file does not say.
compose_app_port() {
  local f; f="$(compose_file "$1")"; [[ -n "$f" && -n "${2:-}" ]] || return 0
  awk -v svc="$2" '
    /^services:[[:space:]]*$/ { in_s = 1; next }
    in_s && /^[^[:space:]#]/ { in_s = 0 }
    in_s && /^  [A-Za-z0-9_.-]+:[[:space:]]*$/ { name = $1; sub(/:$/, "", name); inp = 0; next }
    in_s && name == svc && /^    ports:[[:space:]]*$/ { inp = 1; next }
    in_s && name == svc && inp && /^    [A-Za-z_]/ { inp = 0 }
    in_s && name == svc && inp && /^      - / {
      v = $0; sub(/^      - /, "", v); gsub(/["\047 ]/, "", v); n = split(v, a, ":"); p = a[n]; sub(/\/.*$/, "", p)
      if (p ~ /^[0-9]+$/) { print p; exit }
    }
  ' "$1/$f"
}

# detect_language <repo-root> — one of KNOWN_LANGUAGES.
detect_language() {
  local r="$1"
  if [[ -f "$r/nest-cli.json" ]] || { [[ -f "$r/package.json" ]] && grep -q '"@nestjs/' "$r/package.json"; }; then echo nestjs-typescript; return 0; fi
  if [[ -f "$r/composer.json" ]]; then echo php; return 0; fi
  if [[ -f "$r/pyproject.toml" || -f "$r/requirements.txt" || -f "$r/setup.py" || -f "$r/Pipfile" ]]; then echo python; return 0; fi
  if [[ -f "$r/package.json" ]]; then echo typescript; return 0; fi
  echo none
}

_is_library() { # <repo-root> <language>
  command -v jq >/dev/null 2>&1 || return 1
  case "$2" in
    typescript) jq -e '((.main or .exports or .module) != null) and ((.scripts.start // "") == "") and (.private != true)' "$1/package.json" >/dev/null 2>&1 ;;
    php) jq -e '.type == "library"' "$1/composer.json" >/dev/null 2>&1 ;;
    *) return 1 ;;
  esac
}

# detect_profile <repo-root> <language> — one of KNOWN_PROFILES.
detect_profile() {
  local r="$1" lang="$2"
  if [[ -n "$(compose_app_service "$r")" ]]; then echo compose-app; return 0; fi
  if find "$r" -maxdepth 2 -name '*.tf' -not -path '*/node_modules/*' -not -path '*/.terraform/*' -print -quit 2>/dev/null | grep -q .; then echo terraform; return 0; fi
  if _is_library "$r" "$lang"; then echo library; return 0; fi
  case "$lang" in
    nestjs-typescript|typescript) echo node ;;
    python) echo python ;;
    php) echo php ;;
    *) echo plain ;;
  esac
}

is_known_profile() { [[ " $KNOWN_PROFILES " == *" $1 "* ]]; }
is_known_language() { [[ " $KNOWN_LANGUAGES " == *" $1 "* ]]; }

# profile_setting <profile> <KEY> / language_setting <language> <KEY> — value from templates/{profiles,languages}/<name>.env.
_setting() {
  local f="$_PROFILE_TEMPLATES/$1/$2.env"; [[ -f "$f" ]] || return 0
  grep -E "^$3=" "$f" | head -n1 | cut -d= -f2- | sed -e 's/^"//' -e 's/"$//' || true
}
profile_setting() { _setting profiles "$1" "$2"; }
language_setting() { _setting languages "$1" "$2"; }
profile_runs_containers() { [[ "$(profile_setting "$1" PROFILE_RUNTIME)" == "yes" ]]; }

# language_source_dir <repo-root> <language> — first existing candidate folder, else "."
language_source_dir() {
  local c; for c in $(language_setting "$2" LANG_SOURCE_DIRS); do [[ -d "$1/$c" ]] && { echo "$c"; return 0; }; done
  echo "."
}

# default_branch <repo-root> — origin/HEAD, else the first of main/master/develop that exists, else main.
default_branch() {
  local r="$1" b
  b="$(git -C "$r" symbolic-ref --short refs/remotes/origin/HEAD 2>/dev/null | sed 's|^origin/||' || true)"
  [[ -n "$b" ]] && { echo "$b"; return 0; }
  for b in main master develop; do git -C "$r" show-ref --verify --quiet "refs/heads/$b" 2>/dev/null && { echo "$b"; return 0; }; done
  echo main
}

# is_copy_name <project-name> — worktree or backup copies are not projects.
is_copy_name() {
  case "$1" in *-BACKUP|*-backup|*-copy|*-old|*-bak|*.bak) return 0 ;; *) return 1 ;; esac
}
