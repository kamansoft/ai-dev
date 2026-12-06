#!/usr/bin/env bash
# status.sh: health of the vector stack and a per-project overview.
#   status.sh [--json]     --json: one machine-readable object, with the freshness of every indexed project
# Freshness: fresh (nothing changed since the index), stale (N files changed), never (no index), unknown (folder gone).
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
json=false; [[ "${1:-}" == --json ]] && json=true
$json && ! command -v jq >/dev/null 2>&1 && vs_die "--json needs jq"
vs_docker_ok

running=false; vs_container_running && running=true
qdrant=false; curl -sf --max-time 5 -o /dev/null "${QDRANT_HOST_URL}/" 2>/dev/null && qdrant=true

if $json; then
  projects='[]'
  if [[ -s "$VS_REGISTRY" ]]; then
    while IFS=$'\t' read -r p col src ts; do
      read -r state changed < <(vs_freshness "$src" "$ts")
      pts="$(curl -sf --max-time 5 "${QDRANT_HOST_URL}/collections/${col}" 2>/dev/null | jq -r '.result.points_count // null' || true)"
      projects="$(jq -c --arg p "$p" --arg c "$col" --arg s "$src" --arg t "$ts" --arg st "$state" --argjson n "$changed" --argjson pts "${pts:-null}" \
        '. + [{project:$p,collection:$c,sourcePath:$s,lastIndexedAt:$t,points:$pts,freshness:$st,filesChangedSinceIndex:$n}]' <<<"$projects")"
    done < <(jq -r 'to_entries[] | [.key,.value.collection,.value.sourcePath,.value.lastIndexedAt] | @tsv' "$VS_REGISTRY")
  fi
  roots="$(vs_mounted_ro | jq -R . | jq -sc .)"
  jq -n --argjson r "$running" --argjson q "$qdrant" --argjson p "$projects" --arg c "$VS_CONTAINER" --argjson roots "$roots" \
    '{container:{name:$c,running:$r},qdrant:{reachable:$q},readableRoots:$roots,projects:$p}'
  exit 0
fi

echo "ai-dev vector stack"
echo "  container  : $VS_CONTAINER $($running && echo running || echo 'not running (up.sh)')"
if $qdrant; then echo "  qdrant     : $(curl -sf --max-time 5 "${QDRANT_HOST_URL}/" | jq -r '.version // "unknown"') at $QDRANT_HOST_URL"; else echo "  qdrant     : not reachable at $QDRANT_HOST_URL"; fi
echo "  readable   : $(vs_mounted_ro | paste -sd' ' - | sed 's/^$/(none)/')"
echo "  collections:"
cols="$(vs_collections)"
if [[ -z "$cols" ]]; then echo "    (none)"; else
  while IFS= read -r col; do
    count="$(curl -sf "${QDRANT_HOST_URL}/collections/${col}" 2>/dev/null | jq -r '.result.points_count // "?"')"
    printf '    %s  (%s points)%s\n' "$col" "$count" "$([[ "$col" == "${AIDEV_PREFIX}"-* ]] || echo '  (not managed by ai-dev)')"
  done <<<"$cols"
fi
echo "  aperio memory:"
if $running; then docker exec "$VS_CONTAINER" sh -c 'cd /data/aperio 2>/dev/null && for d in */; do [ -d "$d" ] && printf "    %s  %s\n" "${d%/}" "$(du -sh "$d" | cut -f1)"; done; true' | grep . || echo "    (none yet)"; else echo "    (container not running)"; fi
echo "  registry:"
if [[ -s "$VS_REGISTRY" ]] && [[ "$(jq 'length' "$VS_REGISTRY")" -gt 0 ]]; then
  jq -r 'to_entries[] | [.key,.value.collection,.value.sourcePath,.value.lastIndexedAt] | @tsv' "$VS_REGISTRY" | while IFS=$'\t' read -r p col src ts; do
    read -r state changed < <(vs_freshness "$src" "$ts")
    echo "    $p -> $col  $src  @ $ts  [$state$([[ "$state" == stale ]] && echo ", $changed changed")]"
  done
else echo "    (empty)"; fi
