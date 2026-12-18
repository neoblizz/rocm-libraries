# Pricing an incumbent GSU edit on MI300X (phase 11)

Paths relative to `polymorphic-tensile/` except `shared/`, `bindings/` and
`projects/`. No selection, substitution, retuning or change to the structural
graph. Positive time delta means slower. S/T are the protected incumbent and
its forced split edit, **not** two solutions. No local GPU work.

## A1. Scope and replay contract (December 17, 2026 PST)

**Decision.** Follow `notes/claude-steer-10.md:S27–29` and
`notes/codex-review-11.md:R18,R26,R32,R35–37`. P1 is an offline default,
not an enablement rule. Test the single-batch static warm GA3 GSU edge,
gfx942, 304 CUs, 750 W, resolved strict USO both sides. Its pressure-clock
bill must match Fp with the native reduction on **every** admitted GA3
endpoint, including the forced G sensitivities. No service replacement or
refill M. Reproduce E/G/L/L2 scores unchanged, separating GA3-only results
from the original mixed L/L2 primaries. No new latency measurement.

**CPU regression (verified).** At `268675db651`, `tools/eval10/report.py:publish`
reproduced archived labels, scores and edits byte for byte. Plan and packet
binding via `tools/eval10/panel.py:plan,strict` and
`tools/perfwave9/protocol.py:bind` accepted 506 E, 132 F, 756 G, 1,000 L and
2,000 L2 pairs. E/G are GA3, F is GA2, L has 57 GA2, L2 has 13. No new
evidence for physical clock shifts or deployment. Replay from this directory:

```sh
export HIP_VISIBLE_DEVICES=-1 PYTHONPATH=tools OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
masked() { unshare -rm sh -ec 'mount --bind /dev/null /dev/dxg; exec "$@"' sh "$@"; }
for panel in E G L L2; do
  orchestration/bin/ptq check-frozen "graph/eval10/${panel,,}-release.json"
  masked python3 -B -m eval10.report "$panel"
done
```

**P3 proposal, not measurements.** Freeze launch-bound traffic predictions
on exposed E/F/G/L/L2 additions before any profile. Compare the extra write
and read requests with a split's FP32 payload, count GA2 post dispatches
independently, and distinguish logical, cache-request and fabric bytes from
allocated capacity. Then freeze one analytical additions rule and one price
per registered body before the independent evaluator times new cases. Use
Fp (GA3) and F2+GA3 (GA2) as comparators, not candidate kernels. S24's rank
correlation supplies no rate. P4 is a separate attribution, not a new price.

## A2. P1 claim and command (S1, CPU only)

**CLAIM.** `tools/graph_origami/gsu.py:predict` is the default price on
the serialized protected GA3 GSU path, separate from stock APIs or the
legacy unverified-input comparator. Require exact agreement with the
frozen Fp slot on 8,384 endpoints and all G-primary, E, L and L2 paired
Fp−F0 points and intervals within 1e−12. Preserve the 70 GA2 prices only
in the two original mixed-population replays. G's forced 1→4 and 1→8 are
checked for parity, not added to its primary. No new timing or re-fit.

**COMMAND.** At the commit introducing this block and `tools/add11/adopt.py`,
with A1's mask, archived input `268675db651`, `tools/graph_origami/build.sh`
isolated binding for `aae621c0749` (checks the two source trees and build
manifest via `tools/graph_origami/backend.py:binding`):

```sh
export PYTHONPATH="tools:$HOME/pt-data/codex-ga3-10/handoff/pybuild/py"
masked python3 -B -m pytest -q -p no:cacheprovider tools/add11
masked python3 -B -m add11.adopt --write  # omit --write for subsequent verification
masked python3 -B tools/origami_eval.py gsu --plan graph/perfwave9/e-plan.json \
  --packets graph/eval10/e-packets.tsv --case pw9-02f4fefc983bbfe1 --power-cap-w 750
```

**DONE** by 21:30 PST: tests, immutable graph and profiles, no stock or
product changes, `graph/edits/codex-add11-p1-adopt.json` and replay evidence.
Next: evaluator-registered GA2c on the pinned five phase-10 arms (if
available); exposed P3, then one PA freeze and separate P4 attribution.

## A3. P1 adoption [verified CPU replay, not new evidence]

`90d06a53960`, A2 commands, 15 focused tests. **8,384/8,384** GA3 endpoint
cycles and **4,192/4,192** same-body deltas equal the phase-10 Fp slots
exactly. `tools/graph_origami/gsu.py:validate,endpoint,predict` checks
identity, packed bytes, strict operations, gate, regime and resolved grid,
then uses `aae621c0749:shared/origami/src/origami/gemm_extensions.cpp:estimate_with_pressure_clocks`.
The warm L2-miss estimate per padded MFMA work selects a compute-rate
profile, interpolated by grid, before overlap. Native post stays intact.
Source profile `graph/busyrate9/array-rates.json:profiles`. `tools/add11/adopt.py:check_panel`
recomputes the paired tests with seeds 10030/32/34/36 using 10,000 body
draws. The original overall difference of medians of absolute log errors
and both bounds replay exactly. Rightmost columns restrict to GA3 only.

