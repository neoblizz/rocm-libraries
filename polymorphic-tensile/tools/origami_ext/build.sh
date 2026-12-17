#!/usr/bin/env bash
# Usage: bash polymorphic-tensile/tools/origami_ext/build.sh [fresh-directory]
set -euo pipefail
dest=${1:-"$HOME/pt-data/codex-origami-ext/model"}
version=371a329f7b60774e6f71a7dd1459b8ef8b9a6f05
recipe=$(git show 11dcdbbaeb1:polymorphic-tensile/tools/graph_origami/build.sh)
[[ $(printf '%s\n' "$recipe" | sha256sum | cut -d' ' -f1) == ee4251a89c8f28b04dcc88e22c4cc1ca8c1b926a7720b2447fe8b69672bdfc3f ]]
recipe=${recipe/rev=e10dc9621408af189cd337e3bd4980067c103ba5/rev=$version}
bash -c "$recipe" "$0" "$dest"
