#!/usr/bin/env bash
# Usage: PT_POOL_HOST=... tools/sweep12p/gap.sh P07 (stop ahead of P07's D13 window).
set -euo pipefail
echo 'Generic F1 stopped by steering; targeted work requires separate registration.' >&2
exit 0
cd "$(dirname "$0")/../.."
[[ $1 =~ ^P[0-9]{2,3}$ ]]
data=$HOME/pt-data/codex-sweep12p
exec 8>"$data/gap.lock"
flock -n 8
for panel in P01 P02 P03 P04; do
    count=$(python3 -c 'import json,sys; print(len(json.load(open("graph/codex-sweep12p/f1.json"))["panels"][sys.argv[1]]["cases"]))' "$panel")
    for ((offset=0;offset<count;offset+=32)); do
        for group in R W C; do
            tag=f1-$panel-$group-$offset
            [[ ! -e $data/$tag.json ]] || continue
            [[ ! -e $data/gap-stop ]] || exit 0
            [[ $(date +%H%M) < 1529 ]] || exit 0
            release=graph/codex-sweep12p/${1,,}-release.json
            if [[ -e $release ]]; then
                pin=$(git log --format=%H --diff-filter=A -- "$release")
                stamp=$(git reflog --date=unix --format='%H %gD %gs' origin/pt/codex-sweep12p | awk -v pin="$pin" '$1==pin && /update by push$/ {split($2,x,/[{}]/); print x[2]}')
                if [[ $stamp =~ ^[0-9]+$ ]] && (( $(date +%s) >= stamp + 43 )); then exit 0; fi
            fi
            tools/sweep12p/f1.sh launch "$panel" "$group" "$offset" >"$data/$tag.log" 2>&1
            ssh -o BatchMode=yes -- "$PT_POOL_HOST" "cd ~/pt-data/codex-sweep12p; for i in {1..70}; do if test -f '$tag.exit'; then exit \"\$(cat '$tag.exit')\"; fi; sleep 1; done; exit 124"
            tools/sweep12p/f1.sh fetch "$panel" "$group" "$offset" >>"$data/$tag.log" 2>&1
            tools/cover11/cpu.sh python3 -B -m sweep12p.counters "$panel" "$group" "$offset" --write
            echo "$tag verified"
        done
    done
done
