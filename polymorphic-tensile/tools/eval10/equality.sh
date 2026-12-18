#!/usr/bin/env bash
# Usage: tools/eval10/equality.sh EMPTY_DIR GENERATOR_BUILD [JOBS]
set -euo pipefail
builder=$(dirname "$0")/../steer8/build_libs.sh
sed -e 's@^family=aquavanjaram/gfx942/GridBased$@family=aquavanjaram/gfx942/Equality@' \
    -e '/^for t in BBS HSS BSS; do$/,/^done$/c\
files=("$source_root/$logic/$family/"aquavanjaram_Cijk_*_{HHS_BH,BBS_BH,S_MX_B}_Bias_HAS_SAV_UserArgs.yaml)\
files+=("$source_root/$logic/$family/"aquavanjaram_Cijk_*_BBS_BH_BiasSB_HAS_SAV_UserArgs.yaml)\
[[ ${#files[@]} == 10 ]]\
cp "${files[@]}" "library/$family/"' "$builder" | bash -s -- "$@"
