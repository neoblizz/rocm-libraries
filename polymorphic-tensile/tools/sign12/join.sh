#!/usr/bin/env bash
# Usage: PT_POOL_HOST=... tools/sign12/join.sh build | freeze | stage | run | fetch
set -euo pipefail
umask 077
cd "$(dirname "$0")/../.."
base=pt-data/codex-sign12
data="$HOME/$base"
build="join-$(sha256sum tools/sign12/join.cpp | cut -c1-12)"
masked=(tools/cover11/cpu.sh python3 -B -m sign12.join)
if [[ $1 == freeze ]]; then
    "${masked[@]}" freeze "$data/$build"
    exec orchestration/bin/ptq freeze graph/codex-sign12/join.json
fi
: "${PT_POOL_HOST:?primary pool required}"
[[ $PT_POOL_HOST =~ ^[[:alnum:]_.-]+$ ]]
connect=(ssh -o BatchMode=yes -- "$PT_POOL_HOST")
copy=(rsync -az -e 'ssh -o BatchMode=yes')
guard='test ! -e pt-locks/pool/HOLD && test "$(df -Pk . | awk '\''END{print $4}'\'')" -ge 5242880'
case $1 in
    build)
        mkdir "$data/$build"
        cp tools/sign12/join.cpp "$data/$build/probe.cpp"
        cp tools/model12/pool.sh orchestration/ptpool.sh "$data/$build/"
        "${connect[@]}" "$guard && mkdir -m700 '$base/$build'"
        "${copy[@]}" "$data/$build/" "$PT_POOL_HOST:$base/$build/"
        "${connect[@]}" "$guard && cd '$base/$build' && ./ptpool.sh nogpu bash pool.sh compile"
        "${copy[@]}" --include=code.s --include=meta.txt --include=manifest --exclude='*' \
            "$PT_POOL_HOST:$base/$build/" "$data/$build/"
        ;;
    stage)
        PYTHONPATH=tools HIP_VISIBLE_DEVICES=-1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
            unshare -mc --keep-caps sh -ec 'mount --bind /dev/null /dev/dxg; test /dev/null -ef /dev/dxg; exec "$@"' \
            masked python3 -B -m sign12.join stage "$data/join1"
        "${connect[@]}" "$guard && mkdir -m700 '$base/join1'"
        "${copy[@]}" "$data/join1/" "$PT_POOL_HOST:$base/join1/"
        ;;
    run)
        git fetch -q origin pt/codex-sweep12p
        tools/cover11/cpu.sh python3 -B -m sign12.clear "$data/join1/published.json"
        "${connect[@]}" "$guard && PATH=/opt/rocm/bin:\$PATH rocm-smi --showuse | grep 'GPU use'"
        "${connect[@]}" "$guard && cd '$base/join1/polymorphic-tensile' && test ! -e ../capture.log &&
            PATH=/opt/rocm/bin:\$PATH PYTHONPATH=tools PT_TRANCHE=join1 timeout -k 5s 240s \
            python3 -B -m sign12.join run '../../$build' >../capture.log 2>&1 && tail -1 ../capture.log"
        ;;
    fetch)
        test ! -e "$data/join1.jsonl"
        "${copy[@]}" "$PT_POOL_HOST:$base/join1/polymorphic-tensile/orchestration/ledger/ledger.jsonl" "$data/join1.jsonl"
        ;;
    *) exit 2 ;;
esac
