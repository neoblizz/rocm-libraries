#!/usr/bin/env bash
# Usage: PT_POOL_HOST=... tools/cov12/pool.sh prepare|build|jobs|run|fetch eqf|eqs
set -euo pipefail
cd "$(dirname "$0")/../.."
base=pt-data/codex-cov12
data=$HOME/$base
tag=$2
[[ $tag == eqf || $tag == eqs ]]
extension=x3${tag:2}
abi=abi3${tag:2}
source_dir=$data/$extension-src
cpu=(tools/cover11/cpu.sh)
python=("${cpu[@]}" python3 -B -m cov12.eqgate)
if [[ $1 == prepare ]]; then
    tools/cov12/prepare.sh "$source_dir" "$abi"
    root=$(git rev-parse --show-toplevel)
    cd "$source_dir"
    "$root/polymorphic-tensile/tools/cover11/cpu.sh" bash pack.sh "$root" "$HOME/pt-data/codex-splitcost/build-gfx942" > receipt
    exit
fi
: "${PT_POOL_HOST:?set privately}"
remote=(ssh -o BatchMode=yes -- "$PT_POOL_HOST")
copy=(rsync -az -e 'ssh -o BatchMode=yes')
guard='test ! -e "$HOME/pt-locks/pool/HOLD" && test "$(df -Pk "$HOME" | awk "END{print \$4}")" -ge 4194304'
case $1 in
    build)
        "${remote[@]}" "$guard && test ! -f '$base/$abi/probe' && mkdir -p '$base/$abi/inputs'"
        "${copy[@]}" "$source_dir"/{build.sh,pack.sh,probe.cpp,pack.cpp} "$PT_POOL_HOST:$base/$abi/"
        groups=$(python3 -B -c 'import json,sys; print(*sorted(json.load(open(sys.argv[1]))["releases"]))' \
            "graph/codex-cov12/$tag-plan.json")
        for group in $groups; do
            [[ $group =~ ^X3Eq[a-f0-9]{10}$ ]]
            "${copy[@]}" "$HOME/pt-data/codex-xcov11/$group/Tensile/library/gfx942/" "$PT_POOL_HOST:$base/$abi/inputs/$group/"
        done
        "${remote[@]}" "$guard && cd '$base/$abi' && ~/pt-pool/ptpool.sh nogpu bash build.sh build" > "$data/pool-$abi.log"
        ;;
    jobs)
        "${python[@]}" request "$tag" > "$data/$tag.in"
        "${remote[@]}" "$guard && cd '$base/$abi' && ~/pt-pool/ptpool.sh nogpu bash build.sh pack" \
            < "$data/$tag.in" > "$data/$tag.tsv"
        cmp "$data/$tag.tsv" "graph/codex-cov12/$tag-packets.tsv"
        "${python[@]}" jobs "$tag" --write
        ;;
    run)
        "${remote[@]}" "$guard && test ! -e '$base/$tag'"
        stage=$(mktemp -d "$data/$tag-transfer-XXXXXXXX")
        "${python[@]}" stage "$tag" --target "$stage/tree"
        "${copy[@]}" "$stage/tree/" "$PT_POOL_HOST:$base/$tag-stage/"
        git fetch -q origin
        "${python[@]}" live "$tag"
        "${cpu[@]}" python3 -B -m cov12.joint --live "$tag"
        "${remote[@]}" "$guard && test ! -e '$base/$tag' && cd '$base/$tag-stage/polymorphic-tensile' &&
            /opt/rocm/bin/rocm-smi --showuse | grep 'GPU use' &&
            PYTHONPATH=tools timeout 270s orchestration/ptpool.sh run auto python3 -B -m cov12.eqgate locked '$tag'"
        ;;
    fetch)
        "${copy[@]}" "$PT_POOL_HOST:$base/$tag/" "$data/$tag/"
        "${python[@]}" audit "$tag" --write
        ;;
    *) exit 2 ;;
esac
