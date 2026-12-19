#!/bin/bash
# Usage: bash tools/burst12/render95.sh EMPTY_DIRECTORY (CPU-only, generates sources)
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
cd "$here/../.."
output=$(realpath "$1")
bash tools/perfwave9/build.sh prepare "$output"
cp tools/sk11/pack.cpp "$output/"
cp "$HOME/pt-data/codex-gfx950-11/bundle/pack.sh" "$output/compile.sh"
cp "$here/pack.sh" "$output/pack.sh"
cd "$output"
echo 'ba080bbec5f011256a2822efb949093d3ce8f94cd07a92a3069139347522b731  compile.sh' | sha256sum -c -
echo '8fa1a46908b03e290d03f300ec6e8e6ef550329fea31e7863258dd5c917f6e51  pack.cpp' | sha256sum -c -
echo 'f59d0dc0c742ec3f2db67283c154988d4738fd4da587a3f5d9d43b3acaf07795  probe.cpp' | sha256sum -c -
patch --batch --fuzz=0 -p1 <"$here/pack95.patch"
patch --batch --fuzz=0 -p1 <"$here/probe95.patch"
sha256sum pack.cpp probe.cpp compile.sh pack.sh > sources.sha256
