#!/bin/bash
# Usage: staged by sweep12s.transport; PT_GPU=N eqprobe.sh gate|measure
set -euo pipefail
case $PT_GPU in
    [0-3]) abi=abi3f ;;
    [4-7]) abi=abi3s ;;
    *) exit 2 ;;
esac
exec "${PT_PERFWAVE_INPUTS%/inputs}/$abi/probe" "$@"
