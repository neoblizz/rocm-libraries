#!/usr/bin/env bash
# Usage: tools/sign12/cpu.sh pricing PLAN KERNELS PACKETS --power-cap-w 750 --cus 304 | test | smoke
set -euo pipefail
cd "$(dirname "$0")/../.."
module=${1:?pricing, test, smoke, score or proof}
shift
case $module in
    smoke) exec tools/model12/cpu.sh smoke ;;
    test) exec tools/cover11/cpu.sh python3 -B -m pytest -q -p no:cacheprovider tools/sign12 "$@" ;;
    pricing|score|proof) exec tools/cover11/cpu.sh python3 -B -m "sign12.$module" "$@" ;;
    *) exit 2 ;;
esac
