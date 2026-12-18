#!/usr/bin/env bash
# Usage: with PT_POOL_HOST set privately, tools/model12/workpool.sh build | freeze | run work1 0,1 | fetch work1
set -euo pipefail
cd "$(dirname "$0")/../.."
base=pt-data/codex-model12
data="$HOME/$base"
build="work-$(sha256sum tools/model12/work_probe.cpp | cut -c1-12)"
masked=(tools/cover11/cpu.sh python3 -B -m model12.work_probe)
if [[ $1 == freeze ]]; then
    exec "${masked[@]}" freeze "$data/$build"
fi
: "${PT_POOL_HOST:?set privately}"
[[ $PT_POOL_HOST =~ ^[[:alnum:]_.-]+$ ]]
connect=(ssh -o BatchMode=yes -- "$PT_POOL_HOST")
copy=(rsync -az -e 'ssh -o BatchMode=yes')
guard='test ! -e pt-locks/pool/HOLD && test "$(df -PB1 "$HOME" | tail -1 | awk '\''{print $4}'\'')" -ge 4294967296'
case $1 in
    build)
        mkdir "$data/$build"
        cp tools/model12/work_probe.cpp "$data/$build/probe.cpp"
        cp tools/model12/pool.sh orchestration/ptpool.sh "$data/$build/"
        "${connect[@]}" "$guard && mkdir '$base/$build'"
        "${copy[@]}" "$data/$build/" "$PT_POOL_HOST:$base/$build/"
        "${connect[@]}" "$guard && cd '$base/$build' && ./ptpool.sh nogpu bash pool.sh compile"
        "${copy[@]}" --include=code.s --include=meta.txt --include=manifest --exclude='*' \
            "$PT_POOL_HOST:$base/$build/" "$data/$build/"
        ;;
    run)
        [[ $# == 3 && $2 == work1 && $3 == 0,1 ]]
        ref=refs/remotes/origin/pt/codex-model12
        [[ $(git rev-parse HEAD) == "$(git rev-parse "$ref")" ]]
        pushed=$(git reflog -1 --date=unix --format=%gD "$ref" | cut -d'{' -f2 | tr -d '}')
        [[ $pushed =~ ^[0-9]+$ ]] && (( $(date +%s) >= pushed + 60 )) || exit 1
        "${connect[@]}" "$guard && test \"\$(date +%s)\" -gt '$pushed' && test ! -e '$base/work1' && cd '$base/$build' && ./ptpool.sh gpus"
        "${masked[@]}" stage "$data/work1"
        "${connect[@]}" "$guard && mkdir '$base/work1'"
        "${copy[@]}" "$data/work1/" "$PT_POOL_HOST:$base/work1/"
        "${connect[@]}" "$guard && cd '$base/work1/polymorphic-tensile' && PATH=/opt/rocm/bin:\$PATH PYTHONPATH=tools PT_TRANCHE=work1 timeout 560s python3 -B -m model12.work_probe run '../../$build'"
        ;;
    fetch)
        [[ $# == 2 && $2 == work1 && ! -e $data/work1.jsonl ]]
        "${copy[@]}" "$PT_POOL_HOST:$base/work1/polymorphic-tensile/orchestration/ledger/ledger.jsonl" "$data/work1.jsonl"
        ;;
    *) exit 2 ;;
esac
