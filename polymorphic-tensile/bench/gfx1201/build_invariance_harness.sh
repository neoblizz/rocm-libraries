#!/usr/bin/env bash
# Usage: build_invariance_harness.sh [-o OUT_BIN]
#
# Compiles bench/gfx1201/invariance_harness.cpp against the shared read-only baseline build
# (~/pt-build/gfx1201/release). CPU-only: no GPU lock needed. See notes/baseline-gfx1201.md for
# why -DROCM_USE_FLOAT16 and hipcc (not amdclang++) are required.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BUILD_DIR="${BUILD_DIR:-$HOME/pt-build/gfx1201/release}"
ROCM_PATH="${ROCM_PATH:-/opt/rocm}"
OUT_BIN="${OUT_BIN:-$HOME/pt-data/batch-invariance/invariance_harness}"

while [ $# -gt 0 ]; do
  case "$1" in
    -o) OUT_BIN="$2"; shift 2 ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done

mkdir -p "$(dirname "$OUT_BIN")"
HIPBLASLT_INCLUDE="$SCRIPT_DIR/../../../projects/hipblaslt/library/include"

LIBHIPBLASLT=$(find "$BUILD_DIR" -maxdepth 4 -name 'libhipblaslt.so*' 2>/dev/null | head -1)
if [ -z "$LIBHIPBLASLT" ]; then
  echo "could not find libhipblaslt.so under $BUILD_DIR" >&2
  exit 1
fi
LIBDIR=$(dirname "$LIBHIPBLASLT")

# Strip WSL /mnt/c entries: they contain unescaped parens that break generated sh recipes and
# can confuse the toolchain driver (notes/baseline-gfx1201.md, "WSL PATH must be sanitized").
export PATH="$(echo "$PATH" | tr ':' '\n' | grep -v '^/mnt/c' | tr '\n' ':' | sed 's/:$//')"

echo "Compiling invariance_harness against $LIBDIR -> $OUT_BIN"
"$ROCM_PATH/bin/hipcc" -std=c++17 -O2 -DROCM_USE_FLOAT16 \
  -I"$HIPBLASLT_INCLUDE" -I"$ROCM_PATH/include" \
  "$SCRIPT_DIR/invariance_harness.cpp" -o "$OUT_BIN" \
  -fopenmp \
  -L"$LIBDIR" -lhipblaslt -Wl,-rpath,"$LIBDIR" \
  --offload-arch=gfx1201
echo "OK: $OUT_BIN"
