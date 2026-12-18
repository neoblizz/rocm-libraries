#!/usr/bin/env bash
# Usage: PT_SESSION=NAME .claude/hooks/on-stop.sh < stop-event.json
set -uo pipefail
SECONDS=0
cd "$(dirname "$(realpath "$0")")/../.." || exit 2
session=${PT_SESSION:-}
if [[ -z $session ]]; then
  session=$(python3 -I -c 'import json,sys; print(json.load(sys.stdin)["session_id"])' 2>/dev/null) || session=''
fi
[[ $session =~ ^[a-zA-Z0-9][a-zA-Z0-9._-]{0,127}$ ]] || { echo 'Invalid Stop session' >&2; exit 2; }
state="sessions/$session/.stop-hook"
mkdir -p "$state" || exit 2
exec 9>"$state/lock" || exit 2
flock -n 9 || exit 0

failure=''
if ! timeout -k 1 12 python3 -I .claude/hooks/guard.py scan >/dev/null 2>&1; then
  failure='private text or incomplete scan; run guard.py scan'
# A private PID namespace also reaps nested timeouts and pytest on deadline.
elif (( SECONDS >= 114 )) || ! PT_STOP_SMOKE=1 timeout -k 2 "$((115-SECONDS))" unshare -rm --pid --fork --kill-child sh -c \
  'mount --bind /dev/null /dev/dxg && exec orchestration/bin/ptgate smoke' >/dev/null 2>&1; then
  failure='masked ptgate smoke failed or timed out; see /verify'
fi

if [[ -z $failure ]]; then
  rm -f "$state/count"
  exit 0
fi
count=0
if [[ -f $state/count ]]; then read -r count < "$state/count" || count=0; fi
[[ $count =~ ^[0-3]$ ]] || count=0
if (( count >= 3 )); then
  printf '%s allowed after three blocks: %s\n' "$(date -Is)" "$failure" >> "$state/allowed.log"
  exit 0
fi
echo $((count+1)) > "$state/count"
echo "Stop blocked ($((count+1))/3): $failure" >&2
exit 2
