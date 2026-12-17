#!/usr/bin/env bash
# Usage: bash polymorphic-tensile/tools/origami_ext/exposure.sh build|run
set -euo pipefail
root=$(git rev-parse --show-toplevel)/polymorphic-tensile
tools=$root/tools/origami_ext
out=$HOME/pt-data/codex-origami-ext/exposure
plan=$root/graph/origami/exposure-plan.json
export PATH=/opt/rocm/bin:/usr/local/bin:/usr/bin:/bin
case "$1" in
  build)
    mkdir -p "$out"
    cd "$out"
    hipcc --offload-arch=gfx1201 -O3 -std=c++17 "$tools/exposure.cpp" -o exposure
    /opt/rocm/llvm/bin/llvm-objdump --offloading exposure >/dev/null
    /opt/rocm/llvm/bin/llvm-objdump -d exposure.0.hipv4-amdgcn-amd-amdhsa--gfx1201 > isa.txt
    test "$(grep -c global_load_b128 isa.txt)" = 1
    test "$(grep -c v_fmac_f32 isa.txt)" = 4
    test "$(grep -c s_wait_loadcnt isa.txt)" = 1
    ;;
  run)
    revision=$(git rev-parse HEAD)
    git diff --quiet HEAD -- "$tools" "$plan" "$root/orchestration/gpu-lock.sh" "$root/bench/gfx1201/gpu_busy_check.sh"
    git show "$revision:polymorphic-tensile/graph/origami/exposure-plan.json" | cmp - "$plan"
    python3 -B "$tools/exposure.py" --check-build
    set -C
    log=$out/slots-$(date -u +%Y%m%dT%H%M%SZ).txt
    printf '%s\n' "${log##*/}"
    "$root/orchestration/gpu-lock.sh" -w 5 bash -ceu '
      rocm-smi --showuse >&2 || test -c /dev/dxg
      command -v fuser >/dev/null
      source "$1/bench/gfx1201/gpu_busy_check.sh"
      idle() {
        if fuser -s /dev/dxg || ! gpu_busy_check 2>/dev/null; then echo busy >&2; exit 3; fi
      }
      idle
      sleep 1
      printf "start %s %s %s\n" "$(date -u +%Y-%m-%dT%H:%M:%S.%6N+00:00)" "$3" "$4"
      "$2/exposure"
      sleep 1
      idle
      printf "idle rc=0 %s %s\n" "$(date -u +%Y-%m-%dT%H:%M:%S.%6N+00:00)" "$4"
    ' exposure "$root" "$out" "$revision" "$(sha256sum "$plan" | cut -d' ' -f1)" > "$log"
    ;;
  *) exit 2 ;;
esac
