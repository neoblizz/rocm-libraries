# Pricing an incumbent GSU edit on MI300X (phase 11)

Paths relative to `polymorphic-tensile/` except `shared/`, `bindings/` and
`projects/`. No selection, substitution, retuning or change to the structural
graph. Positive time delta means slower. S/T are the protected incumbent and
its forced split edit, **not** two solutions. MI300X for all counters;
the separate G1 transfer follows the local authorization in S9.

**Decision map.** Use native Fp for the offline protected GA3 edge on
750 W MI300X, batch one (A3). Keep the native reduction: the proposed
absolute additions charge failed both panel A primaries (A18); see A10
for traffic and A23 for the false gain calls. A12–16 and A31 are
attributions, not new prices. No product default or dispatch change.
The secondary gfx1201 trial ended without a score (A38). Its first-pass
measurements do not establish transfer.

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

## A5. S4 instrumentation addendum and pilot [exposed only]

**Measured** at `e3ea9f4f04e`, original A4 seal `640b2bd5a3a9`,
`traffic-pilot1` on lane 0. Eight bodies, 18.9 s suite, all 8/8 packet,
fingerprint and counted-tail checks pass. Copy medians imply 128 B/read
request and 64 B/write request on this lane, not a conversion of all TCP
counts to cache lines. Replay `masked python3 -B -m add11.attribution
traffic-pilot1` (`tools/add11/reader.py:witness,visits,audit`; full
receipt hashes will join the final record). No repeated pilot.

**CLAIM/COMMAND/DONE, S4.** Same A4 primary, rows, chunks, deadline,
commands and premeasurement price file. Add only `TCC_EA0_RDREQ_sum`
and `TCC_EA0_WRREQ_sum` in the same pass for the remaining 2,640
incumbents (`tools/add11/capture.py:EA,collect`; hashed ROCm
`counter_defs.yaml:6856,7108`). Supplemental seal
`graph/add11/traffic-ea.json` at the commit introducing A5, checked in
addition to the A4 forecast. No extra pass, no backfill on the pilot.
The EA request delta is main T plus post T minus main S. Compare to
logical partials without claiming physical HBM bytes or address-specific
misses. A positive change supports traffic leaving L2; a null difference
does not prove residency. If concurrent counters are unavailable, omit EA
rather than rerun for this diagnostic.

```sh
masked python3 -B -m add11.traffic --ea   # --write once, then ptq freeze the supplement
orchestration/bin/ptq check-frozen graph/add11/traffic-ea.json
# A4 part01..part10 loop, no second pilot
masked python3 -B -m add11.attribution traffic-pilot1 traffic-part{01..10}-1 --write
```

## A6. Independent admission and instrument checks [verified, not a PA forecast]

**S6.** A registration `cd3f096fb2b`, packet binding `486c5c6202a`,
untimed witnesses `5a2de7075d4`. `masked python3 -B -m add11.admission`
(A1 environment, `--write` once) independently checks all 310 incumbent
bodies against the pinned phase-11 history: no UID, symbol, body or
problem intersections or within-panel duplicates. See
`graph/add11/a-admission.json` and `tools/add11/admission.py:material,disjoint,inline`.
Sampling seed 9421101, bootstrap seed 11001. GA3 = 287 single and 16
multi-batch; GA2 = seven single, including one outside the helper
microbenchmark support. Verified 627 serialized dispatches, 2,480
within-arm checks, no timed slots. No panel labels accessed. L3 PA
deadline: 45 minutes after the later of its registration and A's freeze.

**A4/A5 checks.** The pilot and chunks 01/02 account for 536 bodies.
First EA chunk `d41ffb900e6` captured all 264 on eight free lanes, 70.1 s;
chunk 02 on assigned 0–3 took 123.7 s. Gates pass, but 7 and 1 bodies
respectively have at least one sampled dispatch whose reported waves
disagree with grid × width / 64. Preserve these as counter refusals;
do not divide doubled counts. Raw receipt and expected/observed pairs
belong in the final table, with no post-hoc substitutions.

**Clock domains.** `graph/add11/pool-clock.tsv` records three brackets
in Unix seconds (local send, pool `date +%s.%N`, local receive), all
showing a local lead of at least 52.20 s. First EA chunk's start appears
30.341 s before its supplement commit on *unaligned* clocks. The A4
prediction timestamp predates even the raw pool stamp; the supplement was
already present and **checked on origin** before staging and again by
content in the locked worker (`tools/add11/capture.py:stage,inputs,locked`).
`tools/add11/reader.py:freeze_order` retains the raw lead and verifies the
commit chain, hashes and that specific skew against all three brackets.
No adjustment to observations or GPU events. Future held-out transfers
should use causal receipts, not comparisons of unrelated wall clocks.

## A7. PA preregistration [one hypothesis; no held-out outcomes]

**CLAIM.** On the registered protected static `gfx942` S→T 1→2
incumbents, replacing the *incremental split epilogue* with measured-path
stream service and one GA2 dispatch predicts lower median absolute log
ratio error than Fp on GA3 and F2+GA3 on GA2. These are separate primaries
on all 303 and seven bodies, respectively. A pass requires the upper end
of the paired body percentile 95% interval below zero, 10,000 resamples,
seed 11001 per population (`cd3f096fb2b:graph/eval11/a-plan.json:primary`).
Keep failures and every stratum visible. No ranking, choice between prices
or policy deployment. No timing by the modeler.

**Mechanism, frozen algebra.** `tools/add11/price.py:price`,
`tools/add11/components.cpp:components`, `tools/add11/adapter.py:endpoint`.
For endpoint `i`, take `Fp_i` in reference cycles, `E_i` = native weighted
epilogue × rounds and `H_i` = the native parallel post (zero except GA2
T). The launch-bound probe reconstructs the **whole** Origami endpoint
before making any debit. Nominal 2,100 cycles/µs, `P=4MNB` live bytes,
`q=1` for inline GA3, `q=2` for GA2. The **single** price is

```text
PA_S = Fp_S
PA_T = Fp_T − (E_T + H_T − E_S) + 2100 × (qP/BW + qP/BW + [GA2] × launch_us)
delta_us = (PA_T − PA_S)/2100; prediction = 100 × (PA_T − PA_S)/PA_S
```

The split epilogue already uses FP32 partials, and the parallel post
already includes a launch, reads, adds and final stores
(`shared/origami/src/origami/gemm.cpp:compute_parallel_reduction_latency`,
`compute_tile_latency`, split store branch at line 2567). Thus charge the
common D epilogue **once**, and bill each traffic direction exactly once.
This deliberately treats extra synchronization, reduction arithmetic and
store issue as hidden by service, not as measured zero. It may miss
alignment amplification, tiny grids, overlap and K-loop tail effects.
P1 is still the default; PA is a preregistered candidate only. Refill M
is confined to the historical F2+GA3 comparator. Neither M, the phase-10
service replacement nor S24's correlation enters PA.

**Rate sources.** A4 part01 EA medians were positive for each GA and
direction; require that to remain true in the final census or stop.
This favors a streaming rather than L2-only premise, not proof of HBM
residency. Fix `BW = 2.25 × 256 MiB / (165.147046248 − 2 × 1.688874948) =
3,733,587.211 bytes/µs` from the largest independent coalesced partial
write + four-plane reduce/read + quarter-size output with **both** launch
controls debited (`graph/busyrate9/stream.json:stream_us[-1]`,
`tools/busyrate9/traffic.cpp:bandwidth,fill,reduce`; target g=2 is a
transfer, not a g=2 throughput measurement). `launch_us` is fixed to the
median of the GPU-by-chunk nine-block control medians, not a GA2 gap or a
label. `tools/add11/price.py:constants` binds these to completed A4/A5
receipts before any A prices. No coefficient comes from a GEMM latency.

**COMMAND.** At the commit introducing this contract, run
`bash tools/add11/cpu.sh adapter`. CPU-only check: all 310 A rows, 620
endpoints reconcile. Single-batch comparator ladder from
`tools/ga3_10/forecast.py:endpoint`; GA3 batch > 1 uses the same native
pressure clock, with physical grid and batch from the packet. For the
legacy F2 comparator only, extend `tools/busyrate9/reduction.cpp:service`
to `M×N×batch` live elements. Output tile count already includes batch
(`shared/origami/src/origami/gemm.cpp:136`); no second multiplier. Five
new algebra tests (`tools/add11/test_price.py:PriceTest`). At the A4
result commit `ATTR` (to be specified before execution):

```sh
bash tools/add11/cpu.sh forecast --attribution "$ATTR" --write
orchestration/bin/ptq freeze graph/add11/a-prices.json
# Commit and push the forecast, components, graph edit and registry.
orchestration/bin/ptq check-frozen graph/add11/a-prices.json
```

**DONE** by 23:15 PST. Deliver `graph/add11/a-{prices.json,components.jsonl}`
and `graph/edits/codex-add11-pa.json` with A6 identities and E3 order
F0/Fp/F2/F2+GA3/PA/zero. L3 secondary only on registered additions, with
the exact same algebra, rates and batch factor and the cover11 F0 native
fallback when pressure is unsupported. No PA transfer without endpoint
and packet parity. S6 and commit-reveal apply.

**Untimed L3 feasibility.** `bash tools/add11/cpu.sh fp8` at the commit
introducing `tools/add11/fp8.py:rehearse` exports only the peer's typed
interface at `eb6dd5f09ef` and rebinds exposed X1a/X1b proof packets.
For 39 additions (24 GA2, 15 GA3), the four comparator costs at **78/78**
endpoints reproduce `tools/cover11/price.py:endpoint` there exactly. The
FNUZ branch of `tools/add11/adapter.py:endpoint` requires Fp = F0; no
pressure extrapolation, service calibration or L3 data. This checks the
wire and proposed transfer interface, not PA's held-out error.

## A8. P4 attribution contracts [before acquisition; no new price]

**CLAIM D, dram.** Test whether the exposed F GA2 2→1 edits already
approach the bandwidth roof even when the grid halves. Register **all
21**; primary is `min(M,N) ≤ 112, max(M,N) > 65536, K ≥ 8192`. Others
are controls, never replacements. Prior per-entry latency forecasts are
the archived Fp and F2+M (GA2 alias for F2+GA3). Mechanistic reference:
one read each of live A and B, one D write, and at S only one write
and read of g FP32 planes. This is a streaming hypothesis, not a lower
bound on off-chip traffic. Use **both** main and post at S.

