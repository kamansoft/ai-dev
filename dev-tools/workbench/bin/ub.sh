#!/usr/bin/env bash
# ub.sh — ub-mode quality tools for the current project, always in Docker (docs/architecture.md, "The workbench").
#
#   ub.sh init [--uml] [--update]          fill the shared tools volume (once per machine; --uml adds uml-viewer)
#   ub.sh compose [--refresh]              render the git-excluded docker-compose.override.ub.yaml
#   ub.sh crap   [--changed] [path...]     crapper with coverage, in the project's app image (H1, H2)
#   ub.sh dry    [--changed] [path...]     dryer (threshold UB_DRY_MIN), in the workbench
#   ub.sh mutate [--changed] [path...]     mutator in the app image, then the survivor control (H3, H4)
#   ub.sh gate   [--story ID] [--base REV] crap + dry + mutate on the changed files, then the gate report
#   ub.sh uml ir --policy FILE --out DIR [--src-root DIR]     uml-viewer IR, repository read-only (H5)
#   ub.sh uml render --ir FILE --out FILE.md [--metrics] [--component X] [--title T]
#   ub.sh status                           what is installed and how this project is wired
#
# --changed = source files added or modified since the merge-base with the default branch, plus untracked
# ones, under UB_SRC, tests excluded (UB_BASE overrides the base). Knobs (local-dev/project.env, no quotes): UB_SRC, UB_TEST_CMD,
# UB_COVERAGE_CMD, UB_CRAP_MAX (10), UB_DRY_MIN (0.8), UB_MUTATE_MAX_WORKERS (4), UB_APP_SERVICE,
# UB_APP_IMAGE, UB_APP_WORKDIR, UB_KEEP_IMAGE_DIRS. Writes only .metrics/, target/ and coverage reports (all git-excluded).
set -euo pipefail

WB_BIN="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
# shellcheck source=../../core/bin/lib/config.sh
source "$WB_BIN/../../core/bin/lib/config.sh"
# shellcheck source=../lib/workbench-image.sh
source "$WB_BIN/../lib/workbench-image.sh"
# shellcheck source=../lib/ub-compose.sh
source "$WB_BIN/../lib/ub-compose.sh"
LDT="$WB_HOME/../core/bin"
# shellcheck source=../../core/bin/lib/project-root.sh
source "$LDT/lib/project-root.sh"
# shellcheck source=../../core/bin/lib/state-dir.sh
source "$LDT/lib/state-dir.sh"

die() { echo "[ub] ERROR: $1" >&2; exit "${2:-1}"; }
say() { echo "[ub] $*" >&2; }
usage() { sed -n '2,19p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; }

case "${1:-}" in init|-h|--help|"") ROOT="$PWD"; PROJECT=""; STATE="" ;; # machine-wide commands: no project needed
  *) ROOT="$(resolve_project_root)" || exit 1
     PROJECT="$(resolve_project_name "$ROOT")"
     STATE="$(resolve_state_dir "$ROOT")"
     load_project_env "$STATE/project.env" ;;
esac
CRAP_MAX="${UB_CRAP_MAX:-10}"; DRY_MIN="${UB_DRY_MIN:-0.8}"; WORKERS="${UB_MUTATE_MAX_WORKERS:-4}"
SRC="${UB_SRC:-${AIDEV_SOURCE_DIR:-src}}"
UIDGID="$(id -u):$(id -g)"
VERSIONS="$WB_HOME/versions.env"

