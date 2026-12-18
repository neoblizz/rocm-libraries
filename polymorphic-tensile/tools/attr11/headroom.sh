#!/usr/bin/env bash
# Usage: bash tools/attr11/headroom.sh [COMMAND ...]  (D22/D22a, workstation only)
set -euo pipefail
df -B1G --output=avail / | tail -1 | xargs printf 'D22: %s GiB rounded up\n'
free() { df -B1 --output=avail / | tail -1; }
if (( $(free) < 50 * 1024 ** 3 )); then echo 'D22a: launch refused' >&2; exit 75; fi
if (( $# == 0 )); then exit; fi
setsid --wait "$@" <&0 &
task=$!
while kill -0 "$task" 2>/dev/null; do
    if (( $(free) < 1024 ** 3 )); then
        echo 'D22: stopping local task; recover any detached pool receipt before resuming' >&2
        kill -TERM -- "-$task" || :
        wait "$task" || :
        exit 75
    fi
    sleep 1
done
wait "$task"
