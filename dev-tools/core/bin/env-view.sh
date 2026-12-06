#!/usr/bin/env bash
# env-view.sh: safe view of a .env file for agents and humans.
#   usage: env-view.sh [file]        default: <repo root>/.env
# Prints, per line: KEY = value for non-secret keys; KEY = <set, masked> or <empty> for secret-looking ones.
# A key is secret-looking when its NAME contains TOKEN, SECRET, PASSWORD, PASS, KEY, CREDENTIAL, PRIVATE, AUTH,
# COOKIE or SALT, OR its VALUE looks like a credential (GitHub token, AWS key id, JWT, PEM header, 32+ chars of base64/hex).
# Comments and blank lines are skipped. Only files named .env, .env.* or *.env are accepted.
set -euo pipefail
file="${1:-}"
if [[ -z "$file" ]]; then
  root="$(git rev-parse --show-toplevel 2>/dev/null)" || { echo "[env-view] not in a git repo; pass a file" >&2; exit 1; }
  file="$root/.env"
fi
base="$(basename "$file")"
case "$base" in .env|.env.*|*.env) ;; *) echo "[env-view] refusing '$base': only .env, .env.* and *.env files" >&2; exit 2 ;; esac
[[ -f "$file" ]] || { echo "[env-view] no such file: $file" >&2; exit 1; }

secret_name='(TOKEN|SECRET|PASSWORD|PASS|KEY|CREDENTIAL|PRIVATE|AUTH|COOKIE|SALT)'
secret_value='(gh[opsu]_[A-Za-z0-9]{10,}|github_pat_|AKIA[0-9A-Z]{8,}|ASIA[0-9A-Z]{8,}|eyJ[A-Za-z0-9_-]{8,}\.|-----BEGIN|^[A-Za-z0-9+/=_-]{32,}$)'
printf '%s\n' "# $file (secret-looking values masked)"
while IFS= read -r line || [[ -n "$line" ]]; do
  [[ "$line" =~ ^[[:space:]]*(#|$) ]] && continue
  [[ "$line" == *=* ]] || { echo "(line without '=' skipped)"; continue; }
  k="${line%%=*}"; v="${line#*=}"; k="${k#export }"; k="${k//[[:space:]]/}"
  v="${v%\"}"; v="${v#\"}"; v="${v%\'}"; v="${v#\'}"
  if [[ -z "$v" ]]; then echo "$k = <empty>"
  elif [[ "${k^^}" =~ $secret_name || "$v" =~ $secret_value ]]; then echo "$k = <set, masked>"
  else echo "$k = $v"; fi
done < "$file"
