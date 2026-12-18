#!/usr/bin/env bash
# Usage: PT_POOL_HOST=... [ATTR11_SERIES=t19|t27|t34|t36] bash tools/attr11/queue.sh [stage|pilot|all|fetch RUN]
set -euo pipefail
: "${PT_POOL_HOST:?set primary pool privately}"
remote=pt-data/codex-attr11
steer=sessions/codex-attr11/ORCHESTRATOR.md
freeze=graph/edits/codex-attr11-forecast.json
predictions=graph/attr11
program=attr11.run
panels=(L4 A L5 L6 L3)
kinds=(R W C)
batch=56
case ${ATTR11_SERIES:-t1} in
    t1) ;;
    t19)
        remote+=/t19
        freeze=graph/edits/codex-attr11-t19-forecast.json
        predictions+=/t19
        program=attr11.run19
        panels=(L8A L7A L9A L8G L9G L11G)
        batch=32
        cutoff=$(date -d '2026-12-18T04:39:00-08:00' +%s) ;;
    t27|t34)
        remote+=/"$ATTR11_SERIES"
        freeze=graph/edits/codex-attr11-t27-forecast.json
        predictions+=/t27
        program=attr11.run27
        panels=(L15P L15T)
        kinds=(C R W)
        batch=21
        if [[ $ATTR11_SERIES == t34 ]]; then
            program=attr11.run34
            panels=(L15T)
            batch=11
        fi
        cutoff=$(date -d '2026-12-18T04:33:00-08:00' +%s) ;;
    t36)
        remote+=/t36
        freeze=graph/edits/codex-attr11-t36-forecast.json
        program=attr11.run36
        panels=(L15)
        kinds=(D)
        batch=32
        cutoff=$(date -d '2026-12-18T04:33:00-08:00' +%s) ;;
    *) exit 2 ;;
esac
data="$HOME/$remote"
export HIP_VISIBLE_DEVICES=-1
pool() { ssh -o BatchMode=yes -- "$PT_POOL_HOST" "$@"; }
if [[ ${ATTR11_WATCHED:-} != yes ]]; then
    export ATTR11_WATCHED=yes
    exec bash tools/attr11/headroom.sh bash "$0" "$@"
