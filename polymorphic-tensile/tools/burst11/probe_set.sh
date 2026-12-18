#!/bin/bash
# Usage: bash probe_set.sh build a abi1 abi2v abi2i abi2g add g1 | check A L3 L4 L5 L6 L7 (ptslurm --nogpu).
set -euo pipefail
[[ $SLURM_JOB_NAME == pt-* && $PT_CPU_ONLY == 1 && $HIP_VISIBLE_DEVICES == -1 && -z $ROCR_VISIBLE_DEVICES ]]
script=$(realpath "$(dirname "$0")/probes.sh")
action=$1
shift
[[ $action == build || $action == check ]]
(( $# > 0 && $# <= SLURM_CPUS_PER_TASK ))
declare -A tasks=()
for name; do
    [[ $name =~ ^[A-Za-z0-9]+$ && ! -v tasks[$name] ]]
    df -B1G --output=avail .
    test "$(df -B1 --output=avail . | tail -1)" -ge 4294967296
    bash "$script" "$action" "$name" > "$PT_JOB_DIR/$action-$name.log" 2>&1 &
    tasks[$name]=$!
done
status=0
for name; do
    if wait "${tasks[$name]}"; then
        echo "passed $action $name"
    else
        echo "failed $action $name" >&2
        status=1
    fi
done
exit "$status"