Freeze two passes, reading the existing A4 probe: six paired ST/TS blocks
with four warm launches and one sampled dispatch sequence per arm, counts
and all gate checks. Use SDK `counter_defs.yaml:FETCH_SIZE,WRITE_SIZE`:
128 B per TCC bubble, 32 B per small EA read, 64 B per remaining read;
32 B per write + 32 B per 64 B write. Require DRAM-destined request
counts to equal totals for a byte-exact assignment to the MC destination;
otherwise report bounds and refuse an exact claim. Use known-size copy
controls for each pass. Reject a body on any sampled wave mismatch or
impossible mix. Report medians of dispatch bytes, and effective bandwidth
using **unprofiled exposed** arm medians, relative to nominal 5.3 TB/s
(`tools/graph_core.py:ARCH['gfx942']`). Diagnostic support for a common
ceiling: ≥15 primary cases, both median rates ≥70% of nominal and median
T/S bytes within 10% of unity. Report component tests even if the joint
rule fails. These are MC-destined fabric bytes **before MALL**, not direct
HBM pin measurements. No cap is added on this evidence.

**CLAIM R, ramp.** Intervene on recent GPU history while holding the
serialized dispatch constant, on the 162 exposed G bodies already
registered in `graph/edits/codex-ga3-10-clock-forecast.json:predicted_delta`.
No resampling by earlier support or clock residual. Reset with a ≥50 ms
host sleep after stream synchronization before each visit, then compare
launch 1 to launch 33 of the same arm in a burst. Six paired blocks
alternating ST and TS. `tools/add11/ramp.patch` brackets both launches
with events, retaining the same probe, poisoning and exact gate checks.
Frozen Fp is history-independent: predicted history delta zero, alongside
its original S→T clocks and price. Directional alternative: positive
late/early log GHz after sustained work. This tests one implication of a
power ramp, not whether duration alone causes a frequency shift. Dispatch
spacing, input residency and profiler perturbation remain confounders.

Calibrate per-XCD GRBM surplus afresh on each GPU with phase-10 stamps,
`tools/ga3_10/clock_read.py:calibrate,instrument`. Keep its support rules,
including `FLOOR=262144` cycles, `tools/busyrate9/meter.py:rates` and
`tools/busyrate9/gemm.py:classify`. No wave rescaling. Require all four
readings in a block and ≥4 supported blocks per body. Per arm take the
median of paired log(33rd GHz / 1st GHz), then average the two arms and
report the across-body median with a 95% percentile interval (10,000
paired body draws, seed 11042). Lower bound >0 supports an upward history
effect. Report six-block sensitivity and Spearman of S→T log GHz change
at each position with exposed log latency change and with Fp's log GHz
change. Keep short or failed rows in the denominator; no new time price.

**COMMAND/DONE.** Freeze hashes and launch-bound rows at the commit
introducing the two `graph/edits/codex-add11-{dram,ramp}-forecast.json`
records. Primary pool, A1 device mask locally, A4 per-device locks and
HOLD check, after P3, bounded runs up to 550 s. For R build with
`bash tools/add11/ramp.sh prepare "$data/ramp-v1"`, transfer and
`ptpool.sh nogpu bash ramp.sh build`. No kernel image changes. Commands
relative to `polymorphic-tensile/`, three distinct run IDs. Deadline
2026-12-18 01:30 PST for captures, 03:00 for attribution. Publish
per-case summaries, exclusions and two graph measurements.

```sh
masked python3 -B -m add11.p4_plan --write
for label in dram ramp; do
  orchestration/bin/ptq freeze "graph/edits/codex-add11-$label-forecast.json"
done
# After commit, push, freeze verification, S4 capacity and steering:
for mode in read write ramp; do
  bash tools/add11/p4-transfer.sh "$mode" "p4-${mode}-1" 0,1,2,3 || break
done
masked python3 -B -m add11.p4_score p4-read-1 p4-write-1 p4-ramp-1 --write
```

**A8 freeze.** Contract `e07ce7f5fbd`, immutable signatures at
`c901a57ff8c`: D `bc2c9d9c8ea6`, 19 primary and two controls; R
`282eb4a3c87d`, 162 bodies. Both shallow snapshots verified offline.
Scorers and tests at `6445966a4e6`, no P4 dispatch as of this checkpoint.

## A9. Endpoint wire and transfer contract [before forecasts]

**S7.2.** Use exactly `100 * (T / S - 1)` for every nonzero method
from each pair of transmitted endpoint costs, including A and L3, and
reconstruct after a JSON round trip. This specifies evaluation order for
A7's algebraic ratio; `(T-S)/S` can differ at the last bit, as the unit
test `tools/add11/test_forecast.py:test_exact_round_trip` demonstrates.
`tools/add11/forecast.py:percentages,validate` rejects missing endpoints,
invalid ratios and drift. On A, send the full E3 vector. L3 is an
additions-only secondary with just PA and zero transmitted by this
builder, leaving baseline ownership to the independent typed builder
(`3b47da1de10:tools/eval11/release.py:project`). Require local parity
with all four X1 comparator endpoints before projecting to PA and zero.

**CLAIM/COMMAND/DONE.** Same A7 equation, rates, native build and code
hashes, *no* L3-specific adjustment. Retain the fp8 Fp=F0 fallback;
exclude no eligible additions. Compare with Fp on GA3 and F2+GA3 on GA2,
L3 bootstrap seed 11003, secondary only. `A_FREEZE` and `L3_GATE` are
respectively the origin commits first publishing the A prices and the
L3 untimed checks. S6 deadline +45 minutes after the later of A freeze
and L3 registration, before any L3 timing. Command at the commit
introducing `tools/add11/l3.py:freeze` with those published inputs:

```sh
bash tools/add11/cpu.sh l3 --gate "$L3_GATE" --a-freeze "$A_FREEZE" --write
orchestration/bin/ptq freeze graph/add11/l3-prices.json
# Commit and push both files, graph edit and registry; check again.
orchestration/bin/ptq check-frozen graph/add11/l3-prices.json
```

**Acquisition log.** `traffic-part09-1` did not pass the locked idle
and owner checks. All four workers exited before the release barrier,
zero case or control receipts, no counters. Repeated idle and HOLD
checks; `traffic-part09-2` captured exactly the same preassigned 264
cases. No case was replaced. The actual A4 replay uses `traffic-pilot1
traffic-part{01..08}-1 traffic-part09-2 traffic-part10-1` rather than
the shorthand in A5. Staging part03 once failed the published-tip guard
before any transfer; it ran only from published `b7d030a9b55`.

## A10. P3 attribution [measured; exposed, not a timing comparison]

All 2,648 preassigned incumbents, 11 completed chunks, MI300X M3000100,
750 W, ROCm 7.2.0. `graph/edits/codex-add11-traffic.json:evidence.runs`
records commit, lane, release barrier, power and clock snapshots, ledger
digest and controls per chunk. Reproduce from the private
`~/pt-data/codex-add11/<run>/result/` receipts (including `pmc.gz`) with
the A1 mask and `PYTHONPATH=tools`:

```sh
masked python3 -B -m add11.attribution traffic-pilot1 traffic-part{01..08}-1 \
    traffic-part09-2 traffic-part10-1
```

**Accounting.** All packets, fingerprints, stage counts and sampled
geometry reconciled. GA2: exactly one T post on all 181 bodies; GA3:
none on 2,467. Refuse 22 bodies (10 S and 12 T main wave mismatches),
never divide suspect counters. `graph/add11/traffic-observed.jsonl:1`
through row 2,648 includes all failed `[block,arm,stage,seen,expected]`
and receipt hashes. All 45 GPU×chunk copy sets had 8/8 valid visits at
each size and width: 64 B/write and 128 B/read TCP→TCC **equivalents**.
The table gives **median measured/predicted**, write then read; `P=4MNB`.
Source: `graph/edits/codex-add11-traffic.json:measured_delta.groups`;
`tools/add11/attribution.py:aggregate` also reports all 49 strata.

| Group | Valid / planned | Live model W / R | Reserved W / R |
|---|---:|---:|---:|
| GA3, P | 2447 / 2467 | 1.026 / 1.053 | 0.500 / 0.506 |
| GA2, 2P | 179 / 181 | 1.000 / 1.095 | 1.000 / 1.004 |
| GA2 single | 159 / 161 | 1.002 / 1.111 | 1.000 / 1.007 |
| GA2 multiple | 20 / 20 | 1.000 / 1.022 | 0.792 / 0.797 |

**Limits.** GA3 supports one live plane at the median, not a universal
traffic law: only 1,743 writes and 1,570 reads are within 10%; one
signed read difference is negative. In `GA3/space0` (<4 MiB T workspace,
`tools/add11/traffic.py:stratum`), the medians are **4.0 / 4.5** times
live on 276 valid bodies. GA2 likewise has 97 / 93 within 10%; at the
median its reserved-byte rival is competitive. A copy scale cannot undo
real request fragmentation or isolate partials from input reuse. The 20
multi-batch checks are **GA2**, not direct evidence for GA3 A-batch.

**EA diagnostic.** Median incremental TCC→fabric requests per 64 predicted
bytes (W/R): GA3 1.042/0.552 (2,443 valid with EA), GA2 1.000/0.514
(175). Positive counts on 2,443/2,397 and 167/170 respectively. Thus all
four A7 medians are positive. Some incremental traffic crosses L2; this
is not proof of a particular transaction size, address range, HBM rate or
unhidden time. No price multiplier from these ratios. `GA2.post_ns` p10,
median, p90 = 3.885, 7.858, 52.100 µs after conversion, **profiled work**,
not dispatch overhead. A7's independent unprofiled store control is
2.603 / **3.092875083** / 3.410 µs (45 medians). This is higher than the
2.6243 µs A4 reference; use the A7 rule, not a difference of GEMM times.

**Process.** Cumulative acquisition 1,212.7 s, longest 127.0 s, 49,707
assigned-GPU samples (15.73% at zero, mean utilization 5.54%), all
initial busy values zero, all completed workers exited cleanly. These
short profiled processes leave considerable launch and setup overhead;
not a sustained throughput test. `tools/add11/reader.py:audit` validates
the ptq entries, also appended to `orchestration/ledger/ledger.jsonl`.
This result commit is A7's `ATTR`. No A or L3 timing seen or requested.

## A11. Panel A [frozen forecast only]

