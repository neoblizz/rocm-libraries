#!/usr/bin/env bash
# Usage: ptpool.sh run GPUS CMD... | launch NAME GPUS CMD... | nogpu CMD... | status | gpus | sample | meta
# GPUS is auto or a comma list of physical indices on the eight-device pool.
set -euo pipefail
LOCKDIR="$HOME/pt-locks/pool"
export PATH="$PATH:/opt/rocm/bin"

probe() {
  python3 - "$1" <<'PY'
import datetime
import json
import re
import subprocess
import sys


def smi(option):
    return subprocess.check_output(['rocm-smi', option], text=True, timeout=15)


def readings(option, pattern):
    pairs = re.findall(r'GPU\[(\d+)\]\s*:\s*' + pattern, smi(option))
    if not pairs or len(dict(pairs)) != len(pairs):
        sys.exit('missing or duplicate device reading: ' + option)
    return dict(pairs)


if sys.argv[1] == 'meta':
    caps = readings('--showmaxpower', r'Max Graphics Package Power \(W\):\s*([0-9.]+)')
    skus = readings('--showproductname', r'Card SKU:\s*([^\s]+)')
    clocks = smi('-c')
    devices = sorted(caps, key=int)
    if devices != [str(index) for index in range(len(caps))] or skus.keys() != caps.keys():
        sys.exit('inconsistent device metadata')
    levels = []
    for gpu in devices:
        for clock in ('sclk', 'mclk'):
            match = re.search(rf'GPU\[{gpu}\]\s*:\s*{clock} clock level: [^\n]*?\([0-9.]+MHz\)', clocks, re.I)
            if not match:
                sys.exit('missing clock: ' + clock)
            levels.append(' '.join(match.group().split()))
    print(json.dumps(dict(power_cap_w=[float(caps[gpu]) for gpu in devices], sku=skus['0'],
                          skus=[skus[gpu] for gpu in devices], clocks=';'.join(levels),
                          time=datetime.datetime.now().astimezone().isoformat())))
else:
    use = readings('--showuse', r'GPU use \(%\):\s*(\d+)')
    if use.keys() != set('01234567'):
        sys.exit('expected usage readings for all eight pool devices')
    pids = smi('--showpidgpus')
    busy = set()
    if 'No KFD PIDs currently running' not in pids:
        groups = re.findall(r'PID \d+ is using (\d+) DRM device\(s\):\s*([0-9 \t]+)', pids)
        if not groups or len(groups) != pids.count('DRM device(s)') or 'Unable' in pids:
            sys.exit('unknown KFD ownership')
        for count, indices in groups:
            if len(indices.split()) != int(count):
                sys.exit('incomplete KFD ownership')
            busy.update(indices.split())
    for gpu, load in use.items():
        if load == '0' and gpu not in busy and gpu in list('01234567'):
            print(gpu)
PY
}

idle_gpus() {
  local available gpu
  available=$(probe idle) || return 1
  for gpu in $available; do
    if flock -n "$LOCKDIR/gpu$gpu.lock" true; then echo "$gpu"; fi
  done
}

valid() { [[ $1 == auto || $1 =~ ^[0-7](,[0-7])*$ ]]; }
command=${1:-}; shift || true
case "$command" in
  status|gpus)
    mkdir -p "$LOCKDIR"
    idle=$(idle_gpus)
    if [[ $command == gpus ]]; then
      if [[ -n $idle ]]; then echo "$idle"; fi
      exit 0
    fi
    rocm-smi --showuse | grep 'GPU use'
    rocm-smi --showpids | tail -6
    probe meta
    echo "idle: ${idle//$'\n'/ }"
    count=$(grep -c '^[0-7]$' <<<"$idle" || true)
    printf 'idle snapshot: %d.%d%% (%d/8 available)\n' "$((count*100/8))" "$((count*1000/8%10))" "$count"
    for file in "$LOCKDIR"/gpu*.lock; do
      [[ -e $file ]] || continue
      flock -n "$file" true || echo "locked: ${file##*/}"
    done ;;
  meta) probe meta ;;
  sample) probe idle ;;
  nogpu)
    (( $# )) || exit 2
    unset PT_GPU ROCR_VISIBLE_DEVICES CUDA_VISIBLE_DEVICES GPU_DEVICE_ORDINAL
    export HIP_VISIBLE_DEVICES=-1
    exec "$@" ;;
  run)
    (( $# >= 2 )) && valid "$1" || exit 2
    mkdir -p "$LOCKDIR"
    selection=$1; shift
    unset ROCR_VISIBLE_DEVICES CUDA_VISIBLE_DEVICES GPU_DEVICE_ORDINAL
    while true; do
      if [[ $selection == auto ]]; then candidates=$(probe idle); else candidates=${selection//,/ }; fi
      for gpu in $candidates; do
        exec 9>"$LOCKDIR/gpu$gpu.lock"
        if flock -n -E 75 9; then
          export PT_GPU=$gpu HIP_VISIBLE_DEVICES=$gpu
          "$@"; exit $?
        else
          result=$?; [[ $result == 75 ]] || exit "$result"
        fi
      done
      sleep 1
    done ;;
  launch)
    : "${PT_POOL_HOST:?set PT_POOL_HOST}"
    (( $# >= 3 )) && [[ $1 =~ ^[a-zA-Z0-9_-]+$ ]] && valid "$2" || exit 2
    {
      printf 'set -- '; printf '%q ' "$@"; printf '\n'
      cat <<'REMOTE'
set -eu
name=$1; shift
cd "$HOME/pt-pool"
test -r ptpool.sh
setsid -f bash -c '
  echo start "$(date -Is)"
  bash "$HOME/pt-pool/ptpool.sh" run "$@"
  result=$?
  echo exit "$result" "$(date -Is)"
  exit "$result"
' worker "$@" </dev/null >"$name.log" 2>&1
echo "launched $name on gpu $1"
REMOTE
    } | ssh -o BatchMode=yes -- "$PT_POOL_HOST" bash -s ;;
  *) sed -n '2,3p' "$0"; exit 2 ;;
esac
