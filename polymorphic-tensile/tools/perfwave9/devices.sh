#!/usr/bin/env bash
# Usage: tools/perfwave9/devices.sh EMPTY_DIR GENERATOR_BUILD [JOBS]
set -euo pipefail
script=$(dirname "$0")/../steer8/build_libs.sh
sed -e 's/for t in BBS HSS BSS/for t in S_MX_B/' -e 's/${t}_BH_Bias/${t}_Bias/' "$script" | bash -s -- "$@"
