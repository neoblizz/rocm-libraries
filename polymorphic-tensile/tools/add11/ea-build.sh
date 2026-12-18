#!/usr/bin/env bash
# Usage: bash tools/add11/ea-build.sh prepare NEW_DIR | ptpool.sh nogpu bash ea-build.sh build
set -euo pipefail
case "$1" in
prepare)
    here=$(cd "$(dirname "$0")" && pwd)
    bash "$here/../eval10/build.sh" "$2"
    git show eb6dd5f09ef1ef92f92b3bc212d7a718612eb33a:polymorphic-tensile/tools/cover11/scalar.patch |
        patch --batch --fuzz=0 -p1 -d "$2"
    test "$(sha256sum "$2/probe.cpp" | cut -c1-64)" = 252c49c648896b9530ba445ba3e5823ece42d4c3778dbb41008cbba1b049999a
    patch --batch --fuzz=0 -p1 -d "$2" < "$here/probe.patch"
    cp "$here/ea-build.sh" "$2/" ;;
build)
    [[ ${HIP_VISIBLE_DEVICES:?} == -1 ]]
    bash build.sh build probe >&2
    ln -s "$HOME/pt-data/codex-cover11/abi1/inputs" inputs
    ln -s ../counter-v1/control control
    test -x control && test -d inputs
    sha256sum probe.cpp probe control /opt/rocm/{bin/rocprofv3,lib/librocprofiler-sdk.so,lib/libamdhip64.so,share/rocprofiler-sdk/counter_defs.yaml} ;;
*) exit 2 ;;
esac
