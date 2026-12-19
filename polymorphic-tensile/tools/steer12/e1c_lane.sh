#!/usr/bin/env bash
# Usage (on the pool host, under the pool's per-GPU lock): ptpool.sh run N bash e1c_lane.sh N
# One E1c lane (steering S62): runs Track C's frozen driver over rows index = N mod 8 in roster order. The driver
# checks PT_GPU, HIP_VISIBLE_DEVICES, the lock on fd 9, the HOLD path and the pinned preflight; exits 0 (all rows
# terminal and accepted), 4 (some refusal), 75 (HOLD at a row boundary) or 2/5 (input or consistency failure).
set -euo pipefail
umask 077
lane=$1
[[ $lane =~ ^[0-7]$ && ${PT_GPU:-} == "$lane" && ${HIP_VISIBLE_DEVICES:-} == "$lane" ]] || exit 2
cd "$HOME/pt-data/claude-steer-12/e1c"
exec env PYTHONPATH=src/projects/hipblaslt/utilities python3 -B src/polymorphic-tensile/sessions/codex-p13-cli/e1c.py \
    verify --lane "$lane/8" --freeze e1b-freeze.json --bench-input bench.json --meta meta-launch.json \
    --preflight preflight.json --preflight-sha256 45dd0e50317a9bac5617223566f65ae39fa4694e5c3438001888fdaef9c80d0e \
    --hold-file "$HOME/pt-locks/pool/HOLD" --checkpoint-dir run
