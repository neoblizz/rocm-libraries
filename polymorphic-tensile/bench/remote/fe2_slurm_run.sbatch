#!/usr/bin/env bash
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
# Usage: sbatch [-p PARTITION] fe2_slurm_run.sbatch <ROOT> <ARCH> <CELLS_FILE> <OUT_DIR> [fe2_run.py args...]
# One GPU, exclusive to this job, for the guarded short checks (fe2_run.py).
#SBATCH -J fe2-run
#SBATCH -N 1
#SBATCH -c 16
#SBATCH --gres=gpu:1
#SBATCH -t 02:00:00
#SBATCH -o fe2-run-%j.log
set -euo pipefail
ROOT=$1; ARCH=$2; CELLS=$3; OUT=$4; shift 4
echo "node GPU visible: ROCR=${ROCR_VISIBLE_DEVICES:-} HIP=${HIP_VISIBLE_DEVICES:-}"
/opt/rocm/bin/rocm-smi --showuse --showpids 2>/dev/null | head -40 || true
# The build host's ROCm minor version can differ from the node's: its RUNPATH
# entry for libomp may not exist here, so name the node's LLVM lib dirs. An
# inherited LD_LIBRARY_PATH (e.g. /opt/rocm/lib) would win over RUNPATH and load
# the SYSTEM hipBLASLt, so the scoped build's own dirs go first.
B=$ROOT/build-$ARCH
export LD_LIBRARY_PATH=$B/library:$B/tensilelite:/opt/rocm/lib/llvm/lib:/opt/rocm/llvm/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}
ldd "$B/clients/hipblaslt-bench" | grep -E "hipblaslt|tensilelite|omp|not found"
if ldd "$B/clients/hipblaslt-bench" | grep -q "not found"; then
  echo "missing shared libraries on this node"; exit 3
fi
ldd "$B/clients/hipblaslt-bench" | grep -q "$B/library/libhipblaslt" || { echo "not the scoped hipBLASLt"; exit 3; }
python3 "$ROOT/fe2_run.py" --bench "$ROOT/build-$ARCH/clients/hipblaslt-bench" \
  --cells "$CELLS" --out-dir "$OUT" "$@"
