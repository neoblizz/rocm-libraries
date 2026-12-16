#!/usr/bin/env bash
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
# Usage: sbatch [-p PARTITION] fe3_slurm.sbatch <ROOT> <ARCH> <SCRIPT.py> [script args...]
# One GPU, exclusive to this job: runs ROOT/SCRIPT.py --bench ROOT/build-ARCH/clients/hipblaslt-bench
# [args] against the scoped build (fe3_devtime.py, fe3_xcc.py; feature-enable phase 3).
#SBATCH -J fe3-prof
#SBATCH -N 1
#SBATCH -c 16
#SBATCH --gres=gpu:1
#SBATCH -t 01:30:00
#SBATCH -o fe3-prof-%j.log
set -euo pipefail
ROOT=$1; ARCH=$2; SCRIPT=$3; shift 3
echo "node GPU visible: ROCR=${ROCR_VISIBLE_DEVICES:-} HIP=${HIP_VISIBLE_DEVICES:-}"
/opt/rocm/bin/rocm-smi --showuse 2>/dev/null | grep "GPU use" || true
B=$ROOT/build-$ARCH
export LD_LIBRARY_PATH=$B/library:$B/tensilelite:/opt/rocm/lib/llvm/lib:/opt/rocm/llvm/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}
if ldd "$B/clients/hipblaslt-bench" | grep -q "not found"; then
  echo "missing shared libraries on this node"; exit 3
fi
ldd "$B/clients/hipblaslt-bench" | grep -q "$B/library/libhipblaslt" || { echo "not the scoped hipBLASLt"; exit 3; }
python3 "$ROOT/$SCRIPT" --bench "$B/clients/hipblaslt-bench" "$@"
