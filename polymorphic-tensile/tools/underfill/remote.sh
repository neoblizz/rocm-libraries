#!/usr/bin/env bash
# Usage: tools/underfill/remote.sh DEST {build|stage COMMIT|run COMMIT STAGE LIMIT|pull STAGE}; detached.
set -euo pipefail
cd "$(dirname "$0")/../.."
work=$HOME/pt-data/codex-underfill
if [[ ${1:-} != --worker ]]; then
    attempt=$(mktemp -d "$work/transport.XXXXXXXX")
    nohup setsid bash tools/underfill/remote.sh --worker "$attempt" "$@" </dev/null \
        >"$attempt/stdout" 2>"$attempt/stderr" &
    echo "$attempt"
    exit 0
fi
attempt=$2
shift 2
trap 'echo $? > "$attempt/exit"' EXIT
dest=$1
target='pt-data/codex-underfill'
[[ $dest =~ ^[a-zA-Z0-9][a-zA-Z0-9_.-]+$ ]]
connect=(ssh -o BatchMode=yes "$dest")
case $2 in
    build)
        mkdir -p "$attempt/input"/{release,device/Tensile/library/gfx942,tools/{underfill,splitx}}
        cp -a "$work/../codex-splitcost/runtime/build-gfx942/." "$attempt/input/release/"
        cp -a ../projects/hipblaslt/library/include "$attempt/input/headers"
        cp tools/splitx/probe.cpp "$attempt/input/tools/splitx/"
        cp tools/underfill/{build.sh,batch.cpp,busy.hpp,driver.patch} "$attempt/input/tools/underfill/"
        python3 -B -c 'import json; print(*json.load(open("graph/underfill/plan.json"))["panels"]["gfx942"]["images"], sep="\n")' |
            while read -r name; do
                cp "$work/device/Tensile/library/gfx942/$name" "$attempt/input/device/Tensile/library/gfx942/"
            done
        tar -C "$attempt/input" -cf - . | "${connect[@]}" "set -eu; mkdir -p pt-data; mkdir $target; cd $target; \
            tar -xf -; tools/underfill/build.sh gfx942 . release headers; \
            sha256sum /opt/rocm/lib/{libamdhip64,librocprofiler-sdk}.so /opt/rocm/share/rocprofiler-sdk/counter_defs.yaml; \
            python3 --version"
        "${connect[@]}" "cat $target/batch-gfx942" > "$work/batch-gfx942"
        chmod +x "$work/batch-gfx942"
        ;;
    stage)
        pin=$3
        [[ $pin =~ ^[0-9a-f]{40}$ ]]
        git merge-base --is-ancestor "$pin" origin/pt/codex-underfill
        git -C .. archive "$pin:polymorphic-tensile" tools/{underfill,splitcost,splitx,graph_origami} \
            graph/{underfill,edits/codex-underfill-{probe,arms}-freeze.json} orchestration/gpu-lock.sh \
            bench/gfx1201/gpu_busy_check.sh | "${connect[@]}" "cd $target && mkdir $pin && tar -xf - -C $pin"
        ;;
    run)
        pin=$3 stage=$4 limit=$5
        [[ $pin =~ ^[0-9a-f]{40}$ && $stage =~ ^(probe|panel)(-gate)?$ && $limit =~ ^[1-9][0-9]?$ ]]
        git merge-base --is-ancestor "$pin" origin/pt/codex-underfill
        digest=$(git show "$pin:polymorphic-tensile/graph/underfill/$stage-gfx942-permit.json" | sha256sum | cut -c1-64)
        PYTHONPATH=tools python3 -B -m splitx.clock "${connect[@]}" "cd $target/$pin && PYTHONPATH=tools \
            python3 -B -m underfill.collect $stage bare --permit-sha $digest --limit $limit"
        ;;
    pull)
        stage=$3
        [[ $stage =~ ^(probe|panel)(-gate)?$ ]]
        mkdir -p "$attempt/results" "$work/runs/$stage/bare"
        "${connect[@]}" "cd $target/runs/$stage && tar -cf - bare" | tar -C "$attempt/results" -xf -
        for file in "$attempt/results/bare/"*; do
            path=$work/runs/$stage/bare/${file##*/}
            if [[ -e $path ]]; then cmp "$file" "$path"; else cp -n "$file" "$path"; fi
        done
        ;;
    *) exit 2 ;;
esac
