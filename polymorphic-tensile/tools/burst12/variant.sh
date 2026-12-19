#!/bin/bash
# Usage: ptslurm submit gfx1201 r12-variant2 --nogpu -- bash ../../stage/variant2.sh
set -euo pipefail
umask 077
[[ $SLURM_JOB_NAME == pt-r12-variant2 && $PT_CPU_ONLY:$HIP_VISIBLE_DEVICES:$ROCR_VISIBLE_DEVICES == 1:-1: ]]
root=$HOME/pt-data/codex-burst12
old=$HOME/pt-data/codex-burst11
job=$PWD
cd "$root"
echo 'ac55e4cfc375c57255f43252ab9ca651a2f1970c8cc1908d638e0af8ce8e19a7  kit/events.cpp' | sha256sum -c -
echo 'f0c53d2cfa005fc9047c9b51d3e88041e38e432cfc001d1a44789c74880c0f66  kit/staging.hpp' | sha256sum -c -
mkdir variant2
sed -e '/^        if(tag == "G")$/,/^        else$/d' kit/staging.hpp >variant2/staging.hpp
if grep -Fq 'hipModuleLoad' variant2/staging.hpp; then exit 2; fi
grep -Fq 'require(filename == "-" && image == "-", "unrequested module")' variant2/staging.hpp
sed -e 's/0x08010001, traversal, traversal | 16U/0x08010001, 0x08010002, 0x08010004/' \
    -e 's/bool(trial.module) == (arm == 2)/!trial.module/' \
    -e '/^        if(arm >= 2)$/,+1d' -e '/^                if(arm >= 2)$/,/^                }$/d' \
    kit/events.cpp >variant2/events.cpp
cmp variant/events.cpp variant2/events.cpp
if grep -E 'trials\[2\]|arm >= 2|traversal \|' variant2/events.cpp; then exit 2; fi
grep -Fq '0x08010002, 0x08010004' variant2/events.cpp
export LD_LIBRARY_PATH="$root/build-gfx1201/library:$root/build-gfx1201/tensilelite:$LD_LIBRARY_PATH"
hipcc -O2 -std=c++17 --offload-arch=gfx1201 -DROCM_USE_FLOAT16 \
    -I "$old/src-gfx1201/projects/hipblaslt/library/include" -I "$old/build-gfx1201/library/include" -I "$ROCM_PATH/include" \
    variant2/events.cpp -L "$root/build-gfx1201/library" -lhipblaslt -ldl -lcrypto -o variant2/pt9events
ldd -r variant2/pt9events > "$job/variant.links"
if grep -E 'not found|undefined symbol' "$job/variant.links"; then exit 3; fi
cp variant2/{events.cpp,staging.hpp} "$job/"
sha256sum variant2/{events.cpp,staging.hpp,pt9events} stage/variant2.sh >"$job/variant.sha256"
