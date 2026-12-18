#!/usr/bin/env bash
# Usage: PT_POOL_HOST=... bash tools/attr11/prepare.sh [peers] (from polymorphic-tensile/).
set -euo pipefail
data=$HOME/pt-data/codex-attr11/v1
add=068b9378bfcca3bc74a5a42a818a71aad8e4965e
cover=701bd89a9fe2c90054dde0fc244939180c2b51e8
mkdir -p "$data/peer"
extract() {
    local revision=$1
    shift
    git -C .. archive "$revision:polymorphic-tensile/tools" "$@" | tar -x -C "$data/peer"
}
extract "$add" add11/{reader,attribution,capture,p4_run,p4_score}.py add11/probe.patch
extract "$cover" cover11/{census,inventory,releases,wire}.py cover11/{scalar,integer,vector}.patch
if [[ ${1:-} == peers ]]; then exit 0; fi
: "${PT_POOL_HOST:?set the primary pool privately}"
for abi in base abi1 abi2v abi2i; do
    dest=$data/$abi
    bash tools/eval10/build.sh "$dest" >/dev/null
    case $abi in
        base) series=() ;;
        abi1) series=(scalar) ;;
        abi2v) series=(scalar vector) ;;
        abi2i) series=(integer) ;;
    esac
    for step in "${series[@]}"; do
        patch -s --batch --fuzz=0 -p1 -d "$dest" < "$data/peer/cover11/$step.patch"
    done
    sha256sum "$dest/probe.cpp" | cut -c1-64 > "$dest/original.sha256"
    patch -s --batch --fuzz=0 -p1 -d "$dest" < "$data/peer/add11/probe.patch"
done
remote=pt-data/codex-attr11/v1
pool() { ssh -o BatchMode=yes -- "$PT_POOL_HOST" "$@"; }
pool "mkdir -p pt-data/codex-attr11 && mkdir $remote"
rsync -az -e 'ssh -o BatchMode=yes' "$data/" "$PT_POOL_HOST:$remote/"
pool "cd $remote && bash ~/pt-pool/ptpool.sh nogpu bash -s" > "$data/build.log" <<'BUILD'
set -euo pipefail
[[ $HIP_VISIBLE_DEVICES == -1 ]]
cp ../../codex-add11/counter-v1/control .
cp ../../codex-add11/ramp-v1/instrument .
sha256sum control instrument /opt/rocm/{bin/rocprofv3,lib/librocprofiler-sdk.so,lib/libamdhip64.so,share/rocprofiler-sdk/counter_defs.yaml}
for abi in base abi1 abi2v abi2i; do
    ( cd "$abi"; bash build.sh build probe >&2 )
    if [[ $abi == base ]]; then
        ln -s "$HOME/pt-data/codex-eval10/l-src/inputs" "$abi/inputs"
    else
        ln -s "$HOME/pt-data/codex-cover11/$abi/inputs" "$abi/inputs"
    fi
    test -d "$abi/inputs"
    ln -s ../control "$abi/control"
    ln -s ../instrument "$abi/instrument"
    sha256sum "$abi/probe" "$abi/probe.cpp"
done
BUILD
sha256sum "$data/build.log" | cut -c1-64
