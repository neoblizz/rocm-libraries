#!/usr/bin/env bash
# Usage: tools/cov12b/odd-live.sh source EMPTY_DIR | prepare | stage|run|fetch GPU
set -euo pipefail
cd "$(dirname "$0")/../.."
if [[ $1 == source ]]; then
    tools/cover11/prepare.sh "$2" abi2g >/dev/null
    for delta in odd odd-live; do
        patch --batch --fuzz=0 -s -p1 -d "$2" <"tools/cov12b/$delta.patch"
    done
    exit
fi
: "${PT_POOL_HOST:?set primary alias privately}"
base=pt-data/codex-cov12b
data=$HOME/$base
abi=abi9grad
release=AuxG58739fa6cc
remote=(ssh -o BatchMode=yes -- "$PT_POOL_HOST")
copy=(rsync -az -e 'ssh -o BatchMode=yes')
guard='test ! -e "$HOME/pt-locks/pool/HOLD" && test "$(df -Pk "$HOME" | awk "END{print \$4}")" -ge 4194304'
cpu=(tools/cover11/cpu.sh python3 -B)
if [[ $1 == prepare ]]; then
    git fetch -q origin
    "${cpu[@]}" -m cov12b.odd_control recheck >"$data/b9-recheck.json"
    "${cpu[@]}" -m cov12b.odd_control request >"$data/b9.in"
    source_dir=$data/b9g-src
    tools/cov12b/odd-live.sh source "$source_dir"
    cp "$data/odd-pack"/{pack,receipt} "$source_dir/"
    [[ $(head -1 "$source_dir/receipt") == "$(sha256sum "$source_dir/pack.cpp" | cut -c1-64)" ]]
    "${remote[@]}" "$guard && test ! -e '$base/$abi' && mkdir -p '$base/$abi/inputs'"
    "${copy[@]}" "$source_dir"/{build.sh,pack.sh,probe.cpp,pack.cpp} "$PT_POOL_HOST:$base/$abi/"
    "${copy[@]}" "$HOME/pt-data/codex-tcov11/$release/Tensile/library/gfx942/" "$PT_POOL_HOST:$base/$abi/inputs/$release/"
    "${remote[@]}" "$guard && cd '$base/$abi' && ~/pt-pool/ptpool.sh nogpu bash build.sh build" >"$data/pool-$abi.log"
    "${remote[@]}" "$guard && cd '$base/$abi' && ~/pt-pool/ptpool.sh nogpu bash build.sh pack" \
        <"$data/b9.in" >"$data/b9.tsv"
    exit
fi
gpu=${2:?physical lane required}
[[ $gpu =~ ^[0-7]$ ]]
name=b9gate$gpu
case $1 in
    stage)
        "${remote[@]}" "$guard && test ! -e '$base/$name-stage' && test ! -e '$base/$name'"
        "${cpu[@]}" -m cov12b.odd_gate stage "$gpu"
        "${copy[@]}" "$data/$name-stage/" "$PT_POOL_HOST:$base/$name-stage/" ;;
    run)
        exec 8>"$HOME/pt-locks/sweep12-register.lock"
        flock -x 8
        git fetch -q origin
        ref=refs/remotes/origin/pt/codex-cov12b
        [[ $(git rev-parse HEAD) == "$(git rev-parse "$ref")" ]]
        pushed=$(git reflog -1 --date=unix --format=%gD "$ref" | cut -d'{' -f2 | tr -d '}')
        [[ $pushed =~ ^[0-9]+$ ]] && (( $(date +%s) >= pushed + 61 )) || exit 1
        "${cpu[@]}" -m cov12b.odd_control recheck >"$data/$name-d18.json"
        "${cpu[@]}" -m cov12b.aux_probe priority "$data/$name-stage"
        tools/cover11/cpu.sh orchestration/bin/ptq check-frozen graph/edits/codex-cov12b-b9g.json
        before=$(date +%s%N)
        pool=$("${remote[@]}" "$guard && date +%s%N")
        printf 'clocks %s %s %s %s\n' "$pushed" "$before" "$pool" "$(date +%s%N)"
        [[ $pool =~ ^[0-9]{19}$ ]] && (( pool / 1000000000 >= pushed + 61 )) || exit 1
        flock -u 8
        "${remote[@]}" "$guard && cd '$base/$name-stage/polymorphic-tensile' &&
            test \"\$(git rev-parse HEAD)\" = '$(git rev-parse HEAD)' &&
            PYTHONPATH=tools timeout -k 5s 260s python3 -B -m cov12b.odd_gate run '$gpu'" ;;
    fetch)
        "${copy[@]}" "$PT_POOL_HOST:$base/$name/" "$data/$name/"
        "${cpu[@]}" -m cov12b.odd_gate audit "$gpu" ;;
    *) exit 2 ;;
esac
