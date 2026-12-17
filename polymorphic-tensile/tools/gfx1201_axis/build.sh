#!/usr/bin/env bash
# Usage: tools/gfx1201_axis/build.sh (CPU only, from polymorphic-tensile)
set -euo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd)
build=$HOME/pt-build/gfx1201/release
data=$HOME/pt-data/codex-gfx1201-axis
mkdir -p "$data"
work=$(mktemp -d "$data/build.XXXXXXXX")
export PATH=/opt/rocm/bin:/usr/local/bin:/usr/bin:/bin
"$root/tools/detaxis/assemble.sh" "$work/shared.cpp"
sed '/^static std::string normalize/,/^int main/{ /^int main/!d; }' "$work/shared.cpp" > "$work/base.cpp"
patch --batch --fuzz=0 -o "$work/axis.cpp" "$work/base.cpp" < "$root/tools/gfx1201_axis/local.patch"
hipcc -O2 -std=c++17 --offload-arch=gfx1201 -DROCM_USE_FLOAT16 \
    -I "$root/../projects/hipblaslt/library/include" -I /opt/rocm/include \
    "$work/axis.cpp" -L "$build/library" -lhipblaslt -ldl -lcrypto -o "$work/axis"
cp "$work/axis.cpp" "$work/axis" "$data/"
cd "$data"
sha256sum axis.cpp axis
