#!/usr/bin/env bash
# Usage: bash tools/underfill/device.sh DESTINATION GENERATOR_BUILD (CPU only)
set -euo pipefail
source_root=$(git rev-parse --show-toplevel)
build=$(realpath "$2")
mkdir -p "$1"
cd "$1"
test ! -e Tensile && test ! -e library || exit 2
logic=projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full
family=aquavanjaram/gfx942/Equality
file=$family/aquavanjaram_Cijk_Ailk_Bljk_HHS_BH_UserArgs.yaml
mkdir -p "library/$family"
git -C "$source_root" show "6cec8bbf141:$logic/$file" > "library/$file"
export PATH=/opt/rocm/bin:/opt/rocm/llvm/bin:/usr/local/bin:/usr/bin:/bin
export ROCM_VERSION=7.2.26015 ROCM_PATH=/opt/rocm PYTHONDONTWRITEBYTECODE=1 HIP_VISIBLE_DEVICES=-1
export TENSILELITE_GENERATOR_PYTHON_ROOT="$build/tensilelite-generator/python"
export TENSILELITE_GENERATOR_NATIVE_ROOT="$build/tensilelite/rocisa"
export PYTHONPATH="$source_root/projects/hipblaslt/tensilelite/scripts/generator-bootstrap:$TENSILELITE_GENERATOR_PYTHON_ROOT:$TENSILELITE_GENERATOR_NATIVE_ROOT"
export LD_LIBRARY_PATH="$build/tensilelite/rocisa/rocisa:$build/tensilelite/rocisa/stinkytofu:$build/origami:$build/tensilelite"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 ROCISA_BACKEND=rocisa
python3 -m tensilelite create-library --architecture=gfx942 --cxx-compiler=/opt/rocm/bin/amdclang++ \
    --jobs=3 "--logic-filter=$family/*" --disable-asm-comments "$PWD/library" "$PWD/Tensile" HIP
