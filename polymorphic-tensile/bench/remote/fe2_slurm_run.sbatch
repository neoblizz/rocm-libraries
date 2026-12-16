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
# entry for libomp may not exist here, so name the node's LLVM lib dirs.
export LD_LIBRARY_PATH=/opt/rocm/lib/llvm/lib:/opt/rocm/llvm/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}
if ldd "$ROOT/build-$ARCH/clients/hipblaslt-bench" | grep "not found"; then
  echo "missing shared libraries on this node"; exit 3
fi
python3 "$ROOT/fe2_run.py" --bench "$ROOT/build-$ARCH/clients/hipblaslt-bench" \
  --cells "$CELLS" --out-dir "$OUT" "$@"
