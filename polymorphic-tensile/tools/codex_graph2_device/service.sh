#!/usr/bin/env bash
# Usage: bash service.sh > service.txt  (isolated copy on idle MI300X, one short run)
set -euo pipefail
cd "$(dirname "$0")"
export PATH=/opt/rocm/bin:/usr/bin:/bin
if command -v srun >/dev/null && [[ -z "${SLURM_JOB_ID:-}" ]]; then
    echo 'Allocate a device through the scheduler first.' >&2
    exit 2
fi
[[ ! -e service && ! -e service.s ]]
hipcc --offload-arch=gfx942 -O3 -std=c++20 --genco -S service.cpp -o service.s
grep -Eq '(global|flat)_atomic_add' service.s
grep -Eq '(global|flat)_load_dword' service.s
hipcc --offload-arch=gfx942 -O3 -std=c++20 service.cpp -o service
printf 'SOURCE %s\n' "$(sha256sum service.cpp | cut -d' ' -f1)"
printf 'BINARY %s\n' "$(sha256sum service | cut -d' ' -f1)"
printf 'ASSEMBLY %s\n' "$(sha256sum service.s | cut -d' ' -f1)"
guard() {
    local users
    users=$(ls -A /sys/class/kfd/kfd/proc)
    [[ -z "$users" ]]
    rocm-smi --showuse --showmemuse --showclocks --showproductname --json | python3 -c '
import json, re, sys
stats = json.load(sys.stdin)["card0"]
if stats["Card Model"] != "0x74a9":
    raise SystemExit("Unexpected card model")
if int(stats["GPU use (%)"]) or int(stats["GPU Memory Allocated (VRAM%)"]):
    raise SystemExit("GPU busy")
print("IDLE 0x74a9 0 0", *(int(re.fullmatch(r"\((\d+)Mhz\)", stats[key+" clock speed:"]).group(1)) for key in ("sclk", "mclk")))'
}
exec 9>"$HOME/.pt-gfx942-service.lock"
flock -n 9
guard
sleep 1
export ROCR_VISIBLE_DEVICES=0
./service
sleep 1
guard
