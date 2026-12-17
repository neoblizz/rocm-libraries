#!/usr/bin/env bash
# Usage: bash build.sh ROOT PRIOR_BUILD PRIOR_SRC (CPU, on a build node with ROCm 7.2)
set -euo pipefail
root=$(realpath "$1")
build=$(realpath "$2")
src=$(realpath "$3")
test ! -e "$root/Tensile"
cd "$root"
export PATH=/opt/rocm/bin:/opt/rocm/llvm/bin:/usr/local/bin:/usr/bin:/bin
export ROCM_VERSION=7.2.26015 ROCM_PATH=/opt/rocm PYTHONDONTWRITEBYTECODE=1
export TENSILELITE_GENERATOR_PYTHON_ROOT="$build/tensilelite-generator/python"
export TENSILELITE_GENERATOR_NATIVE_ROOT="$build/tensilelite/rocisa"
export PYTHONPATH="$src/projects/hipblaslt/tensilelite/scripts/generator-bootstrap:$TENSILELITE_GENERATOR_PYTHON_ROOT:$TENSILELITE_GENERATOR_NATIVE_ROOT"
export LD_LIBRARY_PATH="$build/tensilelite/rocisa/rocisa:$build/tensilelite/rocisa/stinkytofu:$build/origami:$build/tensilelite"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
sha256sum "$build/library/libhipblaslt.so" "$build/tensilelite/libtensilelite-host.so" \
    "$build"/tensilelite/rocisa/rocisa/_rocisa*.so | cut -d' ' -f1
python3 -m tensilelite create-library --architecture=gfx942 --cxx-compiler=/opt/rocm/bin/amdclang++ \
   --jobs=12 '--logic-filter=aquavanjaram/gfx942/Equality/*' --disable-asm-comments \
   "$root/library" "$root/Tensile" HIP
