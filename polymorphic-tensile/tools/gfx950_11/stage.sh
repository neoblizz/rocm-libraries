#!/usr/bin/env bash
# Usage: PT_SLURM_HOST=<private> bash tools/gfx950_11/stage.sh [ga4] (from polymorphic-tensile)
set -euo pipefail
umask 077
prefix=pt-data/codex-gfx950-11
out=$HOME/$prefix/bundle
branch=origin/pt/codex-gfx950-11
pin=18690473d08b6db1a447c3fd026b179f5013c3af
source_root=$(git rev-parse --show-toplevel)
logic=projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full
case ${1:-build} in
    build)
        file=gfx950/gfx950/GridBased/gfx950_Cijk_Ailk_Bjlk_BBS_BH_Bias_BiasSrcB_SAV_UserArgs.yaml
        digest=7bb03c3ab3304a807a4a92afe83c43dc4bf7b9249684f9f12ef1dc279b193f57
        reserved=reserved.json ;;
    ga4)
        file=gfx950/gfx950/GridBased/gfx950_Cijk_Ailk_Bjlk_I8II_BH_UserArgs.yaml
        digest=9617df746caf8a675731d51aa2feddefa0df3e7d06ba6aec33493cb4371dc672
        reserved=ga4-reserved.json ;;
    *) exit 2 ;;
esac
df -B1G --output=avail /
(( $(df -B1 --output=avail / | tail -1) >= 50 * 1024**3 ))
test "$(git rev-parse HEAD)" = "$(git rev-parse "$branch")"
git diff --exit-code --quiet HEAD -- tools/gfx950_11 graph/gfx950-11 tools/cover11
mkdir -p "$out"
if [[ ! -f $out/DEPS ]]; then bash tools/gfx950_11/deps.sh; fi
(cd "$out" && sha256sum --status -c DEPS)
if [[ ! -f $out/source.tar.gz ]]; then
    git -C "$source_root" archive "$pin" CMakeLists.txt CMakePresets.json cmake \
        projects/hipblas-common projects/hipblaslt shared/hostnumerics shared/mxdatagenerator \
        shared/origami shared/stinkytofu ":!$logic" ':!projects/hipblaslt/tensilelite/tests' | gzip -1 > "$out/source.tar.gz.tmp"
    mv "$out/source.tar.gz.tmp" "$out/source.tar.gz"
fi
git -C "$source_root" show "$pin:$logic/$file" >"$out/logic.yaml"
test "$(sha256sum "$out/logic.yaml" | cut -d' ' -f1)" = "$digest"
cp "graph/gfx950-11/$reserved" "$out/reserved.json"
cp tools/gfx950_11/{build.sh,pack.py} "$out/"
kit=$(mktemp -d "$HOME/$prefix/kit.XXXXXXXX")
trap 'rm -rf "$kit"' EXIT
tools/cover11/prepare.sh "$kit/abi2g" abi2g >/dev/null
sed 's/gfx942, 304, "gfx942"/gfx950, 256, "gfx950", 0x75a3/' "$kit/abi2g/pack.cpp" > "$out/pack.cpp"
sed -e 's/gfx942/gfx950/' -e 's/ORIGAMI_ENABLE_OLC=1/ORIGAMI_ENABLE_OLC=0/' "$kit/abi2g/pack.sh" > "$out/pack.sh"
sed -e 's/"gfx942"/"gfx950"/' -e 's/multiProcessorCount == 304/multiProcessorCount == 256/' \
    "$kit/abi2g/probe.cpp" > "$out/probe.cpp"
grep -q 'gfx950, 256, "gfx950", 0x75a3' "$out/pack.cpp"
grep -q 'multiProcessorCount == 256' "$out/probe.cpp"
if [[ $reserved == ga4-reserved.json ]]; then
    cp tools/gfx950_11/sk.cpp "$out/pack.cpp"
    sed -i 's@-ltensilelite-host @-ltensilelite-host -L"$build/origami" -lorigami @' "$out/pack.sh"
fi
git rev-parse HEAD > "$out/tools.commit"
echo "$pin" > "$out/stack.commit"
echo "${file%.yaml}" > "$out/filter"
(cd "$out" && sha256sum source.tar.gz logic.yaml pack.py pack.cpp pack.sh probe.cpp build.sh reserved.json \
    tools.commit stack.commit filter DEPS > SHA256SUMS)
(( $(du -sb "$HOME/$prefix" | cut -f1) < 1000000000 ))
echo "bundle $(sha256sum "$out/SHA256SUMS" | cut -d' ' -f1)"
if [[ ${PT_STAGE_ONLY:-0} != 1 ]]; then
    ssh -o BatchMode=yes -o ConnectTimeout=15 -- "${PT_SLURM_HOST:?private login required}" \
        "set -eu; umask 077; test -z \"\$(squeue --me --states=PENDING,RUNNING -h -o '%j' | grep '^pt-p5-' || :)\"; mkdir -p $prefix/bundle"
    rsync -a -e 'ssh -o BatchMode=yes' -- "$out/" "$PT_SLURM_HOST:$prefix/bundle/"
fi
