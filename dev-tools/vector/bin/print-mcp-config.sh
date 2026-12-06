#!/usr/bin/env bash
# print-mcp-config.sh: print the per-project MCP server entries, for tools that cannot use the launcher.
#   usage: print-mcp-config.sh [--project <name>]     (default: the wired repository you run it in)
# Prefer mcp-register.sh (one user-level entry set for every repository, no tracked file). Do NOT paste this into a tracked file.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
VS_PROJECT=""; VS_SOURCE_PATH="-"; VS_REPO=""
while [[ $# -gt 0 ]]; do
  case "$1" in --project) VS_PROJECT="${2:?--project needs a value}"; shift 2 ;; *) vs_die "unknown option: $1" ;; esac
done
vs_resolve_project_context
jq -n --arg c "$VS_CONTAINER" --arg p "$VS_PROJECT" '
  def srv($bin): {type: "stdio", command: "docker", args: ["exec", "-i", $c, $bin, "--project", $p]};
  {servers: {qdrant: srv("mcp-qdrant"), "better-qdrant": srv("mcp-better-qdrant"), aperio: srv("mcp-aperio")}}'
