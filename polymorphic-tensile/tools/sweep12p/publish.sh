#!/usr/bin/env bash
# Usage: tools/sweep12p/publish.sh P03 freeze 'P03 timed; P04 blind next.'
set -euo pipefail
cd "$(dirname "$0")/../.."
[[ $(git branch --show-current) == pt/codex-sweep12p && $1 =~ ^(SG2|P[0-9]{2,3})$ ]]
git diff --cached --quiet
session=sessions/codex-sweep12p
tail -1 "$session/ORCHESTRATOR.md"
panel=$1
step=$2
base=graph/codex-sweep12p/${panel,,}
edit=graph/edits/codex-sweep12p-${panel,,}.json
case $step in
register)
    exec 9>"$HOME/pt-locks/sweep12-register.lock"
    flock 9
    git fetch -q origin
    git merge-base --is-ancestor HEAD origin/pt/codex-sweep12p
    tools/sweep12p/mask.sh python3 -B -m sweep12p.register "$panel" --write
    git add "$base"-{plan,jobs,kernels,screen}.json "$base"-packets.tsv ;;
gate) git add "$base"-gate.json ;;
freeze)
    orchestration/bin/ptq freeze "$base"-release.json
    git add "$base"-{prices,release}.json "$edit" orchestration/ledger/frozen.json ;;
seal) git add "$base"-commitment.json ;;
reveal)
    tools/sweep12p/mask.sh python3 -B -m eval12.audit reveal "$panel" "$HOME/pt-data/codex-sweep12p/${panel,,}-timed${4:-1}"
    tools/cover11/cpu.sh python3 -B -m eval12.score "$panel" --write
    git add "$base"-{reveal,trace,score}.json "$base"-labels.jsonl "$edit" orchestration/ledger/ledger.jsonl
    git commit -qm "Reveal $panel after canonical label commitment and score paired first passes"
    tools/cover11/cpu.sh python3 -B -m eval12.coverage --sweep12p --write
    git add graph/codex-sweep12p/coverage.json ;;
*) exit 2 ;;
esac
tools/cover11/cpu.sh python3 -B tools/sweep12p/receipt.py "$panel" "$step" "$3"
git add notes/codex-sweep12p.md "$session/STATUS.md"
git commit -qm "Pool $panel $step: $3"
git pull --rebase -q origin pt/codex-sweep12p
git push -qu origin pt/codex-sweep12p
git reflog -1 --date=iso-strict origin/pt/codex-sweep12p