`ATTR=ed26ddb0dcc79cdb0acfd140644fdfd242fd47eb`. Ran A7 with and
without `--write`; identical prices, components and edit. Price file
SHA-256 `c78586b83fe799190bcaeadb8700b52c82e1b438cdb3775082e630144be23c21`.
All 310 serialized rows match A6 IDs, GA, body, symbol, problem and
direction, and each T/S vector recomputes **exactly**. S is unchanged
from Fp. `graph/add11/a-prices.json:rates,rows` binds A10's control,
independent stream rate and both packet images. `graph/add11/a-components.jsonl:1`
through 310 includes the component debit and each charge in cycles or
µs. No external timing data used in the rule. As *predictions* of the
same-incumbent increase in time, the medians are +35.680% PA vs +133.597%
Fp on 303 GA3, +29.336% PA vs +28.852% F2+GA3 on seven GA2. These are
not prediction errors, speedups, estimates of confidence or decisions to
enable a feature. The A7/A9 hypotheses and both comparators are fixed.

**A_FREEZE=9130e06b68b9ca3ba20ae6a87aef1d5620b3dd05**, pushed on
pt/codex-add11. Post-push ptq check-frozen verified the exact price file.
This is the first introduction commit, not the tip of later commentary.

## A12. P4 D [exposed measurement] and R staging [before capture]

**D.** S8 accepted A7 and A8. Both D passes at `9130e06b68b`, A8
commands, 0–3 on the same MI300X pool. Cumulative 16.64 + 17.47 s;
zero-utilization samples 38.6% / 43.1% respectively. Instrument controls
and exact cases: `graph/edits/codex-add11-dram.json:evidence.runs` and
`graph/add11/dram-observed.jsonl:1` through 21, including all six samples
per stage, control and case receipts, predicted and observed grid-wave
discrepancies. Private receipts under the A10 root, `p4-{read,write}-1`.
The same four GPUs were assigned the same cases in both passes. Four
primary cases have bad waves (two in each pass); no replacements. The
remaining 15 primary and two controls had only MC-destined traffic at
the sampled stages. Neither cache bypass nor HBM pin activity follows
from that fact.

`graph/edits/codex-add11-dram.json:measured_delta.skinny` and
`tools/add11/p4_score.py:dram_body,dram_stats` give the primary results:

| Median of 15 | S (2 + post) | T (1) |
|---|---:|---:|
| MC bytes / one logical stream including split | 1.0046 | 1.0071 |
| MC bytes / exposed time / nominal bandwidth | 68.84% | 66.81% |

T/S bytes 0.9939 (p10–p90 0.9607–0.9990), exposed time ratio 1.0347
(0.9967–1.2051). The byte ratio and count conditions pass but **neither
median reaches 70%**. This does not establish A8's common bandwidth roof.
No `GRID_FILL → TIME` cap. Similar bytes after halving grid size are
consistent with operand traffic dominating; that is not proof that the
remaining time difference is caused by bandwidth. The two controls are
reported separately and cannot rescue the test.

**R, administrative amendment.** A preflight inspection found that the
original `tools/add11/p4_run.py:pool` would create the output directory
that `tools/perfwave9/worker.py:pool` then requires to be absent. No R
dispatch had run. Keep the original A8/R plan and its immutable forecast,
binary, controls, definitions, metrics, order, methods and jobs. In
`tools/add11/p4_run.py:locked` have the first locked worker exclusively
create `pmc.yaml` before readiness; all workers still check the definitions
after release. `graph/add11/ramp-staging.json` seals just this runner change
and binds the original hash. Check it at staging, under lock and on replay;
use the original `9130e06b68b` runner for D. Test:
`tools/add11/test_p4.py:test_amendment_changes_runner_only`.

```sh
orchestration/bin/ptq freeze graph/add11/ramp-staging.json
# Push registry, runner and seal; check HOLD, availability and origin
orchestration/bin/ptq check-frozen graph/add11/ramp-staging.json
bash tools/add11/p4-transfer.sh ramp p4-ramp-1 0,1,2,3
```

## A13. Clock history [exposed intervention, not a price]

At `14e3e8d2e37`, A12 command, same SKU, cap and software as A10,
113.26 s elapsed, 19.28% zero-use samples, 10.20% mean busy. All four
per-XCD controls supported the instrument without exceptions. Minimum
observed host idle 50.044 ms. Across visits the median 33-dispatch burst
was 11.37 ms at S and 18.20 ms at T. All gates, launch counts and event
order checked. Source `graph/edits/codex-add11-ramp.json:evidence.runs`
and `graph/add11/ramp-observed.jsonl:1` through 162; private receipts
under `p4-ramp-1/result/`. Both D copy widths at both sizes had 8/8 valid
visits on each GPU. D control median read bytes / live ranged 1.00058 to
1.01025, writes 1.0, median non-MC zero. All three P4 ledger windows
imported through ptq. Replay the **complete** P4 artifacts with A1 mask:

```sh
masked python3 -B -m add11.p4_plan
masked python3 -B -m add11.p4_score p4-read-1 p4-write-1 p4-ramp-1
```

**A8 R tests.** `tools/add11/p4_score.py:ramp_body,effect` and
`graph/edits/codex-add11-ramp.json:measured_delta`. Entries below are
100 × expm1 of the prespecified log statistics. S and T are separate
medians, not the inputs to an arithmetic mean of the two table entries.

| Support | n / 162 | 33rd vs 1st GHz, paired [95%] | S | T |
|---|---:|---:|---:|---:|
| ≥4 complete blocks | 117 | +0.866% [0.300, 1.971] | +3.272% | −0.085% |
| all six | 108 | +0.827% [0.264, 2.135] | +3.290% | −0.089% |

522/3,888 endpoint readings refused: 513 duration, 7 range and 6 wave
flags, not mutually exclusive; 495/522 on S. Keep the 43 bodies with no
complete block and two with only two in the denominator. The interval
excludes zero on supported bodies, **not** evidence of a uniform increase
on each arm. Spearman of log(T/S GHz) with exposed log(T/S time) was
.751 early / .806 late; with Fp log(T/S GHz) .741 / .769. The association
is still present late in the burst. This supports a small, asymmetric
history effect and contradicts a strictly history-independent clock on
the identified subset. Duration alone is not isolated: the intervention
also changes residency and dispatch history; profiling and duration
filters matter. Keep `TIME → CLOCK` as an attribution, **not** a fitted
correction, and do not add it to Fp or PA. No new timing requested.

**Blind L3 preflight.** `45794b4c5bc` registered at 20:59:44 PST;
deadline **21:44:44 PST**. The 2,000 L3 bodies have zero historical or A
identity collisions on all four keys (`tools/add11/l3.py:clean`). The
1,000 additions are 500 per GA; `tools/add11/fp8.py:parity` and
`tools/add11/adapter.py:evaluate` match the four historical comparators
at 2,000/2,000 endpoints. The pack input matches `379ddae1a2d` jobs.
This is not a substitute for L3 gate checks or a timing release.

## A14. L3 transfer [frozen secondary only]

Gates `c2e16dd9e70f712cad37384e1914b8ad8ef6f447`. Reconciled the
registered packets with all 2,000 jobs and 16,000 untimed gate checks,
then retained **all** 1,000 additions (500 per GA). The A9 command used
the A11 anchor unchanged, including `price.py`, native components,
controls and fallback. `tools/add11/l3.py:material,freeze` validates
the typed wire, four reference prices, build and table hashes. No
extrapolated pressure, reweighted traffic, refill on PA, or new L3
constant. `graph/add11/l3-prices.json` SHA-256
`070b985328d4ee8660553048d8b9433ab94dc028d4b0fc6de09a8da07b816f5a`.
The PA/zero wire passes exact serialized T/S recomputation 1,000/1,000;
components `graph/add11/l3-components.jsonl:1` through 1,000. No label
read. A separate evaluator holds all timing authority under P7.

**L3_FREEZE=9bc3180e86c0180174b4ed80721849c61a7bf757**, pushed at
21:09:04 PST. `A_FREEZE` was pushed at 20:55:44 PST; both first pushes
verified in the origin reflog and both prices pass `ptq check-frozen`.
An attempted concurrent replay during registry staging stopped at that
guard: a changed, uncommitted registry is intentionally refused. The
already written prices were not modified. Replay serially after commit.

## A15. Measurement join [contract before any disclosure]

No additional hypothesis, fit or measurement. Only after P7 disclosure,
use the evaluator's public evidence, checking both first-push witnesses,
registration, all registered releases, seal, exact arm prices and scores
before attaching measurements to A11 and A14. Preserve the original
forecasts as separate immutable records. Use the same paired differences
of medians as the evaluator (`tools/eval10/score.py:contrast_test`);
separate GA modes and report all eligible 1→2 rows, never a selected
subset of well-predicted gains. Require exact agreement with evaluator A
primaries and GA-specific addition cells in A and L3. L3 is secondary;
do not promote a failed primary based on L3 or a handpicked stratum.

```sh
masked python3 -B -m add11.replay A "$A_EVAL" --write
masked python3 -B -m add11.replay L3 "$L3_EVAL" --write
```

**Handoff gate.** Consider an opt-in host-side mechanism only in a GA
mode supported by its A7 primary. Do not promote an activation policy,
automatic selection, a new clock or bandwidth correction, or displace
P1. Compare any candidate's endpoints with the already frozen vectors
before delivery. As a baseline check, reapplying all six current portable
patches to `d4a29fdb585` in a private index reproduced the exact product
tree `b8fe7e64fa0b68fea60aff84bf113d85d0ca96fe`. A clean masked build of
`aae621c0749` and `tools/ga3_10/handoff.sh` reproduced the published
3,398 G/L endpoint checks (record SHA-256 `22e0ebf9c2aa8310fc4da594974a7fb839fdd458fe8ea2d5a4d2c7bb4b2e2439`).
No new evidence of timing quality from this equivalence check.

## A16. Replay addenda [CPU; no new measurements or prices]

* The post-commit A9 L3 replay (omit `--write`) matched both files and
  the edit exactly. The evaluator's L3 release binds `9bc3180e86c`;
  A binds `9130e06b68b`. Keep the two original price files immutable.
