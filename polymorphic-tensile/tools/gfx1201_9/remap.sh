#!/usr/bin/env bash
# Usage: tools/gfx1201_9/remap.sh NEW_DIR [--cases PANEL] [--write] (CPU only, isolated device libraries).
set -euo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd)
project=$root/../projects/hipblaslt
release=$HOME/pt-build/gfx1201/release
work=$(realpath -m "${1:?supply a fresh output directory}")
mkdir "$work"
export HIP_VISIBLE_DEVICES=-1 ROCISA_BACKEND=rocisa PYTHONDONTWRITEBYTECODE=1
export PATH="/opt/rocm/bin:/usr/local/bin:/usr/bin:/bin" ROCM_PATH=/opt/rocm
export PYTHONPATH=$root/tools:$root/tools/demand
python3 -m gfx1201_9.remap stage "$work" "${@:2}"
for version in dense repeat panel strip; do
    (
        export TENSILELITE_GENERATOR_NATIVE_ROOT=$release/tensilelite/rocisa
        source_root=$release/tensilelite-generator/python
        [[ $version != panel && $version != strip ]] || source_root=$work/$version-python
        export TENSILELITE_GENERATOR_PYTHON_ROOT=$source_root
        export PYTHONPATH="$project/tensilelite/scripts/generator-bootstrap:$source_root:$TENSILELITE_GENERATOR_NATIVE_ROOT"
        export LD_LIBRARY_PATH="$release/tensilelite/rocisa/rocisa:$release/tensilelite/rocisa/stinkytofu:$release/origami:$release/tensilelite"
        cd "$work"
        python3 -c 'import rocisa,tensilelite; print(tensilelite.__file__,rocisa._rocisa.__file__)'
        python3 -m tensilelite create-library --architecture=gfx1201 --cxx-compiler=/opt/rocm/bin/amdclang++ \
            --jobs=3 --keep-build-tmp --logic-filter='gfx1201/*/*' "$work/logic" "$work/$version" HIP
    ) > "$work/$version.log" 2>&1 || { tail -15 "$work/$version.log"; exit 1; }
    echo "built $version"
done
python3 -m gfx1201_9.remap check "$work" "${@:2}"
