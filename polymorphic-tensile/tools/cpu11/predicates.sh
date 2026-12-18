#!/usr/bin/env bash
# Usage: tools/cpu11/predicates.sh --write|--check. W5 CPU-only, existing release host.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
if [[ -e /dev/dxg && ! /dev/dxg -ef /dev/null ]]; then
    exec unshare -rm bash -ec 'mount --bind /dev/null /dev/dxg; test /dev/dxg -ef /dev/null; exec "$@"' _ "$here/predicates.sh" "$@"
fi
cd "$here/../.."
build=$HOME/pt-build/gfx1201/release
project=../projects/hipblaslt/tensilelite
export HIP_VISIBLE_DEVICES=-1 PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1
export PYTHONPATH=tools:tools/demand LD_LIBRARY_PATH="$build/tensilelite:/opt/rocm/lib:/opt/rocm/llvm/lib"
export PATH=/opt/rocm/bin:/usr/local/bin:/usr/bin:/bin
headroom() {
    df -B1G --output=avail /
    test "$(df -B1 --output=avail / | tail -1)" -ge 53687091200 || exit 75
}
headroom
scratch=$(mktemp -d)
trap 'rm -f "$scratch/predicates"; rmdir "$scratch"' EXIT
amdclang++ -std=gnu++20 -O1 -DNDEBUG -DMSGPACK_DEFAULT_API_VERSION=3 \
    -DHIPBLASLT_ENABLE_MXDATAGENERATOR -DORIGAMI_ENABLE_NN=0 -DORIGAMI_ENABLE_OLC=1 \
    -DORIGAMI_STATIC -DTENSILE_MSGPACK -DUSE_PROF_API=1 -D__HIP_HCC_COMPAT_MODE__=1 \
    -D__HIP_PLATFORM_AMD__=1 -I"$project/include" -I"$build/tensilelite/include" -I"$project/rocisa" \
    -I../shared/origami/include -I"$build/origami/include" -I../shared/mxdatagenerator/lib/include \
    -isystem /opt/rocm/include -x hip --offload-arch=gfx1201 --offload-host-only \
    "$here/predicates.cpp" -L"$build/tensilelite" -ltensilelite-host -L/opt/rocm/lib -lamdhip64 -o "$scratch/predicates"
headroom
python3 -B -m cpu11.predicates "$scratch/predicates" "$@"