# ---- runners -------------------------------------------------------------------------------------
# wb [docker-run options --] <cmd...>: the workbench, repository at /work, tools volume read-only.
wb() {
  local opts=()
  while [[ $# -gt 0 && "$1" != "--" ]]; do opts+=("$1"); shift; done
  [[ "${1:-}" == "--" ]] && shift
  wb_ensure_image
  docker run --rm --user "$UIDGID" -e HOME=/tmp -v "$WB_VOLUME:/opt/ub:ro" -v "$WB_HOME/lib:/opt/wb/lib:ro" \
    -v "$ROOT:/work" -w /work "${opts[@]}" "$WB_IMAGE" "$@"
}
# app <cmd...>: the project's own app image (ub service), tools at /opt/ub.
app() {
  ensure_compose
  (cd "$ROOT" && env UID="$(id -u)" GID="$(id -g)" COMPOSE_FILE="${UB_COMPOSE_BASE:-$(ub_compose_base "$ROOT")}:$UB_COMPOSE_FILE_NAME" \
    docker compose --profile ub run --rm -T --no-deps "${APP_RUN_OPTS[@]}" ub "$@") 2> >(grep -v 'variable is not set' >&2)
}
APP_RUN_OPTS=()

ensure_volume() {
  docker run --rm -v "$WB_VOLUME:/opt/ub:ro" alpine:3.24 test -x /opt/ub/bin/crapper 2>/dev/null \
    || die "the tools volume $WB_VOLUME is empty: run ub.sh init (once per machine)"
}
ensure_uml() {
  docker run --rm -v "$WB_VOLUME:/opt/ub:ro" alpine:3.24 test -x /opt/ub/bin/uml-ir 2>/dev/null \
    || die "uml-viewer is not in $WB_VOLUME: run ub.sh init --uml"
}
ensure_compose() {
  local st; st="$(ub_compose_state "$ROOT")"
  if [[ "$st" != ok ]]; then ub_compose_render "$ROOT" "$ROOT/$UB_COMPOSE_FILE_NAME"; say "rendered $UB_COMPOSE_FILE_NAME ($st before)"; fi
  local image; image="$(sed -n 's/^    image: //p' "$ROOT/$UB_COMPOSE_FILE_NAME")"
  docker image inspect "$image" >/dev/null 2>&1 \
    || die "the app image $image is not built yet: start the application once (ai-dev/dev-tools/core/bin/run.sh up --build) or set UB_APP_IMAGE"
}

# Vitest coverage provider matching the project's vitest, in the per-project node volume (H1).
ensure_vitest_provider() {
  local want have
  want="$({ sed -n 's/.*"version": *"\([^"]*\)".*/\1/p' "$ROOT/node_modules/vitest/package.json" 2>/dev/null || true; } | head -n1)"
  # node_modules often lives only in the application image (UB_KEEP_IMAGE_DIRS): ask the container.
  [[ -n "$want" ]] || want="$(app sh -c 'cat node_modules/vitest/package.json 2>/dev/null || true' | sed -n 's/.*"version": *"\([^"]*\)".*/\1/p' | head -n1)"
  [[ -n "$want" ]] || return 0
  have="$(app sh -c 'cat /node_modules/@vitest/coverage-v8/package.json 2>/dev/null || true' | sed -n 's/.*"version": *"\([^"]*\)".*/\1/p' | head -n1)"
  [[ "$have" == "$want" ]] && return 0
  say "installing @vitest/coverage-v8@$want into the ub node volume (outside the project)"
  APP_RUN_OPTS=(--user 0 -e HOME=/tmp -w /tmp)
  app sh -c "rm -rf /node_modules/* /node_modules/.[!.]* 2>/dev/null; mkdir -p /tmp/p && cd /tmp/p && npm init -y >/dev/null \
    && npm install --silent --no-audit --no-fund @vitest/coverage-v8@$want && cp -R node_modules/. /node_modules/ && chmod -R a+rX /node_modules"
  APP_RUN_OPTS=()
}

# ---- changed files ---------------------------------------------------------------------------------
BASE=""
resolve_base() {
  [[ -n "$BASE" ]] && return 0
  [[ -n "${UB_BASE:-}" ]] && { BASE="$UB_BASE"; return 0; }
  local b="${AIDEV_DEFAULT_BRANCH:-main}"
  BASE="$(wb -- sh -c "git merge-base HEAD origin/$b 2>/dev/null || git merge-base HEAD $b 2>/dev/null || git rev-parse HEAD")"
}
changed_files() {
  resolve_base
  wb -- sh -c "{ git diff --name-only --diff-filter=AM $BASE; git ls-files --others --exclude-standard; } | sort -u" \
    | grep -E "^${SRC%/}/" \
    | grep -E '\.(ts|tsx|js|jsx|mjs|cjs|py|go|java|rs|clj|swift)$' \
    | grep -vE '(\.(test|spec)\.[cm]?[jt]sx?$)|(/test_[^/]*\.py$)|(_test\.(py|go)$)|(^|/)(tests?|specs?|__tests__)/' || true
}
# targets <args...>: --changed -> changed files; paths as given; nothing -> UB_SRC
TARGETS=()
targets() {
  TARGETS=()
  local changed=false a
  for a in "$@"; do [[ "$a" == "--changed" ]] && changed=true || TARGETS+=("$a"); done
  if [[ "$changed" == true ]]; then mapfile -t TARGETS < <(changed_files); [[ ${#TARGETS[@]} -gt 0 ]] || { say "no changed source files under $SRC"; return 1; }
  elif [[ ${#TARGETS[@]} -eq 0 ]]; then TARGETS=("$SRC"); fi
}

# ---- commands ----------------------------------------------------------------------------------------
cmd_init() {
  local uml=false update=""
  for a in "$@"; do case "$a" in --uml) uml=true ;; --update) update=--update ;; *) die "init: unknown option $a" 2 ;; esac; done
  wb_ensure_image ${update:+--rebuild}
  docker volume create "$WB_VOLUME" >/dev/null
  docker run --rm --env-file "$VERSIONS" -v "$WB_VOLUME:/opt/ub" "$WB_IMAGE" wb-init $update
  [[ "$uml" == true ]] && docker run --rm --env-file "$VERSIONS" -v "$WB_VOLUME:/opt/ub" "$WB_IMAGE" wb-init-uml
  return 0
}

cmd_compose() {
  local st; st="$(ub_compose_state "$ROOT")"
  if [[ "$st" == ok && "${1:-}" != "--refresh" ]]; then say "$UB_COMPOSE_FILE_NAME current"; return 0; fi
  ub_compose_render "$ROOT" "$ROOT/$UB_COMPOSE_FILE_NAME"; say "rendered $UB_COMPOSE_FILE_NAME"
}

coverage_reports() { find "$ROOT/target/coverage" "$ROOT/coverage" -name lcov.info -size +0c "$@" 2>/dev/null || true; }

cmd_crap() {
  ensure_volume; targets "$@" || return 0
  ensure_vitest_provider
  local marker; marker="$(mktemp)"
  local cov=(); [[ -n "${UB_COVERAGE_CMD:-}" ]] && cov=(--coverage-command "$UB_COVERAGE_CMD")
  app /opt/ub/bin/crapper "${cov[@]}" "${TARGETS[@]}"
  # H2: crapper scores everything 0 % and still exits 0 when coverage is missing — refuse that result.
  if [[ -z "$(coverage_reports -newer "$marker")" ]]; then
    rm -f "$marker"; die "no coverage report was produced (target/coverage/**/lcov.info): the CRAP scores above are not valid. Check UB_COVERAGE_CMD" 3
  fi
  rm -f "$marker"
}

cmd_dry() {
  ensure_volume; targets "$@" || return 0
  wb -- /opt/ub/bin/dryer --threshold "$DRY_MIN" "${TARGETS[@]}"
}

# H3: a Vitest config outside the repository root is reached through mutator's worker symlink unless the
# test command sets --root; without it every mutant falsely survives.
check_test_cmd() {
  [[ -n "${UB_TEST_CMD:-}" ]] || die "UB_TEST_CMD is not set in local-dev/project.env (mutator needs the project's test command)" 2
  if [[ "$UB_TEST_CMD" == *vitest* && "$UB_TEST_CMD" != *--root* ]] \
     && ! compgen -G "$ROOT/vitest.config.*" >/dev/null && ! compgen -G "$ROOT/vite.config.*" >/dev/null \
     && [[ -n "$(find "$ROOT" -maxdepth 4 \( -name node_modules -o -name .git \) -prune -o \( -name 'vitest.config.*' -o -name 'vite.config.*' \) -print -quit)" ]]; then
    die "UB_TEST_CMD runs vitest without --root but the Vitest config is not at the repository root (rule H3): add --root <package dir> --config <file>" 2
  fi
}

# H4: re-check the first survivor by hand. Apply that single mutation to the real file, run the tests,
# restore the file byte for byte. If the tests FAIL, mutator's survivor was false: the setup is broken.
control_survivor() {
  local line="$1" file ln from to backup rc
  read -r file from to < <(sed -E 's/^SURVIVED +([^:]+):([0-9]+) +(.+) -> (.+)$/\1:\2 \3 \4/' <<<"$line")
  ln="${file##*:}"; file="${file%:*}"
  [[ -f "$ROOT/$file" && -n "$from" && -n "$to" && "$from" != delete* ]] || { say "control skipped for: $line"; return 0; }
  backup="$(mktemp)"; cp -p "$ROOT/$file" "$backup"
  CONTROL_RESTORE=("$backup" "$ROOT/$file")
  trap 'cp -p "${CONTROL_RESTORE[0]}" "${CONTROL_RESTORE[1]}"' EXIT INT TERM
  wb -- python3 -c '
import sys; p,n,a,b=sys.argv[1],int(sys.argv[2]),sys.argv[3],sys.argv[4]
L=open(p,encoding="utf-8").read().split("\n"); i=n-1
if a not in L[i]: sys.exit(5)
L[i]=L[i].replace(a,b,1); open(p,"w",encoding="utf-8").write("\n".join(L))' "$file" "$ln" "$from" "$to" || { trap - EXIT INT TERM; rm -f "$backup"; say "control skipped (operator not found on the line)"; return 0; }
  rc=0; app sh -c "$UB_TEST_CMD" >/dev/null 2>&1 || rc=$?
  cp -p "$backup" "$ROOT/$file"; trap - EXIT INT TERM
  cmp -s "$backup" "$ROOT/$file" || die "could not restore $file after the control run" 9
  rm -f "$backup"
  if [[ "$rc" -ne 0 ]]; then
    die "mutation setup broken (rule H4): '$line' was reported as surviving, but the test suite FAILS with that change. Check UB_TEST_CMD (--root)" 4
  fi
  say "control: the first survivor is real (tests still pass with it)"
}

cmd_mutate() {
  ensure_volume; check_test_cmd; targets "$@" || return 0
  [[ -n "$(coverage_reports)" ]] || { say "no coverage report yet: running ub.sh crap first"; cmd_crap "${TARGETS[@]}"; }
  local out rc=0; out="$(mktemp)"
  app /opt/ub/bin/mutator --use-existing-coverage --test-command "$UB_TEST_CMD" --max-workers "$WORKERS" "${TARGETS[@]}" | tee "$out" || rc=$?
  local first; first="$(grep -m1 '^SURVIVED ' "$out" || true)"; rm -f "$out"
  [[ -n "$first" ]] && control_survivor "$first"
  return "$rc"
}

cmd_gate() {
  local story="" a
  while [[ $# -gt 0 ]]; do case "$1" in --story) story="$2"; shift 2 ;; --base) BASE="$2"; shift 2 ;; *) die "gate: unknown option $1" 2 ;; esac; done
  resolve_base
  local files; mapfile -t files < <(changed_files)
  [[ ${#files[@]} -gt 0 ]] || { say "no changed source files under $SRC since $BASE: nothing to gate"; return 0; }
  say "base $BASE; ${#files[@]} changed file(s)"
  cmd_crap "${files[@]}"
  wb -- /opt/ub/bin/dryer --threshold "$DRY_MIN" "$SRC" >/dev/null
  cmd_mutate "${files[@]}" || true
  local report rc=0; report="$(mktemp)"
  wb -- /opt/ub/py-musl/bin/python3 /opt/wb/lib/gate-report.py --base "$BASE" --crap-max "$CRAP_MAX" --dry-min "$DRY_MIN" \
    --src "$SRC" --title "Quality gates${story:+ - $story}" "${files[@]}" > "$report" || rc=$?
  cat "$report"
  if [[ -n "$story" ]]; then
    local dir
    if [[ -n "${AIDEV_TOOLKIT_HOME:-}" ]]; then dir="$AIDEV_TOOLKIT_HOME/projects-dev-notes/$PROJECT/$story/logs"
    elif [[ "${AIDEV_RUNTIME_COPY:-false}" == true ]]; then dir="$AIDEV_HOME/local-dev/logs/$story"
    else dir="$AIDEV_HOME/projects-dev-notes/$PROJECT/$story/logs"; fi
    mkdir -p "$dir"; local dest; dest="$dir/$(date +%Y-%m-%d-%H%M)-$story-quality.md"
    cp "$report" "$dest"; say "report: $dest"
  fi
  rm -f "$report"
  return "$rc"
}

cmd_uml() {
  local sub="${1:-}"; shift || true
  case "$sub" in
    ir)
      local policy="" out="" srcroot="."
      while [[ $# -gt 0 ]]; do case "$1" in --policy) policy="$2"; shift 2 ;; --out) out="$2"; shift 2 ;; --src-root) srcroot="$2"; shift 2 ;; *) die "uml ir: unknown option $1" 2 ;; esac; done
      [[ -f "$policy" && -n "$out" ]] || die "usage: ub.sh uml ir --policy FILE --out DIR" 2
      ensure_uml; policy="$(realpath -- "$policy")"; mkdir -p "$out"; out="$(realpath -- "$out")"
      local name; name="$(basename "$policy" .policy.edn)"
      wb_ensure_image
      # H5: scan a temporary copy (NodeNext ./x.js specifiers rewritten); the repository is mounted read-only.
      docker run --rm --user "$UIDGID" -e HOME=/tmp -v "$WB_VOLUME:/opt/ub:ro" -v "$WB_HOME/lib:/opt/wb/lib:ro" \
        -v "$ROOT:/work:ro" -v "$(dirname "$policy"):$(dirname "$policy"):ro" -v "$out:$out" "$WB_IMAGE" sh -c '
          mkdir -p /tmp/scan && cd /work && tar --exclude=node_modules --exclude=.git --exclude=target --exclude=dist --exclude=.metrics -cf - "$1" | tar -xf - -C /tmp/scan
          cd /tmp/scan && python3 /opt/wb/lib/strip-js-specifiers.py . && /opt/ub/bin/uml-ir "$2" "$3"' sh "$srcroot" "$policy" "$out/$name.edn"
      say "IR: $out/$name.edn" ;;
    render)
      local ir="" out="" args=()
      while [[ $# -gt 0 ]]; do case "$1" in --ir) ir="$2"; shift 2 ;; --out) out="$2"; shift 2 ;; --metrics) args+=(--metrics /work/.metrics); shift ;;
        --component|--title|--crap-max) args+=("$1" "$2"); shift 2 ;; *) die "uml render: unknown option $1" 2 ;; esac; done
      [[ -f "$ir" && -n "$out" ]] || die "usage: ub.sh uml render --ir FILE --out FILE.md [--metrics] [--component X] [--title T]" 2
      ir="$(realpath -- "$ir")"; mkdir -p "$(dirname "$out")"; out="$(realpath -m -- "$out")"
      wb -v "$(dirname "$ir"):$(dirname "$ir"):ro" -- python3 /opt/wb/lib/ir2mermaid.py "$ir" "${args[@]}" > "$out"
      say "diagram: $out" ;;
    *) die "usage: ub.sh uml ir|render ..." 2 ;;
  esac
}

cmd_status() {
  echo "project      $PROJECT ($ROOT)"
  echo "image        $WB_IMAGE: $(docker image inspect -f '{{.Size}}' "$WB_IMAGE" 2>/dev/null | awk '{printf "%d MB", $1/1048576}' || echo 'not built')"
  echo "volume       $WB_VOLUME: $(docker run --rm -v "$WB_VOLUME:/opt/ub:ro" alpine:3.24 sh -c 'cat /opt/ub/tools.lock 2>/dev/null | tr "\n" " "; test -x /opt/ub/bin/uml-ir && echo "+ uml"' 2>/dev/null || echo empty)"
  echo "compose      $UB_COMPOSE_FILE_NAME: $(ub_compose_state "$ROOT")"
  echo "source       $SRC"
  echo "tests        ${UB_TEST_CMD:-<UB_TEST_CMD not set>}"
  echo "coverage     ${UB_COVERAGE_CMD:-<crapper default>}"
  echo "thresholds   CRAP < $CRAP_MAX, duplication < $DRY_MIN, mutate workers $WORKERS"
}

cmd="${1:-}"; shift || true
case "$cmd" in
  init) cmd_init "$@" ;; compose) cmd_compose "$@" ;; crap) cmd_crap "$@" ;; dry) cmd_dry "$@" ;;
  mutate) cmd_mutate "$@" ;; gate) cmd_gate "$@" ;; uml) cmd_uml "$@" ;; status) cmd_status ;;
  -h|--help|"") usage ;;
  *) die "unknown command: $cmd (see --help)" 2 ;;
esac
