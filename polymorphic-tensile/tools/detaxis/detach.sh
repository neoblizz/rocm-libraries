#!/usr/bin/env bash
# Usage: bash tools/detaxis/detach.sh axis|column|time DRIVER stage HOST | ... run HOST N
set -euo pipefail
[[ $1 =~ ^(axis|column|time)$ && $2 =~ ^[0-9a-f]{40}$ && $3 =~ ^(stage|run)$ ]]
cd "$(dirname "$0")/../.."
mkdir -p "$HOME/pt-data/codex-detaxis/transports"
folder=$(mktemp -d "$HOME/pt-data/codex-detaxis/transports/$1-$3-XXXXXXXX")
setsid -f bash -c '
  output=$1; shift
  date -u +%FT%T.%NZ > "$output/left"
  PT_DETACHED=1 PYTHONPATH=tools:tools/demand python3 -u -B -m detaxis.acquire "$@"
  status=$?
  date -u +%FT%T.%NZ > "$output/right"
  echo "$status" > "$output/rc"
' _ "$folder" "$@" </dev/null >"$folder/log" 2>"$folder/errors"
basename "$folder"
