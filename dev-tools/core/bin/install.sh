#!/usr/bin/env bash
# install.sh — wire a repository to ai-dev, or check that it still is. Idempotent. Run from anywhere inside the repository:
#   ai-dev/dev-tools/core/bin/install.sh              install or repair
#   ... --check                                     read-only drift report (exit 1 on drift)
#   ... --check --json                              the same, machine-readable (needs jq)
#   ... --refresh                                   also rewrite the managed regions of docker-compose.override.yaml
#   ... --profile <name> --language <name>          force the detected profile or language
#   ... --force                                     wire a folder whose name looks like a backup or copy
#
# Manages ONLY these items. All are git-excluded or live outside the repository; a tracked path is never overwritten:
#   ai-dev                       symlink to this toolkit
#   .git/info/exclude            ONE managed block (ai-dev, dgit.sh, docker-compose.override*, kit links); your own lines are kept
#   dgit.sh                      symlink, only for compose-app (git runs inside the application container)
#   .github/{skills,agents,instructions,hooks}/...   kit links chosen from agent-kit/manifest.tsv by profile and language
#   docker-compose.override.yaml rendered ONLY when absent (compose-app); --refresh rewrites the managed regions
#   docker-compose.override.ub.yaml  the ub-mode `ub` service (application image + shared workbench tools), kept in sync with the knobs
#   registry/ports.tsv           one row per compose-app project (host ports)
# plus ai-dev/projects-dev-notes/<project>/local-dev/ (project.env knobs are appended, never overwritten).
# Never touches the repository's .env or any tracked file. A repository wired to ANOTHER toolkit (a managed exclude block or kit links
# that are not ours) is refused: one toolkit per repository.
# Exit codes: 0 ok, 1 drift or cannot decide, 2 refused or bad usage.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
# shellcheck disable=SC1091
for lib in config project-root state-dir profile exclude-block links ports override-regions; do source "$SCRIPT_DIR/lib/$lib.sh"; done

CHECK_ONLY=false; JSON=false; REFRESH=false; FORCE=false; PROFILE_FLAG=""; LANGUAGE_FLAG=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --check) CHECK_ONLY=true ;;
    --json) JSON=true ;;
    --refresh) REFRESH=true ;;
    --force) FORCE=true ;;
    --profile) PROFILE_FLAG="${2:?--profile needs a value}"; shift ;;
    --language) LANGUAGE_FLAG="${2:?--language needs a value}"; shift ;;
    -h|--help) sed -n '2,20p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "[install] Unknown argument: $1" >&2; exit 2 ;;
  esac
  shift
done
[[ "$REFRESH" == true && "$CHECK_ONLY" == true ]] && { echo "[install] --refresh and --check cannot be combined" >&2; exit 2; }
if [[ "$JSON" == true ]] && ! command -v jq >/dev/null 2>&1; then echo "[install] --json needs jq" >&2; exit 2; fi

REPO_ROOT="$(resolve_project_root)" || exit 1
PROJECT_NAME="$(resolve_project_name "$REPO_ROOT")"
STATE_DIR="$(resolve_state_dir "$REPO_ROOT")"
TEMPLATES="$AIDEV_HOME/dev-tools/core/templates"
DGIT_TARGET="ai-dev/dev-tools/core/bin/dgit.sh"
OVERRIDE="$REPO_ROOT/docker-compose.override.yaml"
CLI_MANAGED=false
[[ -f "$REPO_ROOT/ai-dev/install.lock.json" ]] && CLI_MANAGED=true

