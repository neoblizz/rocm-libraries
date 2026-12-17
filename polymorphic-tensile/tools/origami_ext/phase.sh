#!/usr/bin/env bash
# Usage: bash polymorphic-tensile/tools/origami_ext/phase.sh build|run [phase|strided]
set -euo pipefail
root=$(git rev-parse --show-toplevel)/polymorphic-tensile
probe=${2:-phase}
[[ "$probe" == phase || "$probe" == strided ]]
src=$root/tools/origami_ext/$probe.cpp
out=$HOME/pt-data/codex-origami-ext/$probe
export PATH=/opt/rocm/bin:/usr/local/bin:/usr/bin:/bin
case "$1" in
  build)
    mkdir -p "$out"
    hipcc --offload-arch=gfx1201 -O3 -std=c++17 "$src" -o "$out/phase"
    /opt/rocm/llvm/bin/llvm-objdump --offloading "$out/phase" >/dev/null
    /opt/rocm/llvm/bin/llvm-objdump -d "$out/phase.0.hipv4-amdgcn-amd-amdhsa--gfx1201" > "$out/isa.txt"
    grep -q 'global_load\|buffer_load\|flat_load' "$out/isa.txt"
    sha256sum "$src" "$out/phase" "$out/isa.txt" > "$out/match"
    ;;
  run)
    sha256sum --check --status "$out/match"
    set -C
    "$root/orchestration/gpu-lock.sh" -w 5 bash -ceu '
      rocm-smi --showuse >&2 || test -c /dev/dxg
      command -v fuser >/dev/null
      source "$1/bench/gfx1201/gpu_busy_check.sh"
      if fuser -s /dev/dxg || ! gpu_busy_check 2>/dev/null; then echo busy >&2; exit 3; fi
      sleep 1
      "$2/phase"
      sleep 1
      if fuser -s /dev/dxg || ! gpu_busy_check 2>/dev/null; then echo busy >&2; exit 3; fi
      echo idle
    ' phase "$root" "$out" > "$out/slots.txt"
    ;;
  *) exit 2 ;;
esac
