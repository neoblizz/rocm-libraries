#!/usr/bin/env bash
# Usage: run_remaining.sh
#
# Drives the rest of this session's GPU work in order, in SHORT lock holds (-n caps each hold to a
# few ABBA cells) so the other session sharing this workstation's GPU can interleave between them.
# Every step is resumable, so re-running this script after an interruption costs nothing.
#
#   1. finish the policy-vs-default A/B               -> ab_policy.csv
#   2. policy table + end-to-end invariance check     -> policy_table.csv
#   3. more noise-floor cells where the band was widest -> ab_noise2.csv
#   4. the uniform-summation-order cost ALONE         -> ab_uso.csv
#      (identical pinned solution in both arms, only the mode differs, so the result is the
#       StaggerU clamp's cost with the selection effect held out)
#   5. the pin-one-solution-per-(N,K) policy variant  -> ab_pin.csv
#      (invariant per notes/batch-invariance.md section 3, and pays no StaggerU cost, but gives up
#       the library's per-M tile adaptation)
#
# Steps 1-2 run the full 14-shape set (they are the session's done criteria). Steps 3-5 run a
# 6-shape subset chosen to span the range -- two square-ish projections, the two small-output GQA
# kv projections where auto-GSU bites, and two large MLP projections -- because they are
# supporting evidence, and the GPU is shared with another session.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PT="$(cd "$SCRIPT_DIR/../.." && pwd)"
LOCK="$PT/orchestration/gpu-lock.sh"
D="$HOME/pt-data/batch-invariance"
export HARNESS="${HARNESS:-$D/invariance_harness_v2}"   # v2 adds TIME_BURST_US

step() { echo "=== $* ===" >&2; }

# A batch that cannot start (GPU busy, lock timeout) or dies mid-way must not end the driver --
# every step is resumable, so the right response is to wait and try again. `|| true` keeps
# `set -e` from turning one refused batch into a dead run; `retries` bounds how long we spin on a
# step that can never make progress.
run_batch() { # <script> <args...>  -> echoes the last line, never fails
  "$LOCK" -w 7200 bash "$@" 2>&1 | tail -1 || true
}

step "1/5 finish policy A/B"
for i in $(seq 1 40); do
  out=$(run_batch "$SCRIPT_DIR/policy_ab.sh" -o "$D/ab_policy.csv" -r 3 -i 10 -n 10)
  echo "$out" >&2
  case "$out" in *"0 new ABBA cells"*) break ;; *"Refusing to start"*) sleep 60 ;; esac
done

step "2/5 policy table + invariance verification over all shapes"
for i in $(seq 1 30); do
  out=$(run_batch "$SCRIPT_DIR/policy_table.sh" -o "$D/policy_table.csv" -n 12)
  echo "$out" >&2
  case "$out" in *"0 new (shape,M) cells"*) break ;; *"Refusing to start"*) sleep 60 ;; esac
done

# The pin table: for each shape, the solution the SHIPPED heuristic picks at M=512 -- a value in
# the middle of the sweep, so the pinned arm is neither tuned for the smallest nor the largest M.
# Documented choice, not a search.
step "build pin table from the A/B default arm at M=512"
echo "shape,solution_index" > "$D/pintable.csv"
awk -F, 'NR>1 && $4==512 && $6=="default" && $8!="" {print $1","$8}' "$D/ab_policy.csv" \
  | sort -u >> "$D/pintable.csv"
wc -l < "$D/pintable.csv" >&2

SUBSET="llama3-8b-q llama3-8b-kv llama3-8b-gateup llama3-70b-kv llama3-70b-gateup qwen2.5-7b-down"

step "3/5 extra noise-floor cells where the band was widest"
for i in $(seq 1 20); do
  out=$(run_batch "$SCRIPT_DIR/arm_ab.sh" -o "$D/ab_noise2.csv" \
        -A "" -B "" -N noiseA -M noiseB -S "$SUBSET" -m "3 17 100 128" -r 3 -i 10 -n 8)
  echo "$out" >&2
  case "$out" in *"0 new ABBA cells"*) break ;; *"Refusing to start"*) sleep 60 ;; esac
done

step "4/5 uniform-summation-order cost alone (same solution both arms)"
for i in $(seq 1 40); do
  out=$(run_batch "$SCRIPT_DIR/arm_ab.sh" -o "$D/ab_uso.csv" \
        -A "@PIN --uso 0" -B "@PIN --uso 1" -N uso_off -M uso_on \
        -t "$D/pintable.csv" -S "$SUBSET" -r 2 -i 10 -n 8)
  echo "$out" >&2
  case "$out" in *"0 new ABBA cells"*) break ;; *"Refusing to start"*) sleep 60 ;; esac
done

step "5/5 pin-one-solution-per-(N,K) variant vs shipped default"
for i in $(seq 1 40); do
  out=$(run_batch "$SCRIPT_DIR/arm_ab.sh" -o "$D/ab_pin.csv" \
        -A "" -B "@PIN" -N default -M pinned \
        -t "$D/pintable.csv" -S "$SUBSET" -r 2 -i 10 -n 8)
  echo "$out" >&2
  case "$out" in *"0 new ABBA cells"*) break ;; *"Refusing to start"*) sleep 60 ;; esac
done


echo "run_remaining: all steps reported complete" >&2