DRIFT=0
RECORDS="$(mktemp)"; trap 'rm -f "$RECORDS"' EXIT
# rec <ok|drift|warn|fixed|info> <id> <message...>
rec() {
  local st="$1" id="$2"; shift 2
  printf '%s\t%s\t%s\n' "$id" "$st" "$*" >> "$RECORDS"
  [[ "$st" == drift ]] && DRIFT=$((DRIFT + 1))
  [[ "$JSON" == true ]] && return 0
  case "$st" in
    ok)    printf '  \033[32m✓\033[0m %s\n' "$*" ;;
    drift) printf '  \033[31m✗\033[0m %s\n' "$*" ;;
    warn)  printf '  \033[33m!\033[0m %s\n' "$*" ;;
    fixed) printf '  \033[36m→\033[0m %s\n' "$*" ;;
    info)  printf '  \033[2m·\033[0m %s\n' "$*" ;;
  esac
}
say() { [[ "$JSON" == true ]] || echo "$*"; }
finish_json() {
  jq -Rn --arg project "$PROJECT_NAME" --arg repo "$REPO_ROOT" --arg profile "${1:-}" --arg language "${2:-}" --arg branch "${3:-}" \
        --arg mode "$([[ "$CHECK_ONLY" == true ]] && echo check || echo install)" --argjson drift "$DRIFT" \
    '{project:$project, repo:$repo, profile:$profile, language:$language, defaultBranch:$branch, mode:$mode, drift:$drift,
      items:[inputs | split("\t") | {id:.[0], status:.[1], message:.[2]}]}' < "$RECORDS"
}

say "[install] repo    : $REPO_ROOT"
say "[install] project : $PROJECT_NAME"
say "[install] toolkit : $AIDEV_HOME"
say "[install] mode    : $([[ "$CHECK_ONLY" == true ]] && echo check || { [[ "$REFRESH" == true ]] && echo refresh || echo install; })"

# 0. a copy of a project is not a project ----------------------------------------------------------------
if is_copy_name "$PROJECT_NAME" && [[ "$FORCE" != true ]]; then
  rec drift name "'$PROJECT_NAME' looks like a backup or copy: not wired (re-run with --force to override)"
  [[ "$JSON" == true ]] && finish_json
  exit 2
fi

