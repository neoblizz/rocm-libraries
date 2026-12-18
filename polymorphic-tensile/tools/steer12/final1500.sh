#!/usr/bin/env bash
# Steering's 15:00 replays of the decisive phase-12 contrasts (D19 pool and Slurm node, D28, D28b, D29b), each
# exactly as preregistered (S18/S21 D19, S28 D28, S30-S31 D28b, S35-S38 D29b). CPU only; reads git objects only.
# Usage, from polymorphic-tensile/: tools/steer12/final1500.sh POOL_REF SLURM_REF
#   POOL_REF / SLURM_REF: the last confirmed sweep12p / sweep12s publications at or before 15:00 PST (commit ids).
# The batch lists below are the eligible revealed batches; a batch published by the cutoff but missing here must be
# added before the run (the script refuses if a listed label file is absent at the given ref).
set -euo pipefail
cd "$(dirname "$0")/../.."
pool=${1:?POOL_REF}; slurm=${2:?SLURM_REF}
pool_batches=p01,p02,p03,p04,p05,p06,p07,p08,p09,p10,p11,p12,p13,p14,p15,p16
slurm_d19=s01,s02,s03,s04,s05,s06
for b in ${pool_batches//,/ }; do git cat-file -e "$pool:polymorphic-tensile/graph/codex-sweep12p/$b-labels.jsonl"; done
for b in s01 s02 s03 s04 s05 s06 s08 s09; do git cat-file -e "$slurm:polymorphic-tensile/graph/codex-sweep12s/$b-labels.jsonl"; done
echo "pool $(git rev-parse --short=11 "$pool")  slurm $(git rev-parse --short=11 "$slurm")"
echo "== D19 pool (seed 12199)"
python3 -B tools/steer12/panel_replay.py "$pool" graph/codex-sweep12p "$pool_batches" F2+GA3 Fp8 --seed 12199 --need \
    --release-min D19_s_f0_cycles=262144 --plan-select scale_ab=Scalar ga=3 natural=1 parts=2 wire=x1 | tail -n 2
echo "== D19 Slurm node (seed 12299)"
python3 -B tools/steer12/panel_replay.py "$slurm" graph/codex-sweep12s "$slurm_d19" F2+GA3 Fp8 --seed 12299 --prices --need \
    --sf0-min 262144 --plan-select scale_ab=Scalar ga=3 natural=1 parts=2 | tail -n 2
echo "== D28 (seed 12298)"
python3 -B tools/steer12/panel_replay.py "$slurm" graph/codex-sweep12s s06 F2+GA3 P1 --seed 12298 --prices --need \
    --plan-select wire=x1 ga=2 natural=1 parts=2 scale_ab=Scalar | tail -n 2
echo "== D28b (seed 12296)"
python3 -B tools/steer12/panel_replay.py "$slurm" graph/codex-sweep12s s08,s09 F2+GA3+fabric F2+GA3 --seed 12296 --prices --need \
    --plan-select wire=x3f ga=2 natural=1 parts=2 release=Single out=f32 | tail -n 2
echo "== D29b (alternate node S05, S06, S08, S09)"
python3 -B tools/steer12/screen_test.py "$slurm" --additions graph/codex-sweep12s/s05-labels.jsonl \
    graph/codex-sweep12s/s06-labels.jsonl graph/codex-sweep12s/s08-labels.jsonl graph/codex-sweep12s/s09-labels.jsonl
