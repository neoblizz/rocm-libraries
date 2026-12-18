#!/usr/bin/env bash
# Usage: tools/cov12b/oracle.sh source EMPTY_DIR | prepare | stage|run|fetch GPU
set -euo pipefail
cd "$(dirname "$0")/../.."
if [[ $1 == source ]]; then
    tools/cov12b/aux-live.sh source "$2"
    patch --batch --fuzz=0 -s -p1 -d "$2" <tools/cov12b/oracle.patch
    exit
fi
: "${PT_POOL_HOST:?set primary alias privately}"
base=pt-data/codex-cov12b
data=$HOME/$base
version=b7/abi4aux
remote=(ssh -o BatchMode=yes -- "$PT_POOL_HOST")
copy=(rsync -az -e 'ssh -o BatchMode=yes')
guard='test ! -e "$HOME/pt-locks/pool/HOLD" && test "$(df -Pk "$HOME" | awk "END{print \$4}")" -ge 4194304'
cpu=(tools/cover11/cpu.sh python3 -B)
if [[ $1 == prepare ]]; then
    git fetch -q origin
    "${cpu[@]}" -m cov12b.aux_control recheck >"$data/b7-recheck.json"
    "${cpu[@]}" -m cov12b.aux_control request >"$data/b7.in"
    cmp "$data/b6e.in" "$data/b7.in"
    source_dir=$data/b7/b4e-src
    mkdir -p "$data/b7"
    tools/cov12b/oracle.sh source "$source_dir"
    cmp "$source_dir/pack.cpp" "$data/b4e-src/pack.cpp"
    cp "$data/b4e-src"/{pack,receipt} "$source_dir/"
    "${remote[@]}" "$guard && cd '$base' && mkdir -p '$version' && cp -a abi4aux/inputs '$version/'"
    "${copy[@]}" "$source_dir"/{build.sh,pack.sh,probe.cpp,pack.cpp} "$PT_POOL_HOST:$base/$version/"
    "${remote[@]}" "$guard && cd '$base/$version' && ~/pt-pool/ptpool.sh nogpu bash build.sh build" >"$data/b7/pool-abi4aux.log"
    "${remote[@]}" "$guard && cd '$base/$version' && ~/pt-pool/ptpool.sh nogpu bash build.sh pack" \
        <"$data/b7.in" >"$data/b7.tsv"
    cmp graph/codex-cov12b/b6e-packets.tsv "$data/b7.tsv"
    exit
fi
gpu=${2:?physical lane required}
[[ $gpu =~ ^[0-7]$ ]]
name=b7gate$gpu
case $1 in
    stage)
        "${remote[@]}" "$guard && test ! -e '$base/$name-stage' && test ! -e '$base/$name'"
        "${cpu[@]}" -m cov12b.oracle_gate stage "$gpu"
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
        tools/cover11/cpu.sh orchestration/bin/ptq check-frozen graph/edits/codex-cov12b-oracle.json
        before=$(date +%s%N)
        pool=$("${remote[@]}" "$guard && date +%s%N")
        printf 'clocks %s %s %s %s\n' "$pushed" "$before" "$pool" "$(date +%s%N)"
        [[ $pool =~ ^[0-9]{19}$ ]] && (( pool / 1000000000 >= pushed + 61 )) || exit 1
        flock -u 8
        "${remote[@]}" "$guard && cd '$base/$name-stage/polymorphic-tensile' &&
            test \"\$(git rev-parse HEAD)\" = '$(git rev-parse HEAD)' &&
            PYTHONPATH=tools timeout -k 5s 260s python3 -B -m cov12b.oracle_gate run '$gpu'" ;;
    fetch)
        "${copy[@]}" "$PT_POOL_HOST:$base/$name/" "$data/$name/"
        "${cpu[@]}" -m cov12b.oracle_gate audit "$gpu" ;;
    *) exit 2 ;;
esac
