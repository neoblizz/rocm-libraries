#!/usr/bin/env bash
# ptpool: GPU pool helpers. One exclusive flock per GPU, each command pinned with HIP_VISIBLE_DEVICES.
# Host-agnostic: tracked files never name hosts; the pool host comes from PT_POOL_HOST (see untracked ~/pt-local/compute.md).
# Usage (on the GPU host):
#   ptpool.sh status                  GPU use, KFD processes, power caps, clocks, idle/locked GPUs
#   ptpool.sh gpus                    idle GPU ids (0% use and no KFD process)
#   ptpool.sh run GPUS CMD...         run CMD on one free GPU from GPUS (comma list or "auto"), waiting if all busy
#   ptpool.sh nogpu CMD...            compile-only work with no GPU visible
#   ptpool.sh meta                    one-line JSON: power caps, sclk/mclk, SKU (record in run metadata)
# From the orchestrator host:
#   ptpool.sh launch NAME GPU SCRIPT...   detached (setsid) worker on GPU of PT_POOL_HOST; log ~/pt-pool/NAME.log
set -uo pipefail
LOCKDIR="${PT_POOL_LOCKDIR:-$HOME/pt-locks/pool}"; mkdir -p "$LOCKDIR" "$HOME/pt-pool"
export PATH="/opt/rocm/bin:$PATH"
SMI=$(command -v rocm-smi || echo /opt/rocm/bin/rocm-smi)
idle_gpus() {
  local busy; busy=$("$SMI" --showpids 2>/dev/null | grep -oE 'GPU[: ]+[0-9]+' | grep -oE '[0-9]+$' | sort -u | tr '\n' ' ')
  "$SMI" --showuse 2>/dev/null | grep 'GPU use' | sed -E 's/.*GPU\[([0-9]+)\].*: ([0-9]+).*/\1 \2/' | while read -r g u; do
    [ "$u" = 0 ] || continue; case " $busy " in *" $g "*) continue;; esac; echo "$g"
  done
}
cmd="${1:-}"; shift || true
case "$cmd" in
  status)
    "$SMI" --showuse 2>/dev/null | grep 'GPU use'
    "$SMI" --showpids 2>/dev/null | tail -6
    "$SMI" --showmaxpower 2>/dev/null | grep 'Max Graphics'
    echo "idle: $(idle_gpus | tr '\n' ' ')"
    for f in "$LOCKDIR"/gpu*.lock; do [ -e "$f" ] || continue; flock -n "$f" true || echo "locked: $(basename "$f")"; done ;;
  gpus) idle_gpus ;;
  meta)
    caps=$("$SMI" --showmaxpower 2>/dev/null | grep 'Max Graphics' | grep -oE '[0-9]+\.[0-9]+' | tr '\n' ',' | sed 's/,$//')
    sku=$("$SMI" --showproductname 2>/dev/null | grep -m1 'Card SKU' | sed -E 's/.*Card SKU:\s*//')
    clk=$("$SMI" -c 2>/dev/null | grep -E 'sclk clock level|mclk clock level' | sed -E 's/^ *//' | tr '\n' ';' | tr '"' "'")
    printf '{"power_cap_w":[%s],"sku":"%s","clocks":"%s","time":"%s"}\n' "$caps" "$sku" "$clk" "$(date -Is)" ;;
  nogpu) HIP_VISIBLE_DEVICES=-1 "$@"; exit $? ;;
  run)
    gpus="$1"; shift
    [ "$gpus" = auto ] && gpus=$(idle_gpus | tr '\n' ',')
    for g in $(echo "$gpus" | tr ',' ' '); do
      exec 9>"$LOCKDIR/gpu$g.lock"
      if flock -n 9; then PT_GPU=$g HIP_VISIBLE_DEVICES=$g "$@"; exit $?; fi
    done
    g=$(echo "$gpus" | tr ',' ' ' | awk '{print $1}')
    exec 9>"$LOCKDIR/gpu$g.lock"; flock 9
    PT_GPU=$g HIP_VISIBLE_DEVICES=$g "$@"; exit $? ;;
  launch)
    : "${PT_POOL_HOST:?set PT_POOL_HOST}"; name="$1"; g="$2"; shift 2
    ssh -o BatchMode=yes "$PT_POOL_HOST" "mkdir -p ~/pt-pool; setsid -f bash -c 'echo start \$(date -Is) > ~/pt-pool/$name.log; bash ~/pt-pool/ptpool.sh run $g $(printf '%q ' "$@") >> ~/pt-pool/$name.log 2>&1; echo exit \\\$? \$(date -Is) >> ~/pt-pool/$name.log' < /dev/null > /dev/null 2>&1; echo launched $name on gpu $g" ;;
  *) sed -n 2,12p "$0"; exit 2 ;;
esac
