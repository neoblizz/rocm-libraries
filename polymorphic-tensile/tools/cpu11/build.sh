#!/usr/bin/env bash
# Usage: tools/cpu11/build.sh [empty-output-dir]. Recreate the checked WGM probe, then apply W1.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
if [[ -e /dev/dxg && ! /dev/dxg -ef /dev/null ]]; then
    exec unshare -rm bash -ec 'mount --bind /dev/null /dev/dxg; test /dev/dxg -ef /dev/null; exec "$@"' _ "$here/build.sh" "$@"
fi
export HIP_VISIBLE_DEVICES=-1 PATH=/opt/rocm/bin:/usr/local/bin:/usr/bin:/bin
data=${1:-$HOME/pt-data/codex-cpu11/w1/shadow}
build=$HOME/pt-build/gfx1201/release
mkdir -p "$data"
cd "$data"
[[ ! -e pt9events && ! -e events.cpp && ! -e staging.hpp ]]
"$here/../gfx1201_10/wgm_build.sh" "$PWD/native"
cp native/events.cpp "$here/../gfx1201_9/staging.hpp" .
patch --batch --fuzz=0 -p0 < "$here/shadow.patch"
hipcc -O2 -std=c++17 --offload-arch=gfx1201 -DROCM_USE_FLOAT16 \
    -I "$here/../../../projects/hipblaslt/library/include" -I /opt/rocm/include \
    events.cpp -L "$build/library" -lhipblaslt -ldl -lcrypto -o pt9events
sha256sum events.cpp staging.hpp pt9events
