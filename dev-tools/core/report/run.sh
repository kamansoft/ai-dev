#!/usr/bin/env bash
# report/run.sh: render a story's acceptance report inside a throwaway container (python3 in the shared workbench image, no network).
#   usage: report/run.sh <story-scripts-dir>
# Reads <dir>/spec.json and <dir>/cases.jsonl (written by the story harness) and writes
# <story>/logs/<stem>.md plus a same-stem .jsonl, where stem = YYYYMMDDTHHMMSSZ-<SCOPE>-<ENV>-<kind> built from the spec.
# Rendering never runs on the host.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
DIR="$(cd "${1:?usage: run.sh <story-scripts-dir>}" && pwd -P)"
STORY="$(dirname "$DIR")"
SPEC="$DIR/spec.json"; CASES="$DIR/cases.jsonl"
[[ -f "$SPEC" && -f "$CASES" ]] || { echo "[report] need $SPEC and $CASES" >&2; exit 1; }
docker info >/dev/null 2>&1 || { echo "[report] Docker daemon not reachable" >&2; exit 1; }
# shellcheck source=../../workbench/lib/workbench-image.sh
source "$HERE/../../workbench/lib/workbench-image.sh"
IMAGE="${AIDEV_PROBE_IMAGE:-$WB_IMAGE}"
if [[ "$IMAGE" == "$WB_IMAGE" ]]; then wb_ensure_image
else docker image inspect "$IMAGE" >/dev/null 2>&1 || docker build -q -t "$IMAGE" "$HERE/../probe" >/dev/null; fi
mkdir -p "$STORY/logs"
RUN=(docker run --rm --network none --user "$(id -u):$(id -g)" -v "$STORY:$STORY" -v "$HERE:$HERE:ro" -w "$STORY" "$IMAGE")

read -r ts scope env kind < <("${RUN[@]}" python3 -c "
import json,re
s=json.load(open('$SPEC'))
ts=re.sub(r'[-:]','',s['runAtUtc'])[:15]+'Z'
print(ts,'-'.join(s['tickets']),s['env'].upper(),s['kind'])")
stem="${ts}-${scope}-${env}-${kind}"
"${RUN[@]}" python3 "$HERE/render-report.py" --spec "$SPEC" --cases "$CASES" --out "$STORY/logs/$stem.md"
cp "$CASES" "$STORY/logs/$stem.jsonl"
echo "[report] $STORY/logs/$stem.md"