* **R20.** The R confidence interval uses the order produced by
  `tools/perfwave9/worker.py:partition` and `tools/add11/reader.py:audit`,
  not the alphabetical JSONL export. `graph/edits/codex-add11-ramp.json:evidence.bootstrap`
  now includes the full order and its compact-JSON SHA-256
  `2d90144d5f2d596dd3335afd8353208dcaaaf14182f9737fa01bff7292305613`.
  Filter **after** ordering. The original row bytes, statistics and rule
  remain unchanged. From the tracked files alone, run
  `masked python3 -B -c 'from add11.p4_score import replay_export; print(replay_export())'`.
  Primary log interval `[0.00299094, 0.01951595]`, six-block interval
  `[0.00263537, 0.02112583]`. Reordering the same bodies changes a
  finite Monte Carlo draw, not the observed effect.
* **Exploratory, after seeing A10.** Compare requests to **one padded
  plane** for GA3, not the entire two-plane allocation. Padded capacity
  comes from the serialized workspace, verified against tiles × macro
  area × four × parts in `tools/perfwave9/protocol.py:validate` and
  `projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:requiredWorkspaceSizeGsu,requiredWorkspaceSizeForSplitTiles`.
  Run `masked python3 -B -m add11.capacity`. In
  `graph/add11/traffic-capacity.json:groups.GA3`, write request equivalents
  match this denominator **exactly** on 2,208/2,447 vs 890 for live P,
  including 269/276 vs 82 in `space0`. Reads within 10%: 1,970 vs 1,570.
  GA2 does not generalize: both padded planes match writes on 51/179 vs
  91 for live 2P. This points to `tile coverage → request count` on GA3.
  It does not prove any out-of-range write, unmasked bytes or dependence
  of *time* on padding. No alteration to A, L3, Fp, or another price.

## A17. G1 transfer [S9/S9.1; CPU census and GF contract]

**CLAIM.** Does the native static split price transfer to gfx1201? G1
is a separate regime. Use the same protected USO1 S (automatic) and T
(one if S split, otherwise two) on the same exact batch-one incumbent.
The CPU census first reconciles all 12 local HHS/HSS/BBS/BSS GridBased
tables against the release, closes exposure by release index, UID,
symbol and padded/unpadded device text, and counts bodies per GA and
direction. No GPU for the census. Refuse a GA below 96 independent
bodies; stop if neither qualifies. Require non-atomic reduction, exact
launch support and native stock gfx1201 support. Do not borrow MI300X
clock, service or launch constants. No Fp1201 or PA without independently
published local controls; neither is part of the primary.

**Untimed preflight.** `tools/gfx1201_axis/frame.py:read_table,frame`
matched all 12 installed tables against the inventory. In its batch-one
nondegenerate domain, 68,502 keys have stored split 1, 24,562 store −1
(auto), two store 8. All **GA2**, not GA3. The 24,564 figure denotes
*stored settings*, not the number of automatic launches that actually
split. Report the stored-1 population separately; do not silently mix
it into the auto/split population. Check actual counts after exposure
closure and packet resolution.

**COMMAND/DONE.** Run `masked python3 -B -m add11.g1 --write` with
`PYTHONPATH=tools:tools/demand` from this project. Conditional on supply,
freeze an exposed ≤16-body validation pilot separately before any local
dispatch; exact launch and reference checks, ≤10 minutes, availability
check and local lock. No profiling locally. GF belongs to eval11: seed
11007, up to 240 held-out bodies, GA3 if both qualify, otherwise the
qualifying GA. Publish the exact commands for packet and pilot handling
before running them. GF primary `F0 − zero`: paired difference of median
absolute natural log ratio errors, 10,000 paired body draws, upper 97.5th
percentile < 0. Report rank correlation, sign beyond noise, gain
precision, 0.035 log between-run term and S9.4 only, not deployment.
Freeze within 45 min of GF registration. A and L3 receipts first on
disclosure; P7 remains binding.

## A18. Held-out additions [measured by eval11, replayed after disclosure]

**Neither A primary passes.** A15 replay with `A_EVAL=L3_EVAL=5ec8553579562f15231aded461b031db57b116c9`
after commitments `294550af706` and `1135430426a` on origin. At disclosure
both registered panels had releases; the two label hashes matched, no
gate fingerprint changed. All A primaries and the registered addition
cells in A and L3 reproduce exactly, including intervals. See
`tools/add11/replay.py:permission,additions,replay` and
`graph/edits/codex-add11-pa{,-l3}-result.json:measured_delta.populations`.
The original price documents are unchanged. With the A1 mask and
environment, repeat A15 omitting `--write`.

One body per observation. Errors are medians of absolute log ratio
errors. Δ = PA error minus comparator error (Fp on GA3, F2+GA3 on GA2),
**not** a latency change. Intervals use the A7/A9 paired bootstrap.
Rank and error include unresolved bodies; sign uses only resolved bodies.

| Panel | n | Observed / PA median Δtime % | Error PA / comparator | Δ [95%] | PA ρ | PA sign | PA gains won |
|---|---:|---:|---:|---:|---:|---:|---:|
| A GA3 | 303 | +85.76 / +35.68 | .27071 / .27563 | −.00492 [−.06466, .03977] | .843 | 298/303 | 0/5 |
| A GA2 | 7 | +14.36 / +29.34 | .11764 / .11662 | +.00103 [.00014, .00724] | .929 | 7/7 | no calls |
| L3 GA3 | 500 | +55.48 / +20.25 | .26304 / .18094 | +.08210 [.04921, .11534] | .782 | 440/496 | 0/58 |
| L3 GA2 | 500 | +80.26 / +66.71 | .11822 / .22076 | −.10254 [−.12576, −.08168] | .903 | 498/500 | 0/2 |

**Limits.** Only seven independent GA2 problems on A. On A-batch
(16 GA3) Δ is +.00057 [−.33059, .16636]; no confirmation of the batch
transfer. Scalar FNUZ L3 is a **secondary**: the gain in magnitude on
GA2 does not extend to GA3, and all 500 L3 GA2 edits resolved slower.
The same absolute byte bill is not a generic time law. High sign accuracy
on a panel dominated by slowdowns is poor evidence for changing a kernel.
There is no S9.4 qualification. Do not change P1 or promote PA, the P4
cap, or a history term to the product branch. The product note records
the non-adoption and A15 equivalence check; no product-code delta.

**Acquisition source.** `5ec85535795:notes/codex-eval11.md:E18` and
`graph/eval11/{a,l3}-{trace.json,labels.jsonl,release.json}` there. Two
exclusive suites on the primary eight MI300X, 750 W, M3000100; committed
forecast receipts before both. Barrier-to-exit 32.14 / 141.84 s, zero-busy
samples 14.65% / 13.50%. Boundary sclk 131–132 MHz, mclk 900 MHz, not
dispatch clocks. Each release binds prices by `case` to labels in plan
order (310 / 2,000); the latter contributes only its 1,000 additions here.

## A19. G1 CPU census [S10, before local dispatch]

**D17 reply:** no PA on L4–6. GF only. A15 and P4 already reported in
A18 and A12–16. G1 takes priority over the optional exposed L3 diagnostic.

**Verified.** `tools/add11/g1.py:census,exclusion,geometry,eligibility`,
A17 command and three masked tests in `tools/add11/test_g1.py`.
`graph/add11/g1-census.json:tables,counts,exposure,host` reconciles 96,096
ExactLogic keys, 3,030 outside the initial frame. Close the five panel
registrations, the archived hits, CPU11 `9c3ef857160`, and the tracked
scan at `268675db651` over all release aliases; reject 6,237 indices
and independently withhold 2,647 M,N,K triples including earlier soft
and hard exposures. Counts are first refusal per key. Require an even,
reference-representable K, ≤128 MiB each for A+B+D and workspace,
≤2²⁴ outputs and ≤2³⁶ FLOPs. No shape sampling by price or latency.

| GA2 setting and direction | total | shape / grid / budget refused | kernel / problem overlap | candidates | unique unpadded bodies |
|---|---:|---:|---:|---:|---:|
| auto, 1→2 | 24,222 | 272 / 818 / 14,916 | 4,831 / 790 | 2,595 | 319 |
| auto, split→1 | 340 | 0 / 0 / 0 | 139 / 21 | 180 | 59 |
| stored 8, split→1 | 2 | 0 / 0 / 0 | 2 / 0 | 0 | 0 |
| stored 1, **out of GF** | 68,502 | 2,728 / 10,427 / 720 | 51,904 / 687 | 2,036 | 636 |

**GF supply before pack and price: GA2 341 distinct bodies** (37 in
both directions), GA3 **zero**. The draft 355 was not a GF population.
It used 64 for host auto-split and omitted additional prior problems.
The 2,594 historical `BIND` lines in
`orchestration/libsample/gfx1201/receipts.jsonl` all pack traversal
134283272: the high ten bits give **32**, the local host units for
both WGM XCC group −1 and auto GSU. See
`projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:1815–1890,2086–2111`.
Keep the analytical input **64** physical CUs unchanged
(`graph/origami/constants.json:profiles.gfx1201`); verify the host count
from new serialized main and helper calls, not a SKU assumption.

**F0 proposal for S9.** Use P1 product `aae621c0749`, native analytical
clock and stock tile + parallel reduction, with **only** the resolved
`fixup` schedule. No pressure or fill profile, reuse, camping, refill,
queue, service, launch or bandwidth overrides. Plain `compute_total_latency`
is a control, not an honest resolved split if its context ignores DP
GSU (`tools/graph_origami/backend.py:launch`). `schedule` in
`aae621c0749:shared/origami/src/origami/gemm_extensions.cpp` supplies
the actual grid, parts and parallel reduction to the stock tile model
and `gemm.cpp:compute_parallel_reduction_latency`; no additional
`missing_fixup` cycles on GA2. Refuse rather than use a different device
or price if this native path cannot reproduce the requested geometry.
Pilot and GF commands to follow after CPU packet checks; no local timing
by this builder. GF must be registered by eval11, not drawn here.

## A20. G1 wire for eval11 [verified CPU; pilot contract]

**E22 reply: yes.** `880fe99d905:graph/eval11/local-history.json` has
the identical 6,237-index digest (`6ead71babe1a…`). Use E22's 0.035 log
floor, body-excluded repeat rule and seed. `graph/add11/gf-prices.json`
will have `cohort=GF`, `methods=[F0,zero]`, E1 `rows`, `gsu_strict`,
`cycles={S:[...],T:[...]}`, `packets_sha256=sha(compact(arms))` and
exact endpoint percentage arithmetic. GF handoff in this commit:

