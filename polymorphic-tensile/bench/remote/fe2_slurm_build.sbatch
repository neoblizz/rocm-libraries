#!/usr/bin/env bash
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
# Usage: sbatch [-p PARTITION] fe2_slurm_build.sbatch <ROOT> <ARCH> <PTFE_SUBDIR>
# CPU-only scoped build (fe2_build.sh) inside a Slurm allocation; no GPU requested.
#SBATCH -J fe2-build
#SBATCH -N 1
#SBATCH -c 32
#SBATCH -t 01:30:00
#SBATCH -o fe2-build-%j.log
set -euo pipefail
command -v ninja >/dev/null || pip3 install --user -q ninja
"$1/fe2_build.sh" "$1" "$2" "$3" 32
