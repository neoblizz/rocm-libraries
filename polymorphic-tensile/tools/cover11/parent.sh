#!/usr/bin/env bash
# Usage: tools/cover11/cpu.sh tools/cover11/parent.sh  (L2 decoder and price-source check)
set -euo pipefail
test /dev/dxg -ef /dev/null
scratch=$(mktemp -d)
trap 'rm -r -- "$scratch"' EXIT
git -C .. archive HEAD:polymorphic-tensile/tools eval10 | tar -xC "$scratch"
git -C .. archive 71433c1df17:polymorphic-tensile/tools eval10/{panel,strata}.py perfwave9 | tar -xC "$scratch"
git -C .. show 02708b6eb3b:polymorphic-tensile/tools/perfwave9/inventory.py > "$scratch/eval10/eq_inventory.py"
touch "$scratch"/{eval10,perfwave9}/__init__.py
PYTHONPATH="$scratch:$PYTHONPATH" python3 -B -m ga3_10.replicate --check
