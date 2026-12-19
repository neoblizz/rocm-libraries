#!/usr/bin/env bash
# Usage: set PT_POOL_HOST privately, then tools/cov12b/auxpool.sh build|freeze|stage|run|fetch
set -euo pipefail
cd "$(dirname "$0")/../.."
base=pt-data/codex-cov12b
data=$HOME/$base
build=aux-$(sha256sum tools/cov12b/aux_probe.cpp | cut -c1-12)
tag=ewriter
masked=(tools/cover11/cpu.sh python3 -B -m cov12b.aux_probe)
if [[ $1 == freeze ]]; then exec "${masked[@]}" freeze "$data/$build"; fi
: "${PT_POOL_HOST:?set primary alias privately}"
remote=(ssh -o BatchMode=yes -- "$PT_POOL_HOST")
copy=(rsync -az -e 'ssh -o BatchMode=yes')
guard='test ! -e "$HOME/pt-locks/pool/HOLD" && test "$(df -Pk "$HOME" | awk "END{print \$4}")" -ge 4194304'
case $1 in
    build)
        mkdir -p "$data/$build"
        cp tools/cov12b/aux_probe.cpp "$data/$build/probe.cpp"
        cp tools/model12/pool.sh orchestration/ptpool.sh "$data/$build/"
        "${remote[@]}" "$guard && mkdir '$base/$build'"
        "${copy[@]}" "$data/$build"/{probe.cpp,pool.sh,ptpool.sh} "$PT_POOL_HOST:$base/$build/"
        "${remote[@]}" "$guard && cd '$base/$build' && ./ptpool.sh nogpu bash pool.sh compile"
        "${copy[@]}" --include=code.s --include=meta.txt --include=manifest --exclude='*' \
            "$PT_POOL_HOST:$base/$build/" "$data/$build/"
        ;;
    stage)
        "${masked[@]}" stage "$data/$tag"
        "${remote[@]}" "$guard && mkdir '$base/$tag'"
        "${copy[@]}" "$data/$tag/" "$PT_POOL_HOST:$base/$tag/"
        ;;
    run)
        git fetch -q origin
        ref=refs/remotes/origin/pt/codex-cov12b
        [[ $(git rev-parse HEAD) == "$(git rev-parse "$ref")" ]]
        pushed=$(git reflog -1 --date=unix --format=%gD "$ref" | cut -d'{' -f2 | tr -d '}')
        [[ $pushed =~ ^[0-9]+$ ]] && (( $(date +%s) >= pushed + 60 )) || exit 1
        "${masked[@]}" priority "$data/$tag"
        "${remote[@]}" "$guard && cd '$base/$tag/polymorphic-tensile' &&
            test \"\$(git rev-parse HEAD)\" = '$(git rev-parse HEAD)' &&
            PATH=/opt/rocm/bin:\$PATH PYTHONPATH=tools PT_TRANCHE=$tag timeout -k 5s 260s \
                python3 -B -m cov12b.aux_probe run '../../$build'"
        ;;
    fetch)
        [[ ! -e $data/$tag.jsonl ]]
        "${copy[@]}" "$PT_POOL_HOST:$base/$tag/polymorphic-tensile/orchestration/ledger/ledger.jsonl" "$data/$tag.jsonl"
        ;;
    *) exit 2 ;;
esac