# 1. one toolkit per repository --------------------------------------------------------------------------
git_dir="$(git -C "$REPO_ROOT" rev-parse --git-common-dir 2>/dev/null || true)"
EXCLUDE=""
if [[ -n "$git_dir" ]]; then [[ "$git_dir" = /* ]] || git_dir="$REPO_ROOT/$git_dir"; EXCLUDE="$git_dir/info/exclude"; fi
foreign="$(eb_foreign "$EXCLUDE")"$'\n'"$(kit_foreign_links "$REPO_ROOT")"
foreign="$(printf '%s\n' "$foreign" | grep . | tr '\n' ' ' || true)"
if [[ -n "${foreign// }" ]]; then
  rec drift toolkit "this repository is wired to another toolkit (${foreign% }). One toolkit per repository: nothing was changed"
  [[ "$JSON" == true ]] && finish_json
  exit 2
fi

# 2. profile and language --------------------------------------------------------------------------------
[[ -f "$STATE_DIR/project.env" ]] && load_project_env "$STATE_DIR/project.env"
if [[ -n "$LANGUAGE_FLAG" ]]; then LANGUAGE="$LANGUAGE_FLAG"; LSRC=flag
elif [[ -n "${AIDEV_LANGUAGE:-}" ]]; then LANGUAGE="$AIDEV_LANGUAGE"; LSRC=project.env
else LANGUAGE="$(detect_language "$REPO_ROOT")"; LSRC=detected; fi
if [[ -n "$PROFILE_FLAG" ]]; then PROFILE="$PROFILE_FLAG"; PSRC=flag
elif [[ -n "${AIDEV_PROFILE:-}" ]]; then PROFILE="$AIDEV_PROFILE"; PSRC=project.env
else PROFILE="$(detect_profile "$REPO_ROOT" "$LANGUAGE")"; PSRC=detected; fi
if ! is_known_profile "$PROFILE" || ! is_known_language "$LANGUAGE"; then
  rec drift profile "unknown profile '$PROFILE' or language '$LANGUAGE' (profiles: $KNOWN_PROFILES; languages: $KNOWN_LANGUAGES)"
  [[ "$JSON" == true ]] && finish_json "$PROFILE" "$LANGUAGE"
  exit 1
fi
BRANCH="$(default_branch "$REPO_ROOT")"
RUNTIME=false; profile_runs_containers "$PROFILE" && RUNTIME=true
SOURCE_DIR="$(language_source_dir "$REPO_ROOT" "$LANGUAGE")"
rec ok profile "profile $PROFILE ($PSRC), language $LANGUAGE ($LSRC), default branch $BRANCH, application container: $RUNTIME"

# 3. ports and application settings (compose-app) ---------------------------------------------------------
ALIAS="$(ports_alias_for "$PROJECT_NAME")"
APP_SERVICE=""; APP_PORT=""; PGDB=""
if [[ "$RUNTIME" == true ]]; then
  APP_SERVICE="${AIDEV_APP_SERVICE:-$(compose_app_service "$REPO_ROOT")}"
  APP_PORT="${AIDEV_APP_PORT:-$(compose_app_port "$REPO_ROOT" "$APP_SERVICE")}"
  [[ -n "$APP_PORT" ]] || APP_PORT="$(language_setting "$LANGUAGE" LANG_APP_PORT)"; APP_PORT="${APP_PORT:-3000}"
  PGDB="${AIDEV_PGDATABASE:-$(derive_pgdatabase "$PROJECT_NAME")}"
  if [[ -z "$(ports_row "$PROJECT_NAME")" ]]; then
    if [[ "$CHECK_ONLY" == true ]]; then rec drift ports "no row for '$PROJECT_NAME' in registry/ports.tsv"
    else
      row="$(ports_allocate "$PROJECT_NAME" "$ALIAS")" || { [[ "$JSON" == true ]] && finish_json "$PROFILE" "$LANGUAGE" "$BRANCH"; exit 1; }
      rec fixed ports "allocated host ports: api $(cut -f3 <<<"$row"), health $(cut -f4 <<<"$row"), alias $(cut -f2 <<<"$row")"
    fi
  fi
  if [[ -n "$(ports_row "$PROJECT_NAME")" ]]; then
    ALIAS="$(ports_field "$PROJECT_NAME" alias)"
    API_PORT="$(ports_field "$PROJECT_NAME" api)"; HEALTH_PORT="$(ports_field "$PROJECT_NAME" health)"
    rec ok ports "registry: api $API_PORT, health $HEALTH_PORT, alias $ALIAS"
  fi
  while IFS= read -r c; do [[ -n "$c" ]] && rec drift ports-conflict "conflict in registry/ports.tsv: $c"; done < <(ports_conflicts)
  [[ -n "$APP_SERVICE" ]] || rec drift app-service "no compose service with a build section; set AIDEV_APP_SERVICE in project.env"
fi

# 4. the ai-dev link or CLI-managed runtime -------------------------------------------------------------------
link="$REPO_ROOT/ai-dev"
if [[ "$CLI_MANAGED" == true ]]; then
  rec info link "ai-dev folder: managed by ai-dev CLI"
elif [[ -e "$link" && "$(cd "$link" && pwd -P)" == "$AIDEV_HOME" ]]; then rec ok link "ai-dev -> $AIDEV_HOME"
elif [[ -L "$link" && ! -e "$link" ]]; then
  if [[ "$CHECK_ONLY" == true ]]; then rec drift link "ai-dev is a dangling link (the toolkit moved?)"
  else ln -sfn "$(realpath --relative-to="$REPO_ROOT" "$AIDEV_HOME")" "$link"; rec fixed link "repaired the dangling ai-dev link"; fi
elif [[ -e "$link" || -L "$link" ]]; then rec drift link "ai-dev exists but does not resolve to $AIDEV_HOME (fix it by hand)"
elif [[ "$CHECK_ONLY" == true ]]; then rec drift link "ai-dev link missing"
else
  rel="$(realpath --relative-to="$REPO_ROOT" "$AIDEV_HOME" 2>/dev/null || echo "$AIDEV_HOME")"
  ln -s "$rel" "$link"; rec fixed link "created ai-dev -> $rel"
fi

# 5. dgit.sh (compose-app: git runs inside the application container so its hooks have their toolchain) ----------
if [[ "$RUNTIME" == true ]]; then
  dgit="$REPO_ROOT/dgit.sh"
  if [[ -L "$dgit" && "$(readlink "$dgit")" == "$DGIT_TARGET" && -e "$dgit" ]]; then rec ok dgit "dgit.sh -> $DGIT_TARGET"
  elif [[ -e "$dgit" && ! -L "$dgit" ]]; then rec drift dgit "dgit.sh is a regular file, not the toolkit symlink (left untouched)"
  elif [[ "$CHECK_ONLY" == true ]]; then rec drift dgit "dgit.sh missing or dangling"
  else ln -sfn "$DGIT_TARGET" "$dgit"; rec fixed dgit "dgit.sh -> $DGIT_TARGET"; fi
else rec info dgit "dgit.sh not wired for profile $PROFILE (no application container to run git in)"; fi

# 6. kit links (never over a tracked or real path) -----------------------------------------------------------------
KIT_PATTERNS=()
while IFS=$'\t' read -r item kind lpath; do
  [[ -n "${item:-}" ]] || continue
  KIT_PATTERNS+=("$lpath")
  if [[ "$CLI_MANAGED" == true ]]; then
    st="managed"
  elif [[ "$CHECK_ONLY" == true ]]; then
    st="$(kit_link_state "$REPO_ROOT" "$lpath" "$item")"
  else
    st="$(kit_link_apply "$REPO_ROOT" "$lpath" "$item")"
  fi
  case "$st" in
    ok) rec ok "kit:$lpath" "kit link $lpath" ;;
    missing) if [[ "$CHECK_ONLY" == true ]]; then rec drift "kit:$lpath" "kit link $lpath missing"; else rec fixed "kit:$lpath" "created kit link $lpath"; fi ;;
    wrong) if [[ "$CHECK_ONLY" == true ]]; then rec drift "kit:$lpath" "kit link $lpath points elsewhere"; else rec fixed "kit:$lpath" "repaired kit link $lpath"; fi ;;
    blocked-tracked) rec warn "kit:$lpath" "skipped $lpath: the path is TRACKED by git (never overwritten)" ;;
    blocked-exists) rec warn "kit:$lpath" "skipped $lpath: a real file or folder is there (never overwritten)" ;;
    no-item) rec warn "kit:$lpath" "the manifest lists $item but agent-kit/$item does not exist" ;;
    managed) rec info "kit:$lpath" "info: managed by ai-dev CLI" ;;
  esac
done < <(kit_rows "$PROFILE" "$LANGUAGE")
[[ ${#KIT_PATTERNS[@]} -gt 0 ]] || rec info kit "the agent-kit manifest has no items for profile $PROFILE, language $LANGUAGE yet"

# 7. .git/info/exclude: ONE managed block -------------------------------------------------------------------------
if [[ "$CLI_MANAGED" == true ]]; then
  rec info exclude "info: managed by ai-dev CLI"
elif [[ -n "$EXCLUDE" ]]; then
  PATTERNS=("ai-dev")
  [[ "$RUNTIME" == true ]] && PATTERNS+=("dgit.sh" "docker-compose.override*")
  PATTERNS+=("${KIT_PATTERNS[@]}")
  # ub-mode quality tools (dev-tools/workbench/bin/ub.sh) write snapshots and coverage; never tracked.
  [[ "$(language_setting "$LANGUAGE" LANG_UB_GATES)" == yes ]] && PATTERNS+=(".metrics/" "**/target/coverage/" "**/target/mutation-workers/" "**/target/mutator-backup/" ".coverage")
  if eb_in_sync "$EXCLUDE" "${PATTERNS[@]}"; then rec ok exclude "git exclude block current (${#PATTERNS[@]} patterns)"
  elif [[ "$CHECK_ONLY" == true ]]; then rec drift exclude "the managed block in .git/info/exclude is missing or outdated"
  else eb_write "$EXCLUDE" "${PATTERNS[@]}" || true; rec fixed exclude "wrote the managed block (${#PATTERNS[@]} patterns); other lines kept as written"; fi
  tracked_bad=""
  for pat in "${PATTERNS[@]}"; do
    case "$pat" in *'*'*) continue ;; esac
    link_is_tracked "$REPO_ROOT" "$pat" && tracked_bad="$tracked_bad $pat"
  done
  [[ -z "$tracked_bad" ]] || rec warn exclude-tracked "git already TRACKS:${tracked_bad}. The exclude block cannot hide tracked paths (untrack them yourself)"
else rec warn exclude "not a git repository: nothing to exclude"; fi

# 8. state folder and knobs -----------------------------------------------------------------------------------
KNOBS=("AIDEV_PROFILE=$PROFILE" "AIDEV_LANGUAGE=$LANGUAGE" "AIDEV_DEFAULT_BRANCH=$BRANCH" "AIDEV_SOURCE_DIR=$SOURCE_DIR")
if [[ "$RUNTIME" == true && -n "$(ports_row "$PROJECT_NAME")" ]]; then
  KNOBS+=("AIDEV_APP_SERVICE=$APP_SERVICE" "AIDEV_APP_PORT=$APP_PORT" "AIDEV_APP_HEALTH_PORT=${AIDEV_APP_HEALTH_PORT:-$APP_PORT}" "AIDEV_APP_ALIAS=$ALIAS"
         "AIDEV_API_PORT=$API_PORT" "AIDEV_HEALTH_PORT=$HEALTH_PORT" "AIDEV_PGDATABASE=$PGDB")
fi
UB_GATES=false; [[ "$(language_setting "$LANGUAGE" LANG_UB_GATES)" == yes ]] && UB_GATES=true
if [[ "$UB_GATES" == true ]]; then
  KNOBS+=("UB_SRC=$SOURCE_DIR" "UB_CRAP_MAX=10" "UB_DRY_MIN=0.8" "UB_MUTATE_MAX_WORKERS=4")
  for k in TEST_CMD COVERAGE_CMD APP_WORKDIR KEEP_IMAGE_DIRS; do
    v="$(language_setting "$LANGUAGE" "LANG_UB_$k")"; [[ -n "$v" ]] && KNOBS+=("UB_$k=$v")
  done
  [[ -n "$APP_SERVICE" ]] && KNOBS+=("UB_APP_SERVICE=$APP_SERVICE")
fi
pe="$STATE_DIR/project.env"
if [[ "$CHECK_ONLY" == true ]]; then
  if [[ "$CLI_MANAGED" == true ]]; then
    rec info state "info: managed by ai-dev CLI"
  elif [[ ! -f "$pe" ]]; then
    rec drift state "project.env missing"
  else
    for kv in "${KNOBS[@]}"; do grep -qE "^${kv%%=*}=" "$pe" || rec drift "knob:${kv%%=*}" "project.env lacks ${kv%%=*}"; done
  fi
else
  _SD_REPO_ROOT="$REPO_ROOT"; _SD_PROJECT_NAME="$PROJECT_NAME"
  ensure_state_dir "$REPO_ROOT" >/dev/null 2>&1
  rec ok state "state folder: $STATE_DIR"
  added=0
  for kv in "${KNOBS[@]}"; do grep -qE "^${kv%%=*}=" "$pe" || { printf '%s\n' "$kv" >> "$pe"; added=$((added + 1)); }; done
  [[ $added -eq 0 ]] || rec fixed knobs "project.env: appended $added knob(s)"
fi

# 9. compose override (compose-app) -----------------------------------------------------------------------------
if [[ "$RUNTIME" == true && -n "$APP_SERVICE" && -n "$(ports_row "$PROJECT_NAME")" ]]; then
  render_into() {
    AIDEV_APP_SERVICE="$APP_SERVICE" AIDEV_APP_PORT="$APP_PORT" AIDEV_APP_HEALTH_PORT="${AIDEV_APP_HEALTH_PORT:-$APP_PORT}" AIDEV_APP_ALIAS="$ALIAS" \
    AIDEV_API_PORT="$API_PORT" AIDEV_HEALTH_PORT="$HEALTH_PORT" AIDEV_PGDATABASE="$PGDB" \
    _SD_REPO_ROOT="$REPO_ROOT" _SD_PROJECT_NAME="$PROJECT_NAME" _SD_STATE_DIR="$STATE_DIR" render_template "$TEMPLATES/docker-compose.override.yaml.tmpl" "$1"
  }
  if [[ ! -f "$OVERRIDE" ]]; then
    if [[ "$CHECK_ONLY" == true ]]; then rec drift override "docker-compose.override.yaml missing"
    else render_into "$OVERRIDE"; rec fixed override "rendered docker-compose.override.yaml from the template"; fi
  else
    override_ok=true
    mapfile -t have_regions < <(region_names "$OVERRIDE")
    if [[ ${#have_regions[@]} -eq 0 ]]; then
      rec info override-regions "the override has no managed regions (written by hand?): left as it is"
    else
      fresh="$(mktemp)"; render_into "$fresh"
      for name in "${have_regions[@]}"; do
        [[ "$(region_text "$OVERRIDE" "$name")" == "$(region_text "$fresh" "$name")" ]] && continue
        if [[ "$REFRESH" == true ]]; then region_replace "$OVERRIDE" "$name" "$(region_text "$fresh" "$name")"; rec fixed "override:$name" "refreshed managed region '$name'"
        else rec drift "override:$name" "managed region '$name' differs from the template (run install.sh --refresh)"; override_ok=false; fi
      done
      rm -f "$fresh"
    fi
    [[ "$override_ok" == true ]] && rec ok override "docker-compose.override.yaml (managed regions current; project extras untouched)"
  fi
fi

# 9b. ub-mode quality tools: the git-excluded docker-compose.override.ub.yaml (application container, gated language) -------------
if [[ "$RUNTIME" == true && "$UB_GATES" == true && -n "$APP_SERVICE" ]]; then
  # shellcheck source=../../workbench/lib/ub-compose.sh
  source "$AIDEV_HOME/dev-tools/workbench/lib/ub-compose.sh"
  [[ -f "$STATE_DIR/project.env" ]] && load_project_env "$STATE_DIR/project.env"
  ub_state="$(ub_compose_state "$REPO_ROOT")"
  if [[ "$ub_state" == ok ]]; then rec ok ub-compose "$UB_COMPOSE_FILE_NAME current (ub.sh runs the gates in the application image)"
  elif [[ "$CHECK_ONLY" == true ]]; then rec drift ub-compose "$UB_COMPOSE_FILE_NAME $ub_state (run install.sh, or ub.sh compose --refresh)"
  else ub_compose_render "$REPO_ROOT" "$REPO_ROOT/$UB_COMPOSE_FILE_NAME"; rec fixed ub-compose "rendered $UB_COMPOSE_FILE_NAME ($ub_state before)"; fi
fi

say ""
if [[ "$CHECK_ONLY" == true ]]; then
  if [[ $DRIFT -eq 0 ]]; then say "[install] no drift"; else say "[install] $DRIFT drift item(s). Run install.sh to repair."; fi
else say "[install] done."; fi
[[ "$JSON" == true ]] && finish_json "$PROFILE" "$LANGUAGE" "$BRANCH"
[[ $DRIFT -eq 0 ]]