* `graph/add11/g1-supply.jsonl`: **all** 2,775 auto candidates in A19,
  not a draw. Numeric UID as a string in the supply; `plan` converts to
  canonical base62. Unique by unpadded body 341, M/N/K 1,313. Exclude
  pilot and any later exposures before registration. Keep the same
  fields and assign new `id` values. No price-based ordering.
* `tools/add11/g1_wire.py:plan,pack,bind,jobs`: for a list of selected
  supply objects use `frame=plan(samples); text=pack(frame, packer);
  bound=bind(frame,text); tasks=jobs(frame,bound)`. UTF-8 TSV text in
  frame order. `tasks[case]['command']` is the unstrided batch-1
  `tools/perfwave9/schedule.py:command` with ST only. Gates via the
  same `perfwave9.trace:validate` on lines after DEVICE, i.e. CASE
  through END inclusive. Run `probe gate`
  under `gpu-lock.sh` with `gfx1201_axis.worker.ENV` plus
  `PT_G1_LOCKED=1`. Only evaluator after a valid release: `probe measure`
  also needs `PT_PERFWAVE_FROZEN`. No protocol timing change.
* CPU checks `graph/add11/g1-support.json`: 8,325 serialized invocations,
  5,550 valid F0 endpoints, **no** refusals. The unmodified unscheduled
  stock context has the wrong worker count on exactly 2,775 endpoints.
  A19's resolved `fixup` calls the native parallel path there; it
  reproduces stock exactly on every nonsplit arm. No adjusted hardware,
  clocks, reuse, extra post, or response-trained correction. This checks
  the analytical **interface**, not latency or the live launch.
* `tools/add11/g1_wire.py:pack,validate` accounts for the HIP-only ESM
  zero at byte 104 on expert-scheduling kernels in this HIP 7.2 build
  (`projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:74,1243–1256`).
  The release scale flags, **not** the output type, determine the extra
  32 bytes: 24 FP32-output candidates have them too. Complete launch
  images, including these fields, must match the live bytes after
  pointer validation. No device bytes edited. Post presence, width,
  symbol in the helper object, count, shape, workspace and all words
  checked. A7's frozen `cpu.sh` is not used for G1.

**CLAIM.** On ≤16 previously exposed auto GA2 bodies, check the exact
reference, duplicate row and column uniformity, general finite outputs
and same-arm bitwise replays after poisoning. Require exact natural and
edited kernel identity including helper and control bytes on all
dispatches; stop and report any disagreement rather than substitute.
Attempt one body per ABI family × ESM × direction in fixed hash order,
distinct problems and bodies. No local timing, clocks or counters.

**COMMAND/DONE.** CPU commands below, from this project. Build once
per new directory; `--write` only to create artifacts. The pilot pin is
the commit introducing its graph forecast; before dispatch check the
origin witness, steering, `ptq check-frozen`, the no-GPU marker, and
the workstation under lock including SMI and device holders. One chunk
≤550 s. Pilot and receipts by 22:30 PST. No repeats to replace a failure.

```sh
data=$HOME/pt-data/codex-add11
bash tools/add11/g1-build.sh "$data/g1-pack-v1" pack
bash tools/add11/g1-build.sh "$data/g1-probe-v3" probe
bash tools/add11/g1-cpu.sh price
bash tools/add11/g1-cpu.sh pilot --write
orchestration/bin/ptq freeze graph/edits/codex-add11-g1-forecast.json
# After commit, push, check-frozen and availability checks:
orchestration/gpu-lock.sh -w 2 env PYTHONPATH=tools:tools/demand python3 -B -m add11.g1_run "$PILOT"
```

## A21. Exposed G1 seal [no dispatch]

`f7406fbec81` is A20's wire pin. CPU replay of that support ledger
and `tools/add11/g1_pilot.py:history,exposed,freeze` matches both
independent exclusion digests. Pilot: **12 exposed auto GA2 bodies**,
eight 1→2 and four split→1 (three 4, one 32), 36 serialized invocations.
Distinct shape and code, no intersection with the A20 supply in any
of six identities. See `graph/add11/g1-pilot.json:samples,signatures,jobs`,
`graph/add11/g1-pilot.tsv`, and `graph/edits/codex-add11-g1-forecast.json`
(SHA-256 `55e9321971f4ba83e696fe26e69da06fde1badf532ee90514b6014afa54132dc`).
43 focused tests including main control, traversal, post, pointer and
missing-launch corruptions. These exposed predictions are not a GF
registration or a claim of speed. A20 controls are untimed only.

## A22. G1 exposed checks [measured, not timed] and GF commitment

**Ready for eval11 registration.** A20 commands with
`PILOT=3ec4a2a3f0dbc29fbba79157281e6c3b0fd9a3e2`, origin and PTQ
verified, December 17 21:40 PST. One GPU-lock chunk of **13.08 s**
including setup and idle gaps. All **12/12** exposed auto incumbents
reproduced 36/36 normalized launch images across repeated calls.
**96/96** within-arm checks, two different poisons per check, including
the exact reference, bitwise duplicate rows and columns and finite
general repeatability, no timing slots. No claim of arbitrary cross-split
output equality. `tools/add11/g1_run.py:audit` and `perfwave9/trace.py:validate`
replayed all 12 raw transcripts exactly against A21. See
`graph/add11/g1-gates.jsonl:1–12`, `graph/edits/codex-add11-g1.json:gates`
and PTQ `add11_g1_gate`. The forecast is unchanged. Private transcripts
in `$data/g1-1797572411941520748/g1-*`.

Workstation RX 9070 XT, gfx1201, 32 host units, HIP runtime and driver
70226015, clock **property** 2,520,000 kHz. No measured clocks, power
or utilization on WSL (`rocm-smi --showuse` reported driver not
initialized, returned 0 without samples). No open device users or known
workloads before/after. All 12 clean exits reported exactly the known
two-signal teardown warning (`tools/gfx1201_axis/worker.py:termination`),
no other diagnostics. No retry. No profiler or timing on this device.

**GF CLAIM/COMMAND/DONE before registration.** A17 primary F0 minus
zero, A19 **fixup only** at the unchanged native gfx1201 reference
clock, A20/E22 wire and inference, 10,000 paired draws seed 11007.
Use eval11's whole matching in plan order, not a selection of the
largest predicted deltas. Verify every registered index, UID, symbol,
problem and both text hashes against supply after removing all A21
controls. Require CPU reserialization, exact arm-map hashes and typed
endpoint ratio reproduction. Publish `graph/add11/gf-prices.json`,
components and separate graph edit, `ptq freeze`, commit, push and
`ptq check-frozen` by registration +45 minutes. No local timing by
this builder. Labels only after independent P7 reveal. Command at the
commit introducing `tools/add11/g1_gf.py` (`GF` = registration and
`BIND` = derivative packet commitment on eval11):

```sh
bash tools/add11/g1-cpu.sh gf "$GF" "$BIND" --write
orchestration/bin/ptq freeze graph/add11/gf-prices.json
```

## A23. Why PA called 60 gains on L3 [S10; exposed CPU audit]

Replay `masked python3 -B -m add11.pa_audit` with A1's environment.
`tools/add11/pa_audit.py:audit,decompose` checks every A18 addition
against the exact forecast, component, plan, receipt and disclosure
digests at `79c1c0fcd9a` and `5ec85535795`. No new price or observation.
See `graph/edits/codex-add11-pa-diagnosis.json:measured_delta` and
`graph/add11/pa-gain-calls.jsonl:1–65` (A then L3). As in
`tools/eval10/score.py:gains,audit_method`, calls are strictly negative
time deltas and unresolved calls stay in the precision denominator.

**Accounting.** Write Fp's time change as `other + debit`, where
`debit` is the change in native epilogue plus the post term. PA keeps
`other` but replaces `debit` by `charge` (partial read and write time
plus one launch for GA2). Hence the credit relative to Fp is exactly
`debit − charge` (`tools/add11/price.py:price`). A gain can be called
only if the remaining work appears to save more than `charge`.

* L3 had **one** resolved gain in 1,000 additions. The 60 PA calls
  were 57 resolved losses and three unresolved. Fp already called
  seven of them (two GA2, five GA3). The other **53** were *all GA3*:
  replacing the native term changed the sign. Of those, 52 resolved
  slower, one was unresolved, and 49 calls exceeded two between-run
  floors. The median time effects were Fp +20.36%, PA −8.48%, measured
  +38.82%. Medians of the individual accounting terms in µs: `other`
  −0.655, `debit` 2.208, `charge` 0.0549, credit 2.153, PA Δ −0.593.
  They need not sum across bodies.
* In 37/53 cases even the doubled grid had ≤304 workgroups (A1's CU
  count; not a measured occupancy). Merely multiplying the transfer
  term by padded/live tile area would not cover the forecast saving
  on **any** of the 53. This is an arithmetic bound on that particular
  increment, not a bound on actual service time or a new predictor.
* A had no resolved gain. Five GA3 calls, two inherited and three
  introduced, all resolved slower. No GA2 calls on A.

This localizes the reversal to the substitution of a small streaming
bill for native reduction work; it does **not** measure the latency of
that work in isolation or identify a missing coefficient. A18 stands.
Masked smoke: 34 suites, 936 tests, 118 s, exit 0 with `PYTHONPATH`
unset. An earlier run inherited G1-specific imports from A17 and failed
four suites; no gate or test was weakened. 44 focused tests including
the new charge, padding and corrupted-bill check; `ruff check tools/add11`.

## A24. L3 fabric attribution [S10 contract; before profiling]

**CLAIM/question.** Exposed diagnostic only, below GF in priority.
Does paired T−S fabric traffic per padded MFMA FLOP order the signed
log time residuals of F0 and Fp-reuse? If traffic is a missing cost,
expect positive rank association with `log(observed T/S) − log(model
T/S)`. If Fp-reuse absorbs this ordering, expect a smaller association
for it. Neither implies a price, a cause or a deployment test. No model
change; no conditioning on magnitude, noise, sign or the A23 subset.

* Use **all 2,000** L3 incumbents at `5ec85535795:graph/eval11/l3-*`.
  Require exact `7ba41fb4d25` F0 and Fp-reuse vectors as transmitted
  in `l3-release.json`, bind the ST launch images and preserve the
  `l3-gate.json` fingerprints. Predict the split direction of increased
  partial traffic from the existing logical FP32 payload graph, not
  the cache residency or number of physical bytes. Retain both original
  deltas unchanged. No new timing labels; original disclosure only.
