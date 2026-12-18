#!/usr/bin/env bash
# Usage: tools/gfx1201_9/build.sh [DATA_DIR [REPLAY_PATCH]] (CPU build of the detaxis/axis harness).
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../.." && pwd)
build=$HOME/pt-build/gfx1201/release
data=${1:-$HOME/pt-data/codex-gfx1201-9}
mkdir -p "$data"
work=$(mktemp -d "$data/build.XXXXXXXX")
export PATH=/opt/rocm/bin:/usr/local/bin:/usr/bin:/bin HIP_VISIBLE_DEVICES=-1
"$root/tools/detaxis/assemble.sh" "$work/shared.cpp"
sed '/^static std::string normalize/,/^int main/{ /^int main/!d; }' "$work/shared.cpp" > "$work/base.cpp"
patch --batch --fuzz=0 -o "$work/axis.cpp" "$work/base.cpp" < "$root/tools/gfx1201_axis/local.patch"
sed -n '/^static void timeBlocks/,/^}/p' "$root/tools/detaxis/frame.cpp" > "$work/timing.inc"
sed -e "/^template<typename Bits>/e cat $work/timing.inc" "$work/axis.cpp" > "$work/combined.cpp"
patch --batch --fuzz=0 -o "$work/events.cpp" "$work/combined.cpp" < "$here/events.patch"
if [[ -n ${2:-} ]]; then
    patch --batch --fuzz=0 "$work/events.cpp" < "$2"
fi
hipcc -O2 -std=c++17 --offload-arch=gfx1201 -DROCM_USE_FLOAT16 \
    -I "$root/../projects/hipblaslt/library/include" -I /opt/rocm/include -I "$here" \
    "$work/events.cpp" -L "$build/library" -lhipblaslt -ldl -lcrypto -o "$work/pt9events"
cp "$work/events.cpp" "$work/pt9events" "$data/"
cd "$data"
sha256sum events.cpp pt9events
