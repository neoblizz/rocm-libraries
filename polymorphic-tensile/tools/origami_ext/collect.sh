#!/usr/bin/env bash
# Usage: bash gpu-lock.sh -w 5 bash collect.sh gfx942|gfx950 BUILD_DIR NEW_OUTPUT
set -euo pipefail
arch=$1
build=$(realpath "$2")
out=$3
export PATH=/opt/rocm/bin:/usr/bin:/bin
export LD_LIBRARY_PATH="$build/library:$build/tensilelite:/opt/rocm/lib/llvm/lib:/opt/rocm/llvm/lib:/opt/rocm/lib"
export OMP_NUM_THREADS=8 OPENBLAS_NUM_THREADS=8
[[ ! -e "$out" ]]
case "$arch" in
    gfx942)
        ! command -v srun >/dev/null || exit 2
        exec 9>"$HOME/.pt-gfx942-service.lock"
        flock -n 9
        gpu=0
        export ROCR_VISIBLE_DEVICES=0
        unset HIP_VISIBLE_DEVICES
        ;;
    gfx950)
        [[ -n "${SLURM_JOB_ID:-}" && "${SLURM_JOB_GPUS:-}" =~ ^[0-9]+$ ]]
        gpu=$SLURM_JOB_GPUS
        [[ -n "${ROCR_VISIBLE_DEVICES:-}${HIP_VISIBLE_DEVICES:-}" ]] || export ROCR_VISIBLE_DEVICES=$gpu
        ;;
    *) exit 2 ;;
esac
bench=$build/clients/hipblaslt-bench
ldd "$bench" > "$out.ldd"
! grep -q 'not found' "$out.ldd" || exit 3
grep -Fq "$build/library/libhipblaslt" "$out.ldd" || exit 3
guard() {
    rocm-smi --showuse --showpids > "$out.$1-usage" 2>&1
    rocm-smi --showuse --showmemuse --showclocks --showproductname --json > "$out.$1-card"
    python3 - "$arch" "$gpu" "$out.$1-card" <<'PY'
import json, sys
from pathlib import Path
arch, gpu, path = sys.argv[1:]
stats = json.loads(Path(path).read_text())
if arch == 'gfx950' and len(stats) != 1:
    raise SystemExit('expected exactly one Slurm-visible card')
card = next(iter(stats.values())) if arch == 'gfx950' else stats['card' + gpu]
if int(card['GPU use (%)']) or int(card['GPU Memory Allocated (VRAM%)']):
    raise SystemExit('GPU busy')
proc = Path('/sys/class/kfd/kfd/proc')
if arch == 'gfx942' and (any(proc.iterdir()) or card['Card Model'] != '0x74a9'):
    raise SystemExit('other KFD users or unexpected MI300X')
if arch == 'gfx950':
    if card['Card Model'] != '0x75a3':
        raise SystemExit('unexpected MI355X')
    nodes = Path('/sys/class/kfd/kfd/topology/nodes')
    identifiers = [entry.read_text().strip() for entry in sorted(nodes.glob('*/gpu_id'), key=lambda path: int(path.parent.name))
                   if entry.read_text().strip() != '0']
    device = identifiers[0 if len(identifiers) == 1 else int(gpu)]
    if any(int(entry.read_text()) for entry in proc.glob('*/vram_' + device)):
        raise SystemExit('allocated GPU has live VRAM users')
print('idle', arch, card.get('sclk clock speed:'), card.get('mclk clock speed:'))
PY
}
guard before
head -1 /opt/rocm/.info/version > "$out.runtime"
rocm-smi --showdriverversion --json > "$out.driver"
sleep 1
python3 -B acquire.py "$arch" "$out" --bench "$bench"
sleep 1
guard after
python3 -B acquire.py "$arch" "$out" --offline > "$out.replay"
echo complete
