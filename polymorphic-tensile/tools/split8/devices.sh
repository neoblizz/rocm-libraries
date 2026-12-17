#!/usr/bin/env bash
# Usage: tools/split8/devices.sh NEW_DIRECTORY GENERATOR_BUILD (CPU only)
set -euo pipefail
export HIP_VISIBLE_DEVICES=-1 ROCM_PATH=/opt/rocm PYTHONDONTWRITEBYTECODE=1
export PATH="$HOME/.local/bin:/opt/rocm/bin:/opt/rocm/llvm/bin:/usr/local/bin:/usr/bin:/bin"
root=$(git rev-parse --show-toplevel)
build=$(realpath "$2")
mkdir "$1"
cd "$1"
family=aquavanjaram/gfx942/GridBased
logic=projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full
export ROCM_VERSION=7.2.26015 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export TENSILELITE_GENERATOR_PYTHON_ROOT="$build/tensilelite-generator/python"
export TENSILELITE_GENERATOR_NATIVE_ROOT="$build/tensilelite/rocisa"
export PYTHONPATH="$root/projects/hipblaslt/tensilelite/scripts/generator-bootstrap:$TENSILELITE_GENERATOR_PYTHON_ROOT:$TENSILELITE_GENERATOR_NATIVE_ROOT"
export LD_LIBRARY_PATH="$build/tensilelite/rocisa/rocisa:$build/tensilelite/rocisa/stinkytofu:$build/origami:$build/tensilelite"
mkdir -p "library/$family"
cp "$root/$logic/$family"/aquavanjaram_Cijk_{Alik,Ailk}_Bjlk_BBS_BH_Bias_HAS_SAV_UserArgs.yaml "library/$family/"
python3 -m tensilelite create-library --architecture=gfx942 --cxx-compiler=/opt/rocm/bin/amdclang++ \
    --jobs=3 "--logic-filter=$family/*" --disable-asm-comments "$PWD/library" "$PWD/Tensile" HIP