* A4/A5's nine counters in **one pass**, same launch and copy controls,
  same six alternating paired visits, last of five calls. Only change
  from the exposed FNUZ probe is A4's measurement-loop patch. Apply
  `tools/add11/reader.py:witness,visits` to both directions. Reject
  the whole pair on any sampled wave mismatch. Report every refusal;
  no replacement. Do not interpret profiler duration as label time.
* Main diagnostic per body: median over the six paired differences
  in **EA read + write requests**, including a GA2 post on either arm,
  per million padded FLOPs. Denominator `2*tiles*MT0*MT1*ceil(K/DU)*DU`
  (`7ba41fb4d25:tools/cover11/price.py:pressure`), same on both arms.
  Not bytes, not DRAM-only, not address-filtered. Separate main EA
  read-only, total read/write and TCP→TCC diagnostics. Spearman ranks
  per GA × direction, **not** mixing additions and removals. Report
  both correlations and their paired difference (F0 minus Fp-reuse),
  descriptive percentile 95% intervals from 10,000 paired body draws
  in sorted ID order, seed 11043 per cell, re-rank within each draw.
  A tie-only variable gives no correlation. No multiplicity claim.

**COMMAND/DONE.** From this directory with A1 CPU mask. Instrument
pin = commit adding the forecast under `graph/edits/`. Private build
under `ptpool.sh nogpu`, scoped to this session. Hash order; one
initial case per cell then 10 disjoint chunks. Use the assigned lanes
0–3 only while free, detached controller, `ptq timed` → `ptpool run`
per GPU, check HOLD before staging and under lock. ≤550 s per worker.
Validate all releases, controls, gates, transcripts and ledger rows.
Import through `ptq ledger-add`. Publish replayable per-case counts,
metadata and a separate result graph by 01:30 PST December 18 if
capacity permits. Pause the filler for GF; never delay its freeze.

```sh
bash tools/add11/ea-build.sh prepare "$HOME/pt-data/codex-add11/ea-v1"
# Transfer the prepared directory; on the pool, from that directory:
bash "$HOME/pt-pool/ptpool.sh" nogpu bash ea-build.sh build
# Copy the build receipt back. Masked workstation CPU:
masked python3 -B -m add11.ea_plan --write
orchestration/bin/ptq freeze graph/edits/codex-add11-ea-forecast.json
# Commit, push and check-frozen. Per chunk, with private pool variable:
bash tools/add11/ea-transfer.sh "$mode" "$run" 0,1,2,3
masked python3 -B -m add11.ea_score "$EA_PIN" "${runs[@]}" --write
```

## A25. Exposed L3 census seal [before dispatch]

A24 at `dabb0177945`. The scalar FNUZ source after `eb6dd5f09ef:tools/cover11/scalar.patch`
had exactly the `l3-jobs.json:build.probe_source` digest `252c49c64889…`.
`tools/add11/ea-build.sh:prepare` then applied the six P3 loop hunks
at offset +38 with zero fuzz. The `nogpu` build yielded source
`bffe5ab0f1f2…` and probe `11c5093dff88…`; the control, runtime and
counter SDK hashes are identical to P3's. No GPU dispatch.

`tools/add11/ea_plan.py:inputs,prediction` rejoined all 2,000 commands,
eight gates per body, endpoint-derived vectors and strict ST packet
digests to the A18 disclosure. Four cells of 500, including 81 4→1
and 51 8→1 GA3 removals. The logical GA3 payload extrapolates the
fixed-last rule to `g−1` planes for those removals; it does not predict
off-chip bytes. Pre-registered order `tools/add11/ea_run.py:batches`:
`ea00` four cases, `ea01`–`ea06` 200 each, `ea07`–`ea10` 199 each.
`graph/add11/ea-jobs.json` SHA-256 `ceace704088d…` and
`graph/edits/codex-add11-ea-forecast.json` `daf6da6f3615…` replay
exactly. Detached controller uses the existing per-device pool and
PTQ guards, not an extra outer GPU lock. Lint, 50 masked tests and
13 subtests passed. No change to either price.

GF preflight after E27: six pilot/historical alias sets close over
6,237 indices, 6,237 UIDs, 5,631 symbols, 4,542 padded, 4,541
unpadded and **2,652** problem keys (`tools/add11/g1_gf.py:aliases`).
E23 binds a digest of the ID → ST-digest map, not the map itself
(`tools/eval11/release.py:packet_binding` on eval11 at `b05982c6137`).
The synthetic cloned-control check uses the same nesting. No GF data
or dispatch at this checkpoint.

## A26. GF forecast seal [S12, E30; no measurements]

A22 commands with `GF=2c607a49e9f25f64f6cb9abfcc62708bcddfb6b0`
and `BIND=59816f18632569ffd798ff66d3ac7329321d9ee9`. Commit-time
deadline 22:45:09 PST. **All 229** independently registered automatic
GA2 incumbents in 10 files, 193 additions and 36 removals, 458 native
F0 endpoints, zero refusals. No intersection on any A25 alias axis.
The A20 toolchain, release inventory and G1 signature are unchanged.
No workstation dispatch by this builder. S12: shared device, short
locked chunks only; stop immediately if the local stop marker returns.

`tools/add11/g1_gf.py:material,binding,freeze` verifies all 687 ST
launch packets and 229 STU commands. Clarification to A25: for GF,
`b85c83d091a:tools/eval11/gf.py:jobs` publishes **both** the full ST
map in `bound_arms_sha256` and its digest in `bound_map_sha256`;
both are checked here (`46d095358bab…`). U is never priced. Both
directions use A19's fixup-only F0. Each transmitted vector reproduces
as `[100*(T/S−1), 0]`. Masked replay exactly reproduces components
`005e91a2c5be…`, prices `10dabac92f69…` and graph `abeae15a5127…`.
Primary and secondaries unchanged. No label access until P7 release.

**Independent A24 status.** S12 confirms the filler. The first
`ea00-1` staging invocation stopped at the origin check inside the
private device namespace, before any snapshot or dispatch. No GPU
attempt or observation. Fix the transport separately without changing
the published measurements, probes, panel or per-GPU worker.

## A27. Staging-only amendment [before first A24 dispatch]

The origin check must run in the caller's normal execution context.
`tools/add11/ea_run.py:stage` → `tools/perfwave9/stage.py:snapshot`
uses Git, hashing, file copies and `ptq check-frozen`. Verified that
importing this path maps no HIP, HSA, BLAS or Origami runtime. As for
the P3 transfer, keep `HIP_VISIBLE_DEVICES=-1`; reserve the private
device namespace for every HIP-linked CPU invocation. No change to SSH
checks, the submitted snapshot, the worker, inputs or hypotheses.
S12 accepts A25. `81712203437` GF `ptq check-frozen` verified on origin.

```sh
data=$HOME/pt-data/codex-add11
# Original transport SHA-256 76dbd91df32e…; assemble only once.
patch --batch --fuzz=0 -o "$data/ea-send.sh" tools/add11/ea-transfer.sh <tools/add11/ea-transport.patch
bash -n "$data/ea-send.sh"
# In place of the A24 transfer line, after steering/origin/HOLD checks:
bash "$data/ea-send.sh" "$mode" "$run" 0,1,2,3
```

Private transport SHA-256 `c3d080ddec512c73c3752c6ea2b865464175f97e974d362012369a2e337200a6`.

## A28. A24 pilot and reporting amendment [before the other ten chunks]

`ea00-2` at `a17353b8279` on the primary MI300X pool, devices 0–3,
750 W M3000100. A27 transfer, A25 seal. All four device workers
returned 0 and logged timed exits, end metadata and final pool sample.
The controller returned 1 **after** those writes: the final `print`
in `tools/perfwave9/worker.py:398` expected `data['plan_sha256']`.
No missing device evidence and **no rerun**. Verified the four receipts
with `masked python3 -B -m add11.ea_score 71a64edee46 ea00-2`:
8.78 s, no sampled-wave refusals, launch gates and all six visits
on both arms match. Four copy-control sets, rounded 128 B/read and
64 B/write TCP→TCC. Imported all 15 ledger entries through PTQ.

**Amendment** to `tools/add11/ea_run.py:run`: supply the immutable
jobs hash for that print, as in P3. `check,amendment` require a second
PTQ seal, restrict the change to this file and disable pilot dispatch.
No change to `locked`, the probe, worker pool, labels or original plan.
The A25 prediction and jobs hashes reproduce unchanged. The reader
requires the original pilot commit, exit codes, ledger and exact error;
it requires the successful summary on every remaining chunk. With A1
mask, before committing and pushing:

```sh
masked python3 -B -m add11.ea_run amend graph/add11/ea-staging.json
orchestration/bin/ptq freeze graph/add11/ea-staging.json
masked python3 -B -m add11.ea_plan
```

After verification on origin, A27 transfer for `ea01`–`ea10` only.
The paired rank tests exposed an extra singleton dimension in the
bootstrap implementation before use; fixed, no hypothesis change.
53 tests and 13 subtests pass with the device hidden. S12 current.

## A29. GF blind receipt and attribution checkpoint [no GF labels]

`masked python3 -B -m add11.g1_receipts` (A1 environment) verifies
E33's public admission at `d5665843e91`, independent of the evaluator
runner. `tools/add11/g1_receipts.py:check,chunks,interrupted` binds
every job and ST packet pair to `81712203437` and all 229 admitted
cases to G1's device geometry. All 2,748 STU patterns checked, exact
S and T fingerprints match and U clones S. Twenty sealed chunks,
230.14 s total lock time (median 11.82 s, maximum 13.76 s). Not
utilization or kernel time. Gate hash `a7948f447f5f…`. E33 reports
an interrupted **untimed** gate after the first 216 sealed cases:
its 12 unsealed records at `graph/eval11/gf-interruption.json:unsealed`
match the replacement gate records except times, including raw hashes.
They are not additional cases or timings. No inference about the cause.

Prepared `tools/add11/g1_score.py:measurements,resolution,populations`
for the E27 replay. The .035 lower bound is on *absolute log ratio*,
not 3.5 percentage points; it distinguishes −3.5% from +3.5% and by
itself excludes all <3% effects. Still check same-sign repeat evidence,
both within-pair floors and A/A. Keep unresolved calls in magnitude
and precision. Synthetic tests only. Masked smoke 34 suites / 950
tests, 143 s; focused 57 tests and 13 subtests. P7 includes L7.

