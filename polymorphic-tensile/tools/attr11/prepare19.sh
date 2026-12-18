#!/usr/bin/env bash
# Usage: PT_POOL_HOST=... bash tools/attr11/prepare19.sh [peers|local|build]
set -euo pipefail
if [[ ${ATTR11_WATCHED:-} != yes ]]; then
    export ATTR11_WATCHED=yes
    exec bash tools/attr11/headroom.sh bash "$0" "$@"
fi
root=$HOME/pt-data/codex-attr11/t19
if [[ ! -e $root ]]; then ln -s "$(mktemp -d /dev/shm/pt-attr11-19-XXXXXX)" "$root"; fi
data=$root/v1
mkdir -p "$data/peer" "$root/runs"
extract() {
    local revision=$1
    shift
    git -C .. archive "$revision:polymorphic-tensile/tools" "$@" | tar -x -C "$data/peer"
}
extract 068b9378bfcca3bc74a5a42a818a71aad8e4965e add11/{reader,attribution,capture,p4_run,p4_score}.py add11/probe.patch
extract 430f4fb55be93945c3840883de8db7c419ed0c2c xcov11/{wire,inventory,releases,census,capacity,swizzle}.py xcov11/{float,swizzle}.patch
extract 08f1a4d15bf164f8493f4dc737b18310fd0026a5 tcov11/{wire,census,releases}.py
if [[ ${1:-} == peers ]]; then exit; fi
if [[ ${1:-} != build ]]; then
    for abi in abi3f abi2g abi3s abi1; do
        dest=$data/$abi
        case $abi in
            abi3f) bash tools/eval10/build.sh "$dest" >/dev/null; step=float ;;
            abi3s) bash tools/cover11/prepare.sh "$dest" abi2v >/dev/null; step=swizzle ;;
            *) bash tools/cover11/prepare.sh "$dest" "$abi" >/dev/null; step= ;;
        esac
        if [[ $step ]]; then patch -s --batch --fuzz=0 -p1 -d "$dest" < "$data/peer/xcov11/$step.patch"; fi
        sha256sum "$dest/probe.cpp" | cut -c1-64 > "$dest/original.sha256"
        patch -s --batch --fuzz=0 -p1 -d "$dest" < "$data/peer/add11/probe.patch"
        echo "$abi $(cut -c1-12 "$dest/original.sha256")"
    done
fi
if [[ ${1:-} == local ]]; then exit; fi
: "${PT_POOL_HOST:?set primary pool privately}"
remote=pt-data/codex-attr11/t19/v1
pool() { ssh -o BatchMode=yes -- "$PT_POOL_HOST" "$@"; }
pool "mkdir -p pt-data/codex-attr11/t19 && mkdir $remote"
rsync -az -e 'ssh -o BatchMode=yes' "$data/" "$PT_POOL_HOST:$remote/"
pool "cd $remote && bash ~/pt-pool/ptpool.sh nogpu bash -s" > "$data/build.log" <<'BUILD'
set -euo pipefail
[[ $HIP_VISIBLE_DEVICES == -1 ]]
ln -s ../../v1/control .
ln -s ../../v1/instrument .
sha256sum control instrument /opt/rocm/{bin/rocprofv3,lib/libamdhip64.so,lib/librocprofiler-sdk.so,share/rocprofiler-sdk/counter_defs.yaml}
for abi in abi3f abi2g abi3s abi1; do
    case $abi in
        abi3f|abi3s) peer=xcov11 ;;
        abi2g) peer=cover11 ;;
        abi1) peer=tcov11 ;;
    esac
    source=$HOME/pt-data/codex-$peer/$abi
    [[ $(sha256sum "$source/probe.cpp" | cut -c1-64) == "$(cat "$abi/original.sha256")" ]]
    (cd "$abi" && bash build.sh build probe >&2)
    ln -s "$source/inputs" "$abi/inputs"
    test -d "$abi/inputs"
    ln -s ../control "$abi/control"
    ln -s ../instrument "$abi/instrument"
    sha256sum "$abi/probe" "$abi/probe.cpp"
done
BUILD
sha256sum "$data/build.log" | cut -c1-64
