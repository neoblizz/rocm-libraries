#!/usr/bin/env bash
# Usage: PT_POOL_HOST=... tools/sweep12p/chunk.sh blind|timed P01 [attempt]
set -euo pipefail
cd "$(dirname "$0")/../.."
[[ $1 =~ ^(blind|timed)$ && $2 =~ ^(SG2|P[0-9]{2,3})$ && ${3:-1} =~ ^[1-9][0-9]*$ ]]
data="$HOME/pt-data/codex-sweep12p"
tag="${2,,}-$1${3:-1}"
remote=(ssh -o BatchMode=yes -- "${PT_POOL_HOST:?set primary pool alias}")
if [[ $2 == P17 || $2 == P19 || $2 == P20 ]]; then
    tools/cover11/cpu.sh python3 -B tools/sweep12p/receipt.py check-priority
    if [[ $2 == P19 || $2 == P20 ]]; then
        git cat-file -e origin/pt/codex-sweep12p:polymorphic-tensile/graph/codex-sweep12p/p17-score.json
    fi
fi
if [[ $1 == timed ]]; then
    seal=$(git log --diff-filter=A --format=%H -- "graph/codex-sweep12p/${2,,}-release.json")
    [[ $seal =~ ^[0-9a-f]{40}$ ]]
    stamp=$(git reflog --date=unix --format='%H %gD %gs' origin/pt/codex-sweep12p | awk -v pin="$seal" '$1==pin && /update by push$/ {split($2,x,/[{}]/); print x[2]}')
    [[ $stamp =~ ^[0-9]+$ ]]
    delay=$((stamp + 62 - $(date +%s)))
    if ((delay > 0)); then sleep "$delay"; fi
    if [[ $2 == SG2 || $2 == P18 || $2 == P17 || $2 == P19 || $2 == P20 ]]; then
        clock=$("${remote[@]}" 'date +%s')
        delay=$((stamp + 62 - clock))
        if ((delay > 0)); then sleep "$delay"; fi
        (( $("${remote[@]}" 'date +%s') >= stamp + 60 ))
    fi
else
    git fetch -q origin
    tools/cover11/cpu.sh python3 -B -m sweep12p.register "$2" --check
fi
if [[ $2 == P19 || $2 == P17 || $2 == P20 ]]; then
    (( $(date +%s) < $(date -d '2026-12-18 15:00:00 -0800' +%s) ))
fi
"${remote[@]}" 'test ! -e ~/pt-locks/pool/HOLD && test $(df -Pk ~ | awk "END{print \$4}") -ge 4194304 && /opt/rocm/bin/rocm-smi --showuse | grep "GPU use"'
tools/eval12/transfer.sh launch "$1" "$2" "${3:-1}"
"${remote[@]}" "cd pt-data/codex-sweep12p; for i in {1..165}; do if test -f '$tag.exit'; then exit \"\$(cat '$tag.exit')\"; fi; sleep 2; done; exit 124"
tools/eval12/transfer.sh fetch "$1" "$2" "${3:-1}"
if [[ $1 == blind ]]; then
    tools/cover11/cpu.sh python3 -B -m eval12.pool audit "$2" "$data/$tag" --write
else
    tools/sweep12p/mask.sh python3 -B -m eval12.audit seal "$2" "$data/$tag"
fi
