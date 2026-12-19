#!/bin/bash
# Usage: ptslurm submit gfx1201 r12-stage --nogpu -- bash ../../stage/stage.sh
set -euo pipefail
umask 077
[[ $SLURM_JOB_NAME == pt-r12-stage && $PT_CPU_ONLY:$HIP_VISIBLE_DEVICES:$ROCR_VISIBLE_DEVICES == 1:-1: ]]
root=$HOME/pt-data/codex-burst12
old=$HOME/pt-data/codex-burst11
test "$PWD" = "$root/jobs/r12-stage"
cd "$root"
echo 'c2d9ec8b786995c3464b89aadc19c2b8ac3594d811514309b4baef03f0631e56  stage/aql.deb' | sha256sum -c -
mkdir aql build-gfx1201
dpkg-deb -x stage/aql.deb aql
for library in library/libhipblaslt tensilelite/libtensilelite-host; do
    mkdir "build-gfx1201/${library%/*}"
    cp -a "$old/build-gfx1201/$library".so* "build-gfx1201/${library%/*}/"
done
cp -a "$old/kit" .
(cd kit && sha256sum --quiet -c SHA256SUMS)
sha256sum aql/opt/rocm-7.1.0/lib/libhsa-amd-aqlprofile64.so.1 build-gfx1201/*/lib*.so \
    kit/{events.cpp,staging.hpp,pt9events,SHA256SUMS} stage/{w.py,stage.sh} > jobs/r12-stage/kit.sha256
ldd "$ROCM_PATH/lib/librocprofiler-sdk.so" >jobs/r12-stage/sdk.links
! grep -F 'not found' jobs/r12-stage/sdk.links
