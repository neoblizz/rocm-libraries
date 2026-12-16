#!/usr/bin/env bash
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
# Usage: fe2_build.sh <ROOT> <gfx942|gfx950> <PTFE_SUBDIR> [JOBS]
# Scoped hipBLASLt build for feature-enable phase 2 (notes/feature-enable.md section 11).
# ROOT holds src/ (a copy of the worktree minus shipped logic) and gets build-<arch>/.
# The device library contains ONLY the logic YAMLs under
#   src/projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/<PTFE_SUBDIR>/
# (incumbents + their Stream-K edits, emitted by tools/feature_enable_p2.py mklogic).
# CPU only: cross-compiles code objects, needs no GPU. Run on a compute node, not a login node.
set -euo pipefail
ROOT=$1; ARCH=$2; SUB=$3; JOBS=${4:-32}
SRC=$ROOT/src/projects/hipblaslt; BLD=$ROOT/build-$ARCH
export PATH=$HOME/.local/bin:/opt/rocm/bin:/opt/rocm/llvm/bin:/usr/local/bin:/usr/bin:/bin
BLAS=$(ls /usr/lib/x86_64-linux-gnu/libblas.so 2>/dev/null || ls /usr/lib/x86_64-linux-gnu/blas/libblas.so.3)
LAPACK=$(ls /usr/lib/x86_64-linux-gnu/liblapack.so 2>/dev/null || ls /usr/lib/x86_64-linux-gnu/lapack/liblapack.so.3)
cmake -B "$BLD" -S "$SRC" -G Ninja \
  -DGPU_TARGETS=$ARCH -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DMSGPACK_USE_BOOST=OFF \
  -DTENSILELITE_BUILD_PARALLEL_LEVEL=$JOBS -DHIPBLASLT_ENABLE_YAML=OFF \
  "-DTENSILELITE_LOGIC_FILTER=$SUB/*" -DTENSILELITE_ENABLE_ASM_COMMENTS=OFF \
  -DHIPBLASLT_ENABLE_BLIS=OFF -DHIPBLASLT_ENABLE_A2A_SDMA_CLIENTS=OFF \
  -DHIPBLASLT_ENABLE_ROCROLLER=OFF -DHIPBLASLT_ENABLE_MARKER=OFF -DHIPBLASLT_BUILD_TESTING=OFF -DHIPBLASLT_ENABLE_SAMPLES=OFF \
  "-DCMAKE_PREFIX_PATH=/opt/rocm" -DROCM_PATH=/opt/rocm \
  -DCMAKE_INSTALL_PREFIX=$ROOT/install-$ARCH -DCMAKE_INSTALL_LIBDIR=lib \
  -DCMAKE_CXX_COMPILER=/opt/rocm/bin/amdclang++ -DCMAKE_C_COMPILER=/opt/rocm/bin/amdclang \
  -DCMAKE_Fortran_COMPILER=/opt/rocm/llvm/bin/flang \
  -DBLAS_LIBRARIES=$BLAS "-DLAPACK_LIBRARIES=$LAPACK;$BLAS"
cmake --build "$BLD" --parallel "$JOBS"
echo "BUILD-OK $(date -Is)"
