#!/usr/bin/env bash
# Usage: uso_col_optb_build.sh [-g GSU] [-s LOGIC_INDEX] [-c]
#   -c also sets GlobalSplitUCoalesced false -> true on that solution (variant gsuGc)
#
# Option B scoped device-library build (notes/uso-column-mode.md section 5). CPU only.
# Builds two single-logic-file TensileLite libraries from the uso-column-mode build's generator:
#   control : the shipped gfx1201 GridBased Alik_Bljk HHS ..._SHB_HA_S_SAB_SCD_SAV logic file, unmodified
#   gsuG    : the same file with ONE solution (SolutionIndex S within the file, default 729 =
#             library index 10613, the llama3-8b-down/q 128-token incumbent) changed from
#             GlobalSplitU 1 to G (default 8); everything else held (GSUC stays 0, MultipleBuffer)
# then compares the outputs file by file and copies the extop/transform objects from the full
# build so HIPBLASLT_TENSILE_LIBPATH can point at either directory.
# Inputs are prepared under ~/pt-data/uso-column-mode/optb/lib-{control,gsuG}; outputs go to
# ~/pt-build/uso-column-mode/optb/{control,gsuG}. --keep-build-tmp keeps the assembly for a diff.
set -euo pipefail
G=8; S=729; C=0
while [ $# -gt 0 ]; do
  case "$1" in -g) G="$2"; shift 2 ;; -s) S="$2"; shift 2 ;; -c) C=1; shift ;; *) echo "unknown arg $1" >&2; exit 2 ;; esac
done
here=$(cd "$(dirname "$0")" && pwd)
project=$(cd "$here/../../../projects/hipblaslt" && pwd)
release=$HOME/pt-build/uso-column-mode/release
data=$HOME/pt-data/uso-column-mode/optb
out=$HOME/pt-build/uso-column-mode/optb
REL=src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/gfx1201/GridBased
F=gfx1201_Cijk_Alik_Bljk_HHS_BH_Bias_SHB_HA_S_SAB_SCD_SAV_UserArgs
export PATH="$(echo "$PATH" | tr ':' '\n' | grep -v '^/mnt/c' | tr '\n' ':' | sed 's/:$//')"
mkdir -p "$out"
V="gsu$G"; [ "$C" = 1 ] && V="gsu${G}c"

for v in control "$V"; do
  mkdir -p "$data/lib-$v/$REL"
  cp "$project/library/$REL/$F.yaml" "$data/lib-$v/$REL/"
done
python3 - "$data/lib-$V/$REL/$F.yaml" "$S" "$G" "$C" <<'EOF'
import re, sys
path, s, g, c = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
L = open(path).read().split("\n")
i = [j for j, l in enumerate(L) if re.match(rf"^\s+SolutionIndex: {s}$", l)][0]
a = i
while not L[a].startswith("  - "): a -= 1
b = i
while b + 1 < len(L) and not L[b + 1].startswith("  - ") and not re.match(r"^- ", L[b + 1]): b += 1
n = 0
for j in range(a, b + 1):
    if re.match(r"^\s+GlobalSplitU: 1$", L[j]):
        L[j] = L[j].replace("GlobalSplitU: 1", f"GlobalSplitU: {g}"); n += 1
    elif "SolutionNameMin:" in L[j] and "_GSU1_" in L[j]:
        L[j] = L[j].replace("_GSU1_", f"_GSU{g}_"); n += 1
    elif c and re.match(r"^\s+GlobalSplitUCoalesced: false$", L[j]):
        L[j] = L[j].replace("false", "true"); n += 1
assert n == 2 + c, n
open(path, "w").write("\n".join(L))
print(f"edited solution {s}: GlobalSplitU 1 -> {g}" + (", GlobalSplitUCoalesced -> true" if c else ""))
EOF

gen() {  # libroot outdir
  ( export ROCM_PATH=/opt/rocm PYTHONDONTWRITEBYTECODE=1
    export TENSILELITE_GENERATOR_PYTHON_ROOT=$release/tensilelite-generator/python
    export TENSILELITE_GENERATOR_NATIVE_ROOT=$release/tensilelite/rocisa/rocisa/..
    export PYTHONPATH=$project/tensilelite/scripts/generator-bootstrap:$TENSILELITE_GENERATOR_PYTHON_ROOT:$TENSILELITE_GENERATOR_NATIVE_ROOT
    export LD_LIBRARY_PATH=$release/tensilelite/rocisa/rocisa:$release/tensilelite/rocisa/stinkytofu:$release/origami:$release/tensilelite
    cd "$release/device-library"
    /usr/bin/python3.12 -m tensilelite create-library --architecture=gfx1201 \
      --cxx-compiler=/opt/rocm/bin/amdclang++ --jobs=12 --keep-build-tmp \
      "--logic-filter=gfx1201/GridBased/$F" --disable-asm-comments "$1" "$2" HIP ) > "$2.log" 2>&1 \
    || { tail -30 "$2.log"; exit 1; }
}
for v in control "$V"; do
  rm -rf "${out:?}/$v"
  gen "$data/lib-$v" "$out/$v"
  cp "$release/Tensile/library/gfx1201/"{extop_gfx1201.co,hipblasltExtOpLibrary_gfx1201.dat.zlib,hipblasltTransform_gfx1201.hsaco} \
     "$out/$v/library/gfx1201/" 2>/dev/null || true
done
echo "== compare control vs $V (library/gfx1201)"
( cd "$out/control/library/gfx1201" && for f in *; do
    if cmp -s "$f" "$out/$V/library/gfx1201/$f"; then echo "same $f"; else echo "DIFF $f"; fi; done )
echo "== assembly/object files only in one side or differing (build tmp)"
# build_tmp/CONTROL vs build_tmp/GSU<G>: compare one level down, or diff stops at the unlike names.
diff -rq "$out"/control/build_tmp/* "$out/$V"/build_tmp/* -x "*.log" | head -20 || true
echo "($(find "$out/control/build_tmp" -name "*.s" | wc -l) .s files compared)"
