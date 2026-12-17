#!/usr/bin/env bash
# Usage: tools/perfwave9/queue.sh GENERATOR_BUILD NEW_DIR [JOBS] [--trial]
set -euo pipefail
build=$(realpath "$1")
destination=$(realpath -m "$2")
jobs=${3:-6}
source_root=$(git rev-parse --show-toplevel)
tools=$source_root/polymorphic-tensile/tools
export PATH=/opt/rocm/bin:/opt/rocm/llvm/bin:/usr/local/bin:/usr/bin:/bin
export ROCM_VERSION=7.2.26015 ROCM_PATH=/opt/rocm PYTHONDONTWRITEBYTECODE=1 HIP_VISIBLE_DEVICES=-1
export TENSILELITE_GENERATOR_PYTHON_ROOT="$build/tensilelite-generator/python"
export TENSILELITE_GENERATOR_NATIVE_ROOT="$build/tensilelite/rocisa"
export LD_LIBRARY_PATH="$build/tensilelite/rocisa/rocisa:$build/tensilelite/rocisa/stinkytofu:$build/origami:$build/tensilelite"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export PYTHONPATH="$tools:$TENSILELITE_GENERATOR_NATIVE_ROOT"
nice -n 10 python3 -B -m perfwave9.queue "$destination" "$jobs" "${@:4}"
cd "$destination"
export PYTHONPATH="$source_root/projects/hipblaslt/tensilelite/scripts/generator-bootstrap:$TENSILELITE_GENERATOR_PYTHON_ROOT:$TENSILELITE_GENERATOR_NATIVE_ROOT"
nice -n 10 python3 -m tensilelite create-library --architecture=gfx942 --cxx-compiler=/opt/rocm/bin/amdclang++ \
    --jobs="$jobs" '--logic-filter=aquavanjaram/gfx942/GridBased/*' --disable-asm-comments "$PWD/library" "$PWD/Tensile" HIP
(cd Tensile/library/gfx942 && sha256sum *) > device.sha256
