#!/usr/bin/env bash
# Usage: PT_POOL_HOST=... tools/cov12b/pool.sh prepare|stage|run|fetch [GPU]
set -euo pipefail
cd "$(dirname "$0")/../.."
: "${PT_POOL_HOST:?set primary alias privately}"
base=pt-data/codex-cov12b
data=$HOME/$base
remote=(ssh -o BatchMode=yes -- "$PT_POOL_HOST")
copy=(rsync -az -e 'ssh -o BatchMode=yes')
guard='test ! -e "$HOME/pt-locks/pool/HOLD" && test "$(df -Pk "$HOME" | awk "END{print \$4}")" -ge 4194304'
cpu=(tools/cover11/cpu.sh)
if [[ $1 == prepare ]]; then
    root=$(git rev-parse --show-toplevel)
    source_dir=$data/b1-src
    if ! test -e "$source_dir"; then
        tools/tcov11/prepare.sh "$source_dir" abi4m
        (cd "$source_dir" && "$root/polymorphic-tensile/tools/cover11/cpu.sh" bash pack.sh "$root" \
            "$HOME/pt-data/codex-splitcost/build-gfx942" >receipt)
    fi
    "${remote[@]}" "$guard && mkdir -p '$base/abi4m/inputs'"
    "${copy[@]}" "$source_dir"/{build.sh,pack.sh,probe.cpp,pack.cpp} "$PT_POOL_HOST:$base/abi4m/"
    for name in EqFnE407831463a EqFnE727bbc92fd; do
        "${copy[@]}" "$HOME/pt-data/codex-tcov11/$name/Tensile/library/gfx942/" \
            "$PT_POOL_HOST:$base/abi4m/inputs/$name/"
    done
    "${remote[@]}" "$guard && cd '$base/abi4m' && ~/pt-pool/ptpool.sh nogpu bash build.sh build" >"$data/pool-abi4m.log"
    cmp "$data/pool-abi4m.log" "$HOME/pt-data/codex-tcov11/pool-abi4m.log"
    exit
fi
gpu=${2:?physical lane required}
[[ $gpu =~ ^[0-7]$ ]]
name=b1gate$gpu
case $1 in
    stage)
        "${remote[@]}" "$guard && test ! -e '$base/$name-stage' && test ! -e '$base/$name'"
        "${cpu[@]}" python3 -B -m cov12b.gate stage "$gpu"
        "${copy[@]}" "$data/$name-stage/" "$PT_POOL_HOST:$base/$name-stage/"
        ;;
    run)
        git fetch -q origin
        "${cpu[@]}" python3 -B -m cov12b.control recheck >"$data/$name-d18.json"
        orchestration/bin/ptq check-frozen graph/edits/codex-cov12b-ab.json
        "${remote[@]}" "$guard && cd '$base/$name-stage/polymorphic-tensile' &&
            test \"\$(git rev-parse HEAD)\" = '$(git rev-parse HEAD)' &&
            PYTHONPATH=tools timeout -k 5s 260s python3 -B -m cov12b.gate run '$gpu'"
        ;;
    fetch)
        "${copy[@]}" "$PT_POOL_HOST:$base/$name/" "$data/$name/"
        "${cpu[@]}" python3 -B -m cov12b.gate audit "$gpu"
        ;;
    *) exit 2 ;;
esac
