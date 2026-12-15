#!/usr/bin/env bash
# Usage: run_e2.sh [N_BATCHES] [BATCH_SECONDS] [GAP_SECONDS]
#
# Drives the E2 sweep in short, lock-releasing batches. Resumable: su0_sweep.py skips every
# (job, repeat) already in the results CSV, so stopping between or during batches loses at most
# the run in flight.
#
# Duty cycle matters on this box. `flock` is not FIFO-fair, so a long batch with a token gap can
# starve a sibling session that is also waiting on ~/pt-locks/gpu-local.lock -- observed during
# this session: a concurrent `batch-invariance` run sat blocked behind 500 s batches separated by
# only 15 s. The defaults below (300 s held, 60 s released) keep this session's share reasonable
# while still amortising process startup.
#
# Do NOT run a CPU-heavy build at the same time: the benchmark shapes here are small (many run in
# 15-30 us) and host-side launch overhead dominates them, so build load cut throughput by ~6x when
# the two were run together. A/B *deltas* survive it (the repeats are ABBA-interleaved, so both
# arms see the same conditions), but throughput and the noise floor do not.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
N=${1:-8}; SECS=${2:-300}; GAP=${3:-60}
JOBS=${JOBS:-$HOME/pt-data/su0-retune/e2/jobs_e2.csv}
OUT=${OUT:-$HOME/pt-data/su0-retune/e2/results_e2.csv}
TOTAL=$(( ($(wc -l < "$JOBS") - 1) * 3 ))
for i in $(seq 1 "$N"); do
  echo "=== batch $i/$N ($(date +%H:%M:%S)) ==="
  orchestration/gpu-lock.sh -w 3000 python3 -I bench/gfx1201/su0_sweep.py \
    --jobs "$JOBS" --out "$OUT" --repeats 3 --max-seconds "$SECS" 2>&1 | tail -2
  R=$(( $(wc -l < "$OUT") - 1 ))
  echo "rows: $R / $TOTAL"
  [ "$R" -ge "$TOTAL" ] && { echo "E2 COMPLETE"; exit 0; }
  python3 -c "import time;time.sleep($GAP)"   # hand the lock to any waiting session
done
