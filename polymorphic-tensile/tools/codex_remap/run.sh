#!/usr/bin/env bash
# Usage: run.sh verify|bench|confirm [q128|down128|gate128|gate512 ...] (locks per problem)
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
action=${1:?expected verify, bench or confirm}
shift
[[ $action == verify || $action == bench || $action == confirm ]]
if [[ $action == confirm ]] && (($# == 0)); then set -- q128 gate128; fi
if (($# == 0)); then set -- q128 down128 gate128 gate512; fi
export PYTHONDONTWRITEBYTECODE=1
"$here/panels.py" check > "$HOME/pt-data/codex-remap/compare.log"
for case_name in "$@"; do
    "$here/locked.sh" "$here/experiment.py" "$action" "$case_name"
done