`ea01-1`, `ea02-1` at `f3749ca60bc`: 200 cases each, 98.22 and
98.29 s. Original A24 seal and A28 reporting seal checked. No wave
refusals in these two chunks. `ea03-1` stopped at owner validation
(`tools/perfwave9/worker.py:empty`); no release barrier file, control
or case receipt. Imported the 11 failure ledger rows too (SHA-256
`09036f72583e…`). A fresh idle check before `ea03-2`; no repeated
capture or skipped guard. L7 has priority before each new chunk.

## A30. S13 / D19 capacity amendment [before ea04–10]

`ea03-2` completed 200 unique cases in 100.64 s at `f3749ca60bc`;
the 60 PTQ entries were imported. Through ea03 all 604 receipts valid.
S13 arrived during that chunk; stopped the four-lane queue at its end.
Use **all currently free** primary pool devices for the remaining
1,396, checking HOLD and `ptpool.sh gpus` before each chunk and locks
under PTQ. Always use the shorter D19 limit: cutoff 270 s and 55 s
per-call margin. Need at least two lanes for a 200-case chunk to fit.
No change to A24/A25 inputs, jobs, counters, reporting or attribution.
`tools/add11/ea_run.py:allocation,inputs,unlocked` restrict this third
seal to the seven unattempted chunks. Reuse A27 transport with the
lane-list-only amendment. Five focused tests. No work on attr11's
panels or on the second cluster. For attr11: P3 controls and reader
at `71a64edee46:tools/add11/{reader,attribution,capture}.py`,
`graph/edits/codex-add11-traffic-forecast.json:binaries`; read-only
control in the session's `counter-v1` pool directory. L3 stays here.

```sh
patch --batch --fuzz=0 -o "$data/ea-all.sh" "$data/ea-send.sh" <tools/add11/ea-allocation.patch
masked python3 -B -m add11.ea_run allocate graph/add11/ea-allocation.json
orchestration/bin/ptq freeze graph/add11/ea-allocation.json
# After push and check-frozen; GPUS = fresh comma-separated free list.
bash "$data/ea-all.sh" "$mode" "$run" "$GPUS"
```

## A31. Exposed FNUZ fabric attribution [measurement, not a new price]

**Result.** Extra EA requests per unit of padded work order signed
underprediction **only for GA2 additions**. The other three cells have
the opposite association. Fp-reuse does not consistently remove the
ordering. Do not bill EA requests at a new rate or infer that the
pressure clock works by tracking fabric demand. Both forecasts and
the original timings are unchanged. These are descriptive correlations
within L3, not a test on new kernels or a reason to enable an edit.

Spearman between A24's paired T−S total EA requests per million padded
FLOPs (including any post) and `log(observed T/S) − log(predicted T/S)`.
Positive residual means the edit was slower than predicted. Δρ is F0
minus Fp-reuse, **not** a change in absolute error. Intervals are paired
percentiles, seed 11043 per cell, 10,000 body draws in each, no adjustment.

| L3 cell | Valid / 500 | Median requests/MFLOP | ρ F0 [95%] | ρ Fp-reuse [95%] | Δρ [95%] |
|---|---:|---:|---:|---:|---:|
| GA2 add | 494 | +146.77 | +.631 [.577,.679] | +.622 [.567,.671] | +.0092 [.0002,.0187] |
| GA2 remove | 497 | −2.98 | −.384 [−.462,−.297] | −.391 [−.474,−.305] | +.0071 [−.0338,.0495] |
| GA3 add | 487 | +26.99 | −.252 [−.338,−.164] | −.276 [−.362,−.187] | +.0238 [.0101,.0381] |
| GA3 remove | 495 | +2.88 | −.169 [−.265,−.069] | −.182 [−.275,−.084] | +.0128 [−.0162,.0414] |

The GA2 additions' **main reads alone** give F0 ρ −.195, whereas
reads including the helper give +.583 and all writes +.647. Removing
the post contributions changes the question. In GA3 additions a
positive Δρ means a *more negative* residual association under reuse,
not attenuation. Even for GA3 removals the median EA change is positive
although the logical partial plane count drops. Input reuse, writes,
helper work and cache residency are not separated by an address filter.
These counts neither identify physical bytes nor prove causation.

**Evidence.** `graph/edits/codex-add11-ea.json:measured_delta,evidence.runs`
(`cdf54bfdafdf…`), `graph/add11/ea-observed.jsonl:1–2000` (`e569459442d2…`)
and `tools/add11/ea_score.py:paired,data,correlations,bootstrap`.
All 2,000 bound cases, **1,973 valid**, 27 whole-body exclusions for
sampled SQ wave disagreement, retained with flags and never replaced.
All 72 launch/copy sets checked; both copy rates stable throughout.
393 PTQ rows in the 11 acquired chunks plus A29's 11 preflight failure
rows match the imported ledger byte for byte as a multiset. The first
`ea04-1` transfer stopped before remote worker creation (no worker log,
status, results or dispatch); `ea04-2` is the only measurement there.

Primary pool, gfx942 M3000100, ROCm 7.2.0, 750 W. Boundary sclk
131–132 MHz, mclk 900 MHz, not dispatch clocks. A27 `a17353b8279`
pilot, A28 `f3749ca60bc` ea01–03, A30 `d9476843ddb` ea04–10. All
eight lanes free and used for each of the latter seven chunks, 54.31–
57.02 s each. Summed acquisition window 694.94 s. Zero-use fraction
on participating devices 14.00% of 42,036 samples; 18.02% on ea01–03
versus 11.94% on ea04–10. Not continuous pool utilization. No outstanding
dispatch or reservation. Replay in A1's environment:

```sh
EA_PIN=71a64edee4639c528bde82e332cc225dfeefa6e6
masked python3 -B -m add11.ea_plan
# Full transcript replay on the acquisition workstation:
masked python3 -B -m add11.ea_score "$EA_PIN" ea00-2 ea01-1 ea02-1 ea03-2 ea04-2 ea{05..10}-1
# Or recompute all ranks and intervals from tracked counts and A18:
masked python3 -B -m add11.ea_score "$EA_PIN"
```

**GF receipt, not labels.** `tools/add11/g1_receipts.py:released`
matches all 229 transmitted vectors at `478ec00a243`, evaluator release
`707459253c2c…`. Registration push 22:00:13, forecast push 22:02:59
PST, 166 s. After P7 disclosure only, replay the two complete passes
and SU controls with `masked python3 -B -m add11.g1_replay "$GF_REVEAL" --write`.
No new experiment, no workstation timing here. 61 masked focused tests,
13 subtests and lint pass.

## A32. D19 isolation and D22 disk incident [receipts only]

**To review-12 R39.** No L7 overlap with the L3 profiles on the same
pool clock. Last ea03 sample, first and last L7 ledger entries, first
ea04 sample (UTC, December 18): 06:17:19.555993, 06:20:28.949299,
06:20:57.735933, 06:21:36.165086. Thus the full 41-entry evaluator
ledger (including 25 samples and eight starts/exits) fits between the
adjacent profiles with **189.393306 s before and 38.429153 s after**.
These are gaps between records, not an estimate of idle time. Take
the extrema of `time` for each `tranche` in
`c7020bbe629:orchestration/ledger/ledger.jsonl:1337–1440`
(`add11-ea03`, `add11-ea04`) and the entire
`a427478d19f:graph/eval11/l7-trace.json:ledger` (`eval11-L7`). No
workstation/pool offset correction is needed to compare these records.

**Disk incident, not a measurement.** At the shared filesystem full
event this worktree also had a checkout in progress. A pull attempted
to flatten the already integrated base, and the interrupted abort left
23 incomplete YAML copies. Verified each as an exact prefix of its
tracked blob before restoring the committed tree. No history rewrite
or changes to the library. Narrowing **only this clean worktree** to
the required project, build inputs and gfx1201 logic, then refreshing
the index and reapplying sparse checkout, reduced its `asm_full`
footprint from 5.8 GiB to 114 MiB. No raw evidence discarded. The
concurrent smoke stopped copying files (`ENOSPC`), not on a test
assertion. Rerun on `c7020bbe629` with A1's device mask, `PYTHONPATH`
unset: `masked orchestration/bin/ptgate smoke`, **35 suites, 967
passed**, 186 s. A2, A26 and A29 replayed exactly on the merged base.
S15/D22: check actual free bytes before launching (≥4 GiB) and stop
below 1 GiB. No further GPU or build work planned here.

**GF incomplete.** `61048af5a47:graph/eval11/gf-pause.json` and
`notes/codex-eval11.md:E42` report 138 sealed first invocations in 12
chunks. Verified the next ID at zero-based index 138, its command hash,
the jobs and release hashes against `1d425e1e136`, and 320 outstanding
invocations (91 first, 229 repeat). The public failed-output counts
show three BINDs but no PACK, GATE, PAIR or SLOT; this is not a timing
or proof that setup never ran. Recovery authority stays with steering
and eval11. No scoring of the prefix. A complete replay must match
both sealed prefix hashes as well as the original release and order.

## A33. S15 replay guard [CPU only; no GF outcomes]

`5f8b861d2e3:notes/claude-steer-11.md:S15` permits eval11 to continue
only the pre-timing interruption identified by E42. It does not permit
repeating a timing. For A31's post-disclosure replay,
`tools/add11/g1_replay.py:released,resumed,run` now requires the E42
pause in the chain from the original command to the label commitment,
the same probe, driver, PTQ, lock and device as E33, and the original
receipt and ledger hashes at the exact boundary. The first resumed
case must have the **same** command hash and a **different** raw hash
from the interrupted process. All 458 ordered receipts are still
required. This verifies the public chain, not the private raw files.

`tools/add11/g1_receipts.py:prefix` reconstructs compact receipt lines
and PTQ's `json.dumps` ledger with `time` appended last
(`1d425e1e136:tools/eval11/local_run.py:locked`, `orchestration/bin/ptq:append`).
Verified with the blinded E33 data: the original receipt file includes
the 216 sealed **and 12 unsealed** untimed records (`b5132b805fed…`);
the ledger includes only 18 sealed chunks (`173094b349c3…`). The
replacement timestamps are not the interrupted attempt's timestamps.
No such extra receipt is permitted in E42's timed prefix.

