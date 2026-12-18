#!/usr/bin/env bash
# Usage: tools/cov12b/aux-live.sh source EMPTY_DIR | prepare | peer [--write] | stage|run|fetch GPU
set -euo pipefail
cd "$(dirname "$0")/../.."
if [[ $1 == source ]]; then
    tools/tcov11/prepare.sh "$2" abi4m >/dev/null
    for delta in side aux-live; do
        patch --batch --fuzz=0 -s -p1 -d "$2" <"tools/cov12b/$delta.patch"
    done
    exit
fi
: "${PT_POOL_HOST:?set primary alias privately}"
base=pt-data/codex-cov12b
data=$HOME/$base
abi=abi4aux
remote=(ssh -o BatchMode=yes -- "$PT_POOL_HOST")
copy=(rsync -az -e 'ssh -o BatchMode=yes')
guard='test ! -e "$HOME/pt-locks/pool/HOLD" && test "$(df -Pk "$HOME" | awk "END{print \$4}")" -ge 4194304'
cpu=(tools/cover11/cpu.sh python3 -B)
case $1 in
    prepare)
        root=$(git rev-parse --show-toplevel)
        source_dir=$data/b4e-src
        tools/cov12b/aux-live.sh source "$source_dir"
        (cd "$source_dir" && "$root/polymorphic-tensile/tools/cover11/cpu.sh" bash pack.sh "$root" \
            "$HOME/pt-data/codex-splitcost/build-gfx942" >receipt)
        cmp "$source_dir/receipt" "$data/side-pack/receipt"
        "${remote[@]}" "$guard && mkdir -p '$base/$abi/inputs'"
        "${copy[@]}" "$source_dir"/{build.sh,pack.sh,probe.cpp,pack.cpp} "$PT_POOL_HOST:$base/$abi/"
        for name in AuxG6a7282fa11 AuxGfc933dd833; do
            "${copy[@]}" "$HOME/pt-data/codex-tcov11/$name/Tensile/library/gfx942/" \
                "$PT_POOL_HOST:$base/$abi/inputs/$name/"
        done
        "${remote[@]}" "$guard && cd '$base/$abi' && ~/pt-pool/ptpool.sh nogpu bash build.sh build" >"$data/pool-$abi.log"
        exit ;;
    peer)
        git fetch -q origin
        "${cpu[@]}" -m cov12b.aux_control recheck >"$data/b6e-recheck.json"
        "${cpu[@]}" -m cov12b.aux_control request >"$data/b6e.in"
        "${remote[@]}" "$guard && cd '$base/$abi' && ~/pt-pool/ptpool.sh nogpu bash build.sh pack" \
            <"$data/b6e.in" >"$data/b6e.tsv"
        "${cpu[@]}" -m cov12b.aux_control jobs "${@:2}"
        exit ;;
esac
gpu=${2:?physical lane required}
[[ $gpu =~ ^[0-7]$ ]]
name=b6gate$gpu
case $1 in
    stage)
        "${remote[@]}" "$guard && test ! -e '$base/$name-stage' && test ! -e '$base/$name'"
        "${cpu[@]}" -m cov12b.aux_gate stage "$gpu"
        "${copy[@]}" "$data/$name-stage/" "$PT_POOL_HOST:$base/$name-stage/" ;;
    run)
        exec 8>"$HOME/pt-locks/sweep12-register.lock"
        flock -x 8
        git fetch -q origin
        ref=refs/remotes/origin/pt/codex-cov12b
        [[ $(git rev-parse HEAD) == "$(git rev-parse "$ref")" ]]
        pushed=$(git reflog -1 --date=unix --format=%gD "$ref" | cut -d'{' -f2 | tr -d '}')
        [[ $pushed =~ ^[0-9]+$ ]] && (( $(date +%s) >= pushed + 61 )) || exit 1
        "${cpu[@]}" -m cov12b.aux_control recheck >"$data/$name-d18.json"
        "${cpu[@]}" -m cov12b.aux_probe priority "$data/$name-stage"
        tools/cover11/cpu.sh orchestration/bin/ptq check-frozen graph/edits/codex-cov12b-aux.json
        before=$(date +%s%N)
        pool=$("${remote[@]}" "$guard && date +%s%N")
        printf 'clocks %s %s %s %s\n' "$pushed" "$before" "$pool" "$(date +%s%N)"
        [[ $pool =~ ^[0-9]{19}$ ]] && (( pool / 1000000000 >= pushed + 61 )) || exit 1
        flock -u 8
        "${remote[@]}" "$guard && cd '$base/$name-stage/polymorphic-tensile' &&
            test \"\$(git rev-parse HEAD)\" = '$(git rev-parse HEAD)' &&
            PYTHONPATH=tools timeout -k 5s 260s python3 -B -m cov12b.aux_gate run '$gpu'" ;;
    fetch)
        "${copy[@]}" "$PT_POOL_HOST:$base/$name/" "$data/$name/"
        "${cpu[@]}" -m cov12b.aux_gate audit "$gpu" ;;
    *) exit 2 ;;
esac
