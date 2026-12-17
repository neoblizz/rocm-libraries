#!/usr/bin/env bash
# Usage: bash polymorphic-tensile/tools/steer8/build_libs.sh DESTINATION GENERATOR_BUILD [JOBS]   (CPU only)
# Builds the wave-2 gfx942 GridBased device libraries for the plain Bias_HAS_SAV_UserArgs logic of
# BBS, HSS and BSS in all four layouts (12 files). HHS reuses the wave-1 GridBased library (same generator recipe:
# tools/usotail/device.sh, tools/detaxis/build.sh devices). Logic comes from this worktree (= origin/polymorphic-tensile).
set -euo pipefail
source_root=$(git rev-parse --show-toplevel)
build=$(realpath "$2")
jobs=${3:-8}
mkdir -p "$1"
cd "$1"
test ! -e Tensile && test ! -e library || exit 2
logic=projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full
family=aquavanjaram/gfx942/GridBased
mkdir -p "library/$family"
for t in BBS HSS BSS; do
  for l in Ailk_Bljk Ailk_Bjlk Alik_Bljk Alik_Bjlk; do
    cp "$source_root/$logic/$family/aquavanjaram_Cijk_${l}_${t}_BH_Bias_HAS_SAV_UserArgs.yaml" "library/$family/"
  done
done
sha256sum library/$family/*.yaml > logic.sha256
export PATH=/opt/rocm/bin:/opt/rocm/llvm/bin:/usr/local/bin:/usr/bin:/bin
export ROCM_VERSION=7.2.26015 ROCM_PATH=/opt/rocm PYTHONDONTWRITEBYTECODE=1 HIP_VISIBLE_DEVICES=-1
export TENSILELITE_GENERATOR_PYTHON_ROOT="$build/tensilelite-generator/python"
export TENSILELITE_GENERATOR_NATIVE_ROOT="$build/tensilelite/rocisa"
export PYTHONPATH="$source_root/projects/hipblaslt/tensilelite/scripts/generator-bootstrap:$TENSILELITE_GENERATOR_PYTHON_ROOT:$TENSILELITE_GENERATOR_NATIVE_ROOT"
export LD_LIBRARY_PATH="$build/tensilelite/rocisa/rocisa:$build/tensilelite/rocisa/stinkytofu:$build/origami:$build/tensilelite"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
nice -n 10 python3 -m tensilelite create-library --architecture=gfx942 --cxx-compiler=/opt/rocm/bin/amdclang++ \
    --jobs="$jobs" "--logic-filter=$family/*" --disable-asm-comments "$PWD/library" "$PWD/Tensile" HIP
(cd Tensile/library/gfx942 && sha256sum *) > device.sha256
echo BUILD-DONE