fi
if [[ ${1:-} == stage ]]; then
    PYTHONPATH="$data/v1/peer:tools" python3 -B -m "$program" stage "$data/stage2"
    if [[ $program == attr11.run34 ]]; then
        pool "test ! -e ~/pt-locks/pool/HOLD && test -d pt-data/codex-attr11/t27/v1 && mkdir $remote && ln -s ../t27/v1 $remote/v1"
    elif [[ $program == attr11.run36 ]]; then
        pool "test ! -e ~/pt-locks/pool/HOLD && mkdir $remote"
    elif [[ $program != attr11.run ]]; then
        rsync -az -e 'ssh -o BatchMode=yes' "$data/v1/peer/" "$PT_POOL_HOST:$remote/v1/peer/"
    fi
    rsync -az -e 'ssh -o BatchMode=yes' "$data/stage2" "$data"/*-jobs.json "$PT_POOL_HOST:$remote/"
    pool "cd $remote/stage2/polymorphic-tensile && orchestration/bin/ptq check-frozen $freeze"
    if [[ $program == attr11.run34 ]]; then
        pool "cd $remote/stage2/polymorphic-tensile && orchestration/bin/ptq check-frozen graph/attr11/t34/budget.json"
    fi
    exit
fi
mkdir -p "$data/runs"
exec 8>"$data/queue.lock"
flock -n 8 || exit 75
if [[ $program == attr11.run27 || $program == attr11.run34 || $program == attr11.run36 ]]; then
    [[ ${1:-all} != pilot ]]
    exec 9>"$HOME/pt-data/codex-attr11/t19/queue.lock"
    flock -n 9 || exit 75
fi
fetch() {
    local name=$1 state
    [[ $name =~ ^[[:alnum:]]+-[RWCD]-[0-9]+-[0-9]+-[0-9]+$ && " ${panels[*]} " == *" ${name%%-*} "* ]]
    state=$(pool "cd '$remote/$name' && for attempt in {1..155}; do if test -e status; then cat status; exit; fi; sleep 2; done")
    [[ $state =~ ^[0-9]+$ ]] || exit 75
    mkdir -p "$data/runs/$name"
    pool "cd '$remote/$name' && tar -cf - status worker.log result" | tar -xf - -C "$data/runs/$name"
    if [[ $program == attr11.run36 ]]; then
        cp "$data/stage2/result.clock" "$data/runs/$name/"
        [[ $state == 0 ]] || { echo "T36 refused: check $name/worker.log"; exit 1; }
    fi
    if [[ $state != 0 ]]; then
        if [[ -d $data/runs/$name/result && -z $(ls -A "$data/runs/$name/result") ]] &&
           grep -Fxq -e 'ValueError: requested GPUs unavailable' -e 'unknown KFD ownership' \
              -e 'ValueError: nonzero preflight load' "$data/runs/$name/worker.log"; then
            echo "$(date -Is) no locks acquired $name; recheck admission"
            retry=yes
            return
        fi
        local directory=$data/runs/$name/result
        if [[ -s $directory/start.json && -z $(find "$directory" -mindepth 1 ! -name start.json -print -quit) ]] &&
           grep -Fxq 'unknown KFD ownership' "$data/runs/$name/worker.log" &&
           grep -Fq "'pool-sample'" "$data/runs/$name/worker.log"; then
            echo "$(date -Is) initial sample refusal $name; recheck admission"
            retry=yes
            return
        fi
        if [[ -s $directory/end.json && -e $directory/failed && ! -e $directory/release.json ]] &&
           [[ -z $(find "$directory" -mindepth 1 -type d -print -quit) ]] &&
           grep -Fxq -e 'ValueError: GPU not idle' -e 'ValueError: occupied GPU' -e 'ValueError: KFD owner' \
                     -e 'unknown KFD ownership' "$data/runs/$name/worker.log"; then
            echo "$(date -Is) pre-release occupancy refusal $name; recheck admission"
            retry=yes
            return
        fi
        echo "check $name/worker.log"
        exit 1
    fi
    echo "$(date -Is) complete $name"
}
if [[ ${1:-} == fetch ]]; then retry=no; fetch "$2"; [[ $retry == no ]]; exit; fi
[[ ${1:-all} == all || ${1:-} == pilot ]]
orchestration/bin/ptq check-frozen "$freeze"
pin=$(git -C "$data/stage2" rev-parse HEAD)
git merge-base --is-ancestor "$pin" origin/pt/codex-attr11
before=$(sha256sum "$steer" 2>/dev/null || :)
touch "$data/complete.tsv"
window() {
    [[ $(sha256sum "$steer" 2>/dev/null || :) == "$before" && ! -e $data/pause ]] || exit 75
    if [[ -n ${cutoff:-} ]] && (( $(date +%s) >= cutoff )); then exit 75; fi
}
admit() {
    local idle
    while :; do
        window
        idle=$(pool "cd $remote/stage2/polymorphic-tensile && "'set -euo pipefail
            if test -e ~/pt-locks/pool/HOLD; then echo HOLD; exit; fi
            if lanes=$(bash orchestration/ptpool.sh gpus | paste -sd, -); then echo "$lanes"; fi')
        if [[ $idle =~ ^[0-7](,[0-7])*$ ]]; then
            if [[ ( $program == attr11.run27 || $program == attr11.run34 || $program == attr11.run36 ) && $idle != 0,1,2,3,4,5,6,7 ]]; then exit 75; fi
            if [[ -n ${PT_REFUSED_GPU:-} ]]; then
                [[ $PT_REFUSED_GPU =~ ^[0-7](,[0-7])*$ ]] || exit 75
                idle=$(tr ',' '\n' <<<"$idle" | awk -v skip="$PT_REFUSED_GPU" '!index(skip,$1)' | paste -sd, -)
            fi
            if [[ -n $idle ]]; then lanes=$idle; return; fi
        fi
        if [[ $idle != "" && $idle != HOLD ]]; then exit 75; fi
        sleep 8
    done
}
chunk() {
    local mode=$1 name count=1
    while :; do
        name=$mode-$count
        if [[ ! -e $data/runs/$name ]]; then break; fi
        [[ -s $data/runs/$name/status && $(cat "$data/runs/$name/status") != 0 ]] || exit 75
        (( count+=1 ))
    done
    bash tools/attr11/headroom.sh
    window
    if [[ $program == attr11.run36 ]]; then
        [[ $name == L15-D-0000-0256-1 && $lanes == 0,1,2,3,4,5,6,7 && ! -e $data/stage2/result.clock ]]
        { date +%s.%N; pool 'date +%s.%N'; date +%s.%N; } >"$data/stage2/result.clock"
        rsync -az -e 'ssh -o BatchMode=yes' "$data/stage2/result.clock" "$PT_POOL_HOST:$remote/stage2/"
        window
    fi
    echo "$(date -Is) start $name GPUs $lanes"
    pool "cd $remote && test ! -e ~/pt-locks/pool/HOLD && bash -s -- $mode $name $lanes $pin $program" <<'REMOTE'
set -euo pipefail
test ! -e "$2"
test "$(git -C stage2 rev-parse HEAD)" = "$4"
cp -a stage2 "$2"
cd "$2"
setsid -f bash -c '
    cd polymorphic-tensile || exit 2
    export PATH=/opt/rocm/bin:$PATH PYTHONPATH=tools:$PWD/../../v1/peer
    module=$1
    shift
    guard=()
    if [[ $module == attr11.run36 ]]; then guard=(timeout -k 5s 275s); fi
    test ! -e ~/pt-locks/pool/HOLD && "${guard[@]}" python3 -B -m "$module" "$@"
    result=$?
    mkdir -p ../result
    if test -e orchestration/ledger/ledger.jsonl; then cp orchestration/ledger/ledger.jsonl ../result/; fi
    echo "$result" > ../status.tmp
    mv ../status.tmp ../status
    exit "$result"
' controller "$5" "$1" "$3" </dev/null >worker.log 2>&1
REMOTE
    retry=no
    fetch "$name"
    if [[ $retry == yes ]]; then sleep 8; return; fi
    printf '%s\t%s\n' "$mode" "$name" >> "$data/complete.tsv"
}
for panel in "${panels[@]}"; do
    if [[ $program == attr11.run36 ]]; then total=256; else total=$(wc -l <"$predictions/${panel,,}-predicted.jsonl"); fi
    for kind in "${kinds[@]}"; do
        if [[ $panel == L3 && $kind != C ]]; then continue; fi
        begin=$(awk -F'[-\t]' -v panel="$panel" -v kind="$kind" '$1==panel && $2==kind {if (last+0 != $3+0) exit 2; last=$4} END {print last+0}' "$data/complete.tsv")
        if [[ ${1:-} == pilot ]]; then total=8; fi
        while (( begin < total )); do
            admit
            IFS=, read -ra gpu_ids <<< "$lanes"
            end=$((begin + batch * ${#gpu_ids[@]}))
            if (( end > total )); then end=$total; fi
            if [[ $panel == L4 && $begin == 0 ]]; then end=8; fi
            chunk "$(printf '%s-%s-%04d-%04d' "$panel" "$kind" "$begin" "$end")"
            if [[ $retry == no ]]; then begin=$end; unset PT_REFUSED_GPU; fi
        done
    done
    if [[ ${1:-} == pilot ]]; then break; fi
done
