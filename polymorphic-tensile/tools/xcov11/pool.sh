#!/usr/bin/env bash
# Usage: PT_POOL_HOST=... tools/xcov11/pool.sh build ABI | pack ABI TAG | run ABI TAG NAME | fetch ABI TAG NAME
set -euo pipefail
cd "$(dirname "$0")/../.."
base=pt-data/codex-xcov11
data="$HOME/$base"
: "${PT_POOL_HOST:?set privately}"
ssh_cmd=(ssh -o BatchMode=yes -- "$PT_POOL_HOST")
copy=(rsync -az -e 'ssh -o BatchMode=yes')
abi=$2
tag=${3:-unused}
name=${4:-unused}
[[ $abi =~ ^abi3[fs]$ ]]
for field in "$tag" "$name"; do [[ $field =~ ^[a-z][a-z0-9]+$ ]]; done
case "$1" in
  build)
    tools/xcov11/prepare.sh "$data/$abi-src" "$abi"
    "${ssh_cmd[@]}" "test ! -e '$base/$abi' && mkdir -p '$base/$abi/inputs'"
    "${copy[@]}" "$data/$abi-src/" "$PT_POOL_HOST:$base/$abi/"
    "${copy[@]}" orchestration/ptpool.sh "$PT_POOL_HOST:$base/"
    "${ssh_cmd[@]}" "cd '$base/$abi' && ../ptpool.sh nogpu bash build.sh build" >"$data/pool-$abi.log"
    ;;
  pack)
    mapfile -t groups < <(cut -d' ' -f2 "$data/$tag.in" | sort -u)
    for group in "${groups[@]}"; do
        [[ $group =~ ^[A-Za-z0-9]+$ ]]
        "${copy[@]}" "$data/$group/Tensile/library/gfx942/" "$PT_POOL_HOST:$base/$abi/inputs/$group/"
    done
    "${ssh_cmd[@]}" "cd '$base/$abi' && ../ptpool.sh nogpu bash build.sh pack" <"$data/$tag.in" >"$data/$tag.tsv"
    cmp "$data/$tag.tsv" "graph/xcov11/$tag-packets.tsv"
    ;;
  run)
    "${ssh_cmd[@]}" "test ! -e pt-locks/pool/HOLD && test ! -e '$base/$name' && test ! -e '$base/$name-stage'"
    tools/cover11/cpu.sh python3 -B -m xcov11.gates stage "$tag" "$name" "$abi"
    "${copy[@]}" "$data/$name-stage/" "$PT_POOL_HOST:$base/$name-stage/"
    "${ssh_cmd[@]}" "test ! -e pt-locks/pool/HOLD && cd '$base/$name-stage/polymorphic-tensile' && PYTHONPATH=tools timeout 280s python3 -B -m xcov11.gates run '$tag' '$name' '$abi'"
    ;;
  fetch)
    "${copy[@]}" "$PT_POOL_HOST:$base/$name/" "$data/$name/"
    tools/cover11/cpu.sh python3 -B -m xcov11.gates audit "$tag" "$name" "$abi"
    ;;
  *) exit 2 ;;
esac
