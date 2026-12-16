#!/usr/bin/env bash
# Resolves the section-6 discrepancy: both arms use the POLICY filter (so each runs the kernel the
# heuristic actually wants at that M, not a kernel pinned from M=512), and only --uso differs.
set -uo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR/../.."
LOCK=orchestration/gpu-lock.sh
D=$HOME/pt-data/batch-invariance
export HARNESS=$D/invariance_harness_v2
# wait for the main driver to finish so we do not fight it for the lock
while pgrep -f run_remaining.sh >/dev/null; do sleep 60; done
for i in $(seq 1 40); do
  out=$("$LOCK" -w 7200 bash bench/gfx1201/arm_ab.sh -o "$D/ab_uso_policy.csv" \
        -A "--policy --uso 0" -B "--policy --uso 1" -N policy_uso_off -M policy_uso_on \
        -m "16 17 100 128 512" -r 3 -i 10 -n 10 2>&1 | tail -1) || true
  echo "$out"
  case "$out" in *"0 new ABBA cells"*) break ;; *"Refusing to start"*) sleep 60 ;; esac
done
echo "uso-on-policy-kernel A/B done: $(wc -l < "$D/ab_uso_policy.csv" 2>/dev/null || echo 0) rows"