|Panel|Original n|Fp − F0 [95%]|GA3 n|GA3 Fp / zero error|ρ|Resolved signs correct|
|---|---:|---|---:|---:|---:|---:|
|E exploratory|506|−.05804 [−.06845, −.04546]|506|.14107 / .61007|.934|495/499|
|G primary|500|−.06138 [−.07274, −.04649]|500|.13440 / .39695|.954|477/485|
|L|1,000|−.03644 [−.04570, −.02673]|943|.14721 / .44180|.834|899/926|
|L2|2,000|−.02252 [−.02726, −.01649]|1,987|.21125 / .44794|.871|1,940/1,973|

Source: `graph/edits/codex-add11-p1-adopt.json:evidence.*.{replay,ga3}`.
The new default is for this offline graph edge only. Strong evidence on
GA3 removals, not uniformly the largest effect (`notes/claude-steer-10.md:S23,S25`).
This is neither an enablement gate nor evidence for predicted clock changes.
Stock API, shipped logic and the phase-10 pressure handoff are unchanged.

**P3 scope correction proposed to steering.** `projects/hipblaslt/tensilelite/tensilelite/Components/GSU.py:344,346,1194–1199,1813–1820`
and `notes/codex-ga3-10.md:§3` indicate **one** workspace writer and one
plane read at GA3 g=2; the fixed reducer retains its own accumulators.
GA2 writes both planes and the helper reads both. Test both against S1's
full-allocation hypothesis, explicitly distinguishing active elements
from padded tile capacity. Do not assume allocation equals traffic.

## A4. P3 exposed traffic contract [before counters, S2/S3.1]

**CLAIM.** Census, not selection: 2,648 distinct exposed 1→2 incumbents
(2,467 GA3; 181 GA2 including 20 multi-batch). E 128, F 111, G 128,
L 707, L2 1,574. `tools/add11/traffic.py:population,prediction,stratum`
binds the phase-10 ST bytes, device images, jobs, passing four-pattern
fingerprints and previous forecasts at `268675db651`. With `P=4MNB` live
bytes, predict GA3 main extra write/read `P/P` and no post, GA2 main
write `2P` and one post reading `2P`. S has no partials. Rival: bill T's
whole allocated workspace each way. Test the A3 attribution, not a latency
win. Forecast includes each prior same-body latency delta, launch count,
packet hashes, grids and the independent 2.6243333705 µs launch premise
(`graph/busyrate9/stream.json:stream_us`, median of control medians).

Primary observable: **TCP→TCC requests** times equivalent contiguous bytes
from the copy controls, separately for read and write; check both vector
widths at both sizes. If conversion is not stable (within 5% of a common
bytes/request), report counts and ranges, not inferred byte accuracy.
Report TCP totals and TCC requests as diagnostics. Per case take six paired
visits, endpoint medians and median paired deltas, no negative clamping.
GA3: main T−S (read also reflects input reuse, polling and order; this
cannot address-filter). GA2: T main writes and T helper reads directly;
main read difference and post writes versus S writes are controls. Report
ratios to logical and reserved per direction by GA, batch, panel and 49
S-time × T-space strata. No fit to throughput or timing labels. These are
request equivalents, not HBM bytes. Check one GA2 post after each T via
packed launch order and geometry; distinguish profiled dispatch duration
from an unprofiled single-store floor (`tools/add11/control.cpp:launch`,
128-byte argument, 9 blocks of 48 after 8 warm; median of block medians).

**COMMAND.** Pin = commit introducing this block and forecast, verified
on origin before acquisition. From `polymorphic-tensile/`, A1 mask,
private build under the session data directory (prepare once with
`bash tools/add11/build.sh prepare "$data/counter-v1"`, transfer,
`ptpool.sh nogpu bash counter-build.sh build` there; pin all eight hashes).
`PT_POOL_HOST` private. `GPUS=0,1,2,3`, append only lanes idle 10 min at
each chunk. `tools/add11/transfer.sh` checks HOLD before stage and run;
`tools/add11/capture.py:run,locked` uses `perfwave9.worker.pool`, `ptq timed`,
per-device locks and 550 s cutoff. The first eight are part of the census,
not a discardable pilot; ten chunks of 264 follow in frozen UID hash order.

```sh
export PYTHONPATH=tools
masked python3 -B -m add11.traffic  # --write once before sealing
orchestration/bin/ptq check-frozen graph/edits/codex-add11-traffic-forecast.json
orchestration/bin/ptgate pool
bash tools/add11/transfer.sh pilot traffic-pilot1 0
for chunk in part{01..10}; do
  bash tools/add11/transfer.sh "$chunk" "traffic-${chunk}-1" "$GPUS" || break
done
```

**DONE** by 22:45 PST. Preserve per-run receipts, pool metadata, clocks,
SKU, cap, usage, ledger and raw CSV privately. Require matching gate bytes,
command, call order and counts, wave geometry and clean exit. Report every
invalid pair with reason; no rescaling or response-based replacement. Only
technical failures can restart a chunk with a fresh run ID. Publish the
per-case attribution and graph edit before the single PA freeze. No new
selection, graph structure, clock or refill correction.

**Scope reply (S2/S2.1/S3).** Yes to A-batch with a dedicated protected
multi-batch adapter and exactly one batch multiplier on partial bytes;
P1 stays batch 1. E3 `a-` wire, cohort A, F0/Fp/F2/F2+GA3/PA/zero.
No GA2c. The same absolute charge will accept L3 fp8 endpoints, not a new
fit: at fixed shape and split the FP32 partials are unchanged and their
ratio to operand bytes doubles. L3 registration +45 min, pending endpoint
and packet support, not an assertion of validation.