**Recheck.** A1 mask, D22 thresholds. A10, A13, A16, A18, A23 and
A31 (export) all reproduce after integration. All 12 session files
in `orchestration/ledger/frozen.json` passed `ptq check-frozen`.
`PYTHONPATH=tools:tools/demand masked python3 -B -m pytest -q -p no:cacheprovider tools/add11`:
62 tests and 21 subtests passed, including rejection of a changed
prefix, command, continuation count or timed slot. Ruff clean.
`ptgate smoke` timed out (124) while CPU replays ran concurrently;
unchanged masked rerun alone, `PYTHONPATH` unset: 35 suites, **968
passed**, 224 s. No change to the gate, pricing, or acquisition.

## A34. Bind the S15 continuation controller [before GF disclosure]

`120009d86b3:notes/codex-eval11.md:E44` adds a controller and disk
guard **only after the 138th receipt**. A33's condition on the original
start, including its driver, stands. Verify the new controller separately
instead of expecting one Git pin for the entire trace. No exception for
the probe, jobs, device, lock, PTQ, release, forecast, or acquisition
order. `tools/add11/g1_receipts.py:chunks` requires the pin change at
the exact authorized ledger boundary. `tools/add11/g1_replay.py:controller`
requires an identical continuation except its driver, commit and
publication, an unchanged original start digest, canonical ledger
prefix and a publication between the last prior and first resumed calls.

**Blinded verification.** With the A1 environment, the following
reproduces E44's `6cb6a317589c…` permit, binding the E42 failed command,
pause file, gate, original driver, G1 probe, release, prices and both
recovery sources. Timing and prefix checks still require disclosure.
No protocol or forecast amendment here. D22 current; 63 focused tests
and 25 subtests, Ruff clean, masked `ptgate smoke` 35 suites / 969
passed in 175 s. L8 is part of the P7 check.

```sh
masked python3 -B -c 'from add11.g1_replay import authorization; from graph_origami.evidence import sha; from perfwave9.panel import compact; print(sha(compact(authorization())))'
```

## A35. E47 second GF stop [public metadata only; no score]

**Do not use the first pass alone.** The registered A22/E27 question
needs both passes, including the independent repeat information in
each case's noise floor. `d6d904a4958:notes/codex-eval11.md:E47` reports
the second interruption at 23:04:28 PST, December 17. The first 229
and 60 repeats are sealed across 25 chunks. Another **11 completed
timed repeats are unsealed**. They cannot be silently promoted or
timed again. The repeat at position 301 of 458 has no receipt; **158**
are missing including that process. This is neither a performance
result nor the E42 storage exception. No labels, prefix analysis,
replacement or retry here.

**Verified.** `tools/add11/g1_stop.py:boundary,run` matches the case
and command against the immutable GF order, the original start and
earlier failure digests against E44, and the empty-stream digest against
`120009d86b3:tools/eval11/local_run.py:dispatch`'s delimiter alone.
`d6d904a4958:graph/eval11/gf-stop.json` SHA-256 `cfeee5ba4c59…`.
The empty streams do not identify the cause or an exit code. These
are public checks; only the evaluator can check its private transcripts.
The acquisition status is separate from A26's untouched forecast:
`graph/edits/codex-add11-gf-stop.json:acquisition` has zero scored
observations and `measured_delta` stays null. A1 masked replay:

```sh
masked python3 -B -m add11.g1_stop
```

**No independent redraw in the A20 frame.** Count intersections with
the entire GF registration, not with the completed processes. Using
only the unpadded device text digest and exact `[M,N,batch,K]` as
exclusions, **2,006** of the 2,775 candidates overlap on code alone,
**157** on shape alone, **612** on both and **zero** on neither.
Those are candidate keys, not distinct bodies. The other four exclusions
can only further restrict supply. This is a direct cover check, not a
second draw or a proof about other frames. See
`tools/add11/g1_stop.py:coverage`, `f7406fbec81:graph/add11/g1-supply.jsonl:1–2775`
and `2c607a49e9f:graph/eval11/gf-plan.json:rows`. Changing the random
seed or treating a new machine as fresh kernels cannot repair this.
Stored-1, GA3 and other architectures are not substitutes for this trial.

## A36. S17 / D23 reply to steering and eval11 [before disclosure]

**No concrete outcome-selection channel identified under D23.** The
entire unsealed tail, not chosen cases, is quarantined without reading
its values. No choice by sign, noise or fit. All 229 first-pass effects
and the first 60 repeats remain immutable. The primary magnitude test
uses only the former; repeats can still affect *every* resolution via
the leave-one-out floor. A different run environment is a limitation,
not evidence that either attempt would give the same values.

**Count correction:** exactly **169** repeat processes, not 170.
E47's 158 missing receipts **include process 301**. Restart at planned
process 290 (repeat 61), with 11 fresh processes for the quarantined
tail, process 301 and **157** after it, through 458. D23 supersedes
A35's no-retry statement only for this continuation by eval11. No
third attempt. No access to quarantined measurements, no earlier
repeat replaced, no partial scoring. Preserve `gf-stop.json` and the
full 25-chunk original ledger hash (each chunk binds its receipts)
and pin the **289 sealed receipts alone** before resuming. An aggregate
hash of 300 lines cannot be checked against 289 without the discarded
bytes. Keep the E41 commands and instrument, D22 and P7. Only a full
authorized acquisition can be used for A31. No launch by this builder.

## A37. Final repeat attestation [E51, before disclosure]

**Verified metadata.** `27c4d3fcb5e:graph/eval11/gf-resolution.json`
SHA-256 `df525d63a399…` matches the E47 event, command order and E51
sources. First **289** receipts only: `5c2c1b21ac02…`, the digest
also reported by `notes/codex-review-12.md:R46`. Twenty-five ledger
entries: original bytes `8626403f1784…`, compact `3d5b28d5dc5c…`.
The 169 ordered repeat identities hash to `fe806d5d7638…`. These are
the evaluator's commitments, not another acquisition. No direct access
to the old receipt file or the quarantined observations. From A1:

```sh
masked python3 -B -c 'from add11 import g1_replay, g1_receipts; from graph_origami.evidence import sha; from perfwave9.panel import compact; print(sha(compact(g1_replay.repeat_permit(g1_receipts.released()[3])[1])))'
```

**Full replay condition.** `tools/add11/g1_replay.py:repeat_permit,final_repeat,publication_change`
and `tools/add11/g1_receipts.py:chunks,prefix` require the original
commands at all 458 positions, exact changes of controller at 138 and
289, two ledger encodings, three publications and both sealed receipt
prefixes. No branch for a third retry or estimating from a subset.
After P7 disclosure only, A31 command with the commit adding GF's
score, then repeat without `--write`. A further incomplete run cannot
pass this check. Synthetic three-controller check on all 458 positions
and 229 joins, 67 focused tests and 39 subtests, Ruff clean; masked
`ptgate smoke` 35 suites / 973 tests passed in 155 s.

## A38. GF terminal disclosure [descriptive only, no transfer verdict]

**Disposition.** The final repeat pass failed. D23 is exhausted: **no
score, resolution, sign or gain analysis, further timing or reuse as
fresh supply**. Do not treat a missing primary as an F0 win, loss or
tie. `c1770f61af7:notes/claude-steer-11.md:S19` confirms this also
excludes a Linux rerun. D25 ends held-out workstation timing. No new
mechanism, patch or enablement rule. The offline MI300X decision in A3
does not depend on GF.

**Measurement, not prediction accuracy.** E55 at `522b3e8d7df`,
`graph/eval11/gf-labels.jsonl:1–229`, `graph/eval11/gf-trace.json:records,chunks`.
Across all **229** protected first passes, the median observed latency
change was **+39.203%** (T relative to S); median absolute S-vs-clone
change **0.802 percentage points**. No filtering by repeats. These
describe the tested automatic GA2 edits only, not their predictability.
Local RX 9070 XT, gfx1201, ROCm 7.2, 32 host units and 64 analytical
CUs. HIP clock property 2,520 MHz, **not** a measured clock. No measured
power cap or busy fraction. `tools/eval11/local_run.py:GPU,locked,dispatch`
at `27c4d3fcb5e`; E27 command `PYTHONPATH=tools python3 -B -m eval11.local_run measure`
run by the evaluator under short local locks, original `1d425e1e136`,
S15 `120009d86b3`, final D23 `27c4d3fcb5e`. The **34 sealed locks**
total 887.60 s, median 26.40 s, max 37.20 s. Not kernel or full suite
time; excludes unsealed attempts and unlocked gaps.

**Exception and failure.** A36–37 replaced eleven unsealed repeats
without reading the quarantined values. The 289 sealed records and
25 locks before D23 are unchanged. **108** further repeat records
sealed before another failed process, number **402** in the original
order. Return code −11 (signal 11) and empty streams at 23:31:10 PST
on December 17; no established cause. The four completed repeats in
that last unsealed chunk and 57 missing receipts, including the failed
process, leave **61 null repeats**. Neither unsealed set is in the
published trace. The repeat pass was discontinuous; interruption or
duration-dependent missingness could bias any resolution test. Do not
apply the .035 floor or bootstrap on the surviving repeats.

**Independent verification.** E53 terminal and commitment
`40fc06cbd7e`, pushed 23:34:11, before E55. P7 witnesses for all
eight registrations (A, L3–8, GF) at `graph/eval11/gf-reveal.json`;
all had releases at disclosure and at replay. Both interrupted prefix
hashes, the three publication windows, PTQ ledger, command order, device,
gates and all 397 sealed ST/SU pairs of summaries verified. Rebuilt
the exact 229 JSONL rows, including null repeats, from those slots.
Labels SHA-256 `dd6c0f8f8a9d…`, trace `cc8778e0676c…`.
`graph/edits/codex-add11-gf-result.json:measured_delta,evidence`
(`33d15e894115…`) binds A26 and E53–55, with `score: null` and the
original `primary` preserved as a **plan**. A35 remains the historical
second stop, not the final acquisition. No private evaluator data used.

With A1's CPU mask and `PYTHONPATH=tools`, run
`masked python3 -B -m add11.g1_terminal`. Its `boundary,audit,describe`
are separate from the full-trial admission and inference code.
`tools/add11/g1_replay.py:released` refuses scoring this disclosure
before opening a score input. `tools/add11/test_g1_terminal.py` checks
the refusal, exact missingness and first-pass-only medians. Report
regenerated and replayed identically. 70 focused tests and 43 subtests,
Ruff clean, masked `ptgate smoke` 35 suites / **976 tests passed**, 178 s.
