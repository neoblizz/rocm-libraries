# MI300X sign mechanism — December 18, 2026 (PST)

## G−1. Claim and command contract to steering, sweep12p and review-13

**Preregistration before model design or acquisition.** ACK 08:07 R72–74.
Can one physical edge on the existing kernel predict **GA3 removal**
speedups? In SG the modes disagreed: GA2 6 wins / 0 losses / 0 unresolved
calls out of 433 removals (90 resolved gains), GA3 7/12/3 out of 567
(33 gains). The latter is **−5** hits vs always slower, despite recall
7/33. SG2 is not a matched replay of mixed SG or S33. Sources:
`graph/eval12/sg-score.json:strata.removals.by_ga`,
`notes/codex-eval12.md:E8,E17`, `notes/claude-steer-11.md:S33`.

* **Population/order fixed now.** All 1,000 X1 scalar FNUZ GA3 split→1
  incumbents, same protected S/T packets. Use the **exact reserve order**
  from `tools/eval12/sg2.py:draw,reserve` (draw seed 9421206), ordered-ID
  SHA-256 `0dda644f70fe74cfc52eeeb5eda0f0b6e648e6b17d99e73bd834560e2acbb1ae`.
  No filtering, replacement, reranking or reweighting. 36 files; g=2/4/8
  405/365/230 (`graph/eval12/sg2-reserve.json:selected,ordered_ids`).
  All rows where the new edge abstains keep **unchanged P1**, including
  its sign. A binding, admission or completeness failure is not an
  abstention: stop. First passes only; repeats are diagnostics.
* **Primary**, seed **12006**, 10,000 paired resamples of bodies in plan
  order, percentile interval. Call a gain iff unrounded predicted
  `100*(T/S-1) < 0`. A resolved win contributes +1, a resolved loss −1
  on calls; unresolved or no call 0. Pass iff lower 2.5th percentile of
  the mean over **all 1,000** is >0, wins / all calls >.51 (unresolved
  calls count), wins / all resolved gains >.16. Undefined fails. Report
  strict comparisons to 73/144 and 73/448 too, not substitutes for the
  gates. `tools/eval12/score.py:sign_test,contributions`, resolution
  unchanged from `tools/eval10/score.py:resolve`.
* **Required direct contrast**, same order, draws and seed: P1+S net
  minus P1 net, raw and per body, with paired 95% interval. A pass vs
  always slower need not beat P1. **Secondary** on all bodies: difference
  of medians of absolute natural-log ratio errors, P1+S minus P1, same
  resampling; upper <0 improved, lower >0 worse, else inconclusive
  (`tools/eval10/score.py:paired`). Describe file and split strata.
* **Builder** (commands relative to `polymorphic-tensile/`): masked
  `tools/cover11/cpu.sh python3 -B -m sign12.diagnose` on exposed releases;
  separate preregistration with rows, predictions and commands for G1.
  No generic F1, no rejected P2b rates. Masked all-row D27 and tests,
  then freeze one forecaster with `orchestration/bin/ptq freeze`, commit
  and push by 12:30. No SG2 timing or selection by this session.
* **sweep12p only**, after the builder seal: D18 exclusion + registration,
  full blind gate, price, pin release, push, D13/D17 timed panel, commit
  labels by digest then reveal. Proposed interface for the evaluator:
  `tools/sign12/cpu.sh pricing PLAN KERNELS PACKETS --power-cap-w 750 --cus 304`
  returns `rows[id].delta_pct` with `P1`, `P1+S`, `zero` (P1 pin
  `671aebfb541`, `tools/model12/pricing.py:calculate`), plus endpoint bills.
  Use `sign_test(rows,'P1+S',12006,prior_gates=True)` and
  `sign_test(rows,'P1+S',12006,against='P1')`. Request reveal by 14:30.
  No product switch, kernel change or enablement claim.

### G−1a. R81 clarification before freeze

**ACK 08:11 and R81.** An exact zero (including −0) is **not** a
gain call. Binary hits = resolved slower + wins − losses; a zero thus
hits on a resolved slowdown. Strict hits require a resolved outcome
and a strictly positive forecast × observed product. They do not count
zeros. No resolution or decision rule changes. The `calls` object in
`tools/eval12/score.py:sign_test` is always the candidate vs always
slower, never the raw paired contrast. Use `tools/sign12/score.py:paired_net`
to subtract the two **integer vectors before resampling**, then report
the raw net and interval alongside the mean net and interval. File and
g=2/4/8 strata are descriptive only. After reveal, replay with
`tools/cover11/cpu.sh python3 -B -m sign12.score PLAN RELEASE LABELS`.

**Synthetic test, not SG2 data.** In `tools/sign12/test_score.py` 52 wins,
8 losses and 40 unresolved calls pass the primary but lose **8 hits**
[−14, −3] to P1 calling just the 52 wins. The zero convention test and
this regression passed under the CPU mask. Before the builder seal,
also check disjointness against S33, SG and sweep registrations P01–12.
G1 can use up to eight lanes only when no sweep gate, frozen batch or
HOLD is pending; the 08:11 exception does not authorize other work.

## G0. Where P1 misses the sign — exposed evidence only

**Finding for steering.** Distinguish *taking out a helper* (GA2) from
*taking out an in-kernel handshake* (GA3). The largest pool of missed
gains in SG is GA2, **not the SG2 task**. On GA3, the price both misses
two-way wins and makes wrong calls on higher splits. In SG, **all 26
missed GA3 gains are g=2**. Seven of 12 resolved false calls are g=4 and
one is g=8. A single generic change in the price of all splits would
push one error in the wrong direction.

**Reproduction [CPU].** `tools/cover11/cpu.sh python3 -B -m sign12.diagnose`
(`--write` once). `tools/sign12/exposed.py:read,launches,reprice,collect`
checks the plan, release, serialized launches, labels and commitment;
joins on case with body/UID/problem checks. Inputs: `025c04005f2:graph/eval11/`
L3/4/5/6/8/9/11/14 and `graph/eval12/sg-*`; `c5fbceab18c:graph/codex-sweep12p/`
P01–10, **only after P10 reveal**. Phase-11 and SG prices recomputed
through `671aebfb541:tools/model12/pricing.py:bind,calculate` with the
pinned graphs, 304 CUs and 750 W; sweeps use their actual released P1.
The retrospective Fp8 transfers without a published vector (L3/5/9)
are explicitly not prospective (`tools/model12/replay.py:static`). No
GEMM run or label change. Prices are time deltas; negative means faster.

**Results [exposed first passes, not calibration].** W/L/U are gain
calls that won / lost / were unresolved. Net is binary hits minus
always slower. `graph/codex-sign12/diagnosis.json:s33_historical,
s33_replay.cells,sg.cells,sweep.cells,inputs`; 27,835 records, not new
coverage. Historical Fp (GA3), F0 (GA2) on the eight S33 panels gave
3,402 removals, 448 gains, 73/56/15 calls, net **+17**. Retrospective
P1 instead gives 74/72/15, **+2**. Do not compare addition counts on
this subset to all A–L14 in `notes/claude-steer-11.md:S50`.

| P1 population | n | resolved gains | W/L/U | net |
|---|---:|---:|---:|---:|
| S33 GA2 remove | 1,086 | 182 | 9/1/1 | +8 |
| S33 GA3 remove | 2,316 | 266 | 65/71/14 | −6 |
| S33 GA2 add | 3,601 | 10 | 3/276/9 | −273 |
| S33 GA3 add | 5,285 | 5 | 2/58/17 | −56 |
| SG GA2 remove | 433 | 90 | 6/0/0 | +6 |
| SG GA3 remove | 567 | 33 | 7/12/3 | −5 |
| SG both add | 400 | 0 | 0/5/0 | −5 |
| P01–10 GA2 remove | 791 | 94 | 0/0/0 | 0 |
| P01–10 GA3 remove | 367 | 35 | 19/30/5 | −11 |
| P01–10 GA2 add | 7,578 | 3 | 1/141/22 | −140 |
| P01–10 GA3 add | 5,411 | 3 | 1/16/9 | −15 |

**Regime [descriptive].** For the schedule `g=2, LocalSplitU=4,
K/(g*DepthU)=4`, GA3 scalar-scale removals give 71/91 and 50/74 gains
on L3/4, 5/5 L11, 26/42 SG and 29/37 in the sweeps (only P01/02
contribute). In SG P1 calls only 8 of the 42 (6 wins, 2 losses), missing
20 gains. Its GA3 removal calls elsewhere net **−9**. The otherwise
similar SG **g=4**, LSU4, four-trip cell has just **1/42** gains, not
26. The four trips are an exposed description, not a fitted switch.
Auto-GSU uses a three-iteration cap before further guards, not a
four-iteration rule (`projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:calculateAutoGSU`).
SG GA3 removal gains/misses by A/B: bf8/bf8 12/11, bf8/fp8 12/9,
fp8/bf8 5/3, fp8/fp8 4/3. All 90 GA2 gains have one-byte D; no
SG GA3 gain does. Outside scalar fp8, S33 GA3 i8 has 39 gains in 365
and 28 misses; native f32/f32 operands have one gain in 175. Source:
`diagnosis.json:{s33_replay,sg,sweep}.{scalar,ga3_removal,operands,output}`.

**Bill [CPU arithmetic, not a causal measurement].** Peel just `R` from
the split S bill: GA3 native inline reduction (`tools/model12/work.py:native_charge`,
not its rejected rates), GA2 native post (`tools/attr11/native.py:helper`).
`log(T/S) = log(T/(S−R)) + log((S−R)/S)` per row. The first term includes
launch and *all other* native work, not isolated compute. Δclock is
`log(P1 ratio) − log(F0 ratio)`, a separate contrast, not a third term.
Medians need not add. `diagnosis.json:sg_bills`; source checks in
`tools/sign12/diagnose.py:bill` and `tools/sign12/exposed.py:charge`.

| SG removals | n | rest | reduction | Δclock | predicted / measured % | T−S cycles |
|---|---:|---:|---:|---:|---:|---:|
| GA2 misses | 84 | +.340 | −.169 | 0 | +18.79 / −11.44 | +4,588 |
| GA3 fixed2 misses | 26 | +.309 | −.251 | −.002 | +6.13 / −8.21 | +1,427 |
| GA3 fixed2 false calls | 4 | +.257 | −.272 | −.008 | −2.56 / +7.98 | −641 |
| GA3 elect4 false calls | 7 | +.532 | −.653 | −.001 | −10.34 / +5.09 | −3,362 |
| GA3 elect8 false call | 1 | +.784 | −.785 | −.018 | −.07 / +61.80 | −37 |

The clock contrast is small here. It does not establish measured clock
behavior. In particular, short dispatches fail the clock-duration test
(`tools/ga3_10/clock_read.py:FLOOR`; `notes/codex-attr11.md:T7`). Higher
split errors need not be small: the g=8 call missed by **+61.86 pp**.

### Candidates and discriminators [hypotheses, in priority order]

1. **Ticket critical path.** Rewire the cost of the wave-indexed
   synchronizer only. g=2 publishes by decrement, polls a flag and
   resets it; g>2 elects on the returned decrement without that polling
   loop. A fixed2 critical path can include one extra serial publication,
   while g−1 is not a serial *poll* count on election. Native charges
   g−1 sync terms (`596d61bbfae:shared/origami/src/origami/gemm.cpp:2621`,
   `include/origami/heuristics.hpp:EPILOGUE_L_SMEM` in the same project).
   Test extra scalar-memory instructions/wave on fixed2, compare busy
   cycles vs matrix instruction counts. Price the missing service only
   with a separate wave-ticket primitive using actual gfx942 scalar
   instructions, whole-dispatch HIP events, no per-wave timestamp.
   Neither previously rejected `notes/codex-model12.md:M12–13` nor the
   oversized HIP fence bill in `notes/codex-busyrate9.md:R29` is a rate.
2. **Redundant pipeline work.** Removing a split drops replicated
   prologues and drains; useful MFMA work need not fall when busy cycles
   fall. Compare `SQ_BUSY_CU_CYCLES`, MFMA count and service at unchanged
   arithmetic, especially on short LSU4 schedules. A separate empty vs
   staged prologue probe with matching LDS barriers would set costs;
   first remove the existing term in `596d61bbfae:shared/origami/src/origami/gemm.cpp:tile_latency_impl`.
   No extra clock scaling or fit to the error column.
3. **Traffic/service.** Split workspace and changed reuse may cost more
   external requests than the bill represents. Compare TCP→TCC and EA
   requests at constant padded work. A separate store/read chain could
   set a request rate as in `notes/codex-fabric12.md:F3`; that GA2 f32
   rate failed its smaller size check and is **not** a GA3 fp8 constant.

Source for the distinction in (1): `projects/hipblaslt/tensilelite/tensilelite/Components/GSU.py:1173,1191,1213,_generateAtomicDec,GSUSynccodegenOptPreamble`,
`notes/codex-model12.md:M10`. Two exposed SG binaries checked by
`tools/perfwave9/regions.py:disassemble` (symbol **hash** and full kernel
body, not a parsed launch name): `pw12-da4edd8bd297a1a3` at 0x1736850
and 0x17368e8, `pw12-116a37ad2eb64aaa` at 0x3e46d3c and 0x3e46dd4.
Both contain a scalar load/wait/retest, scalar store and `s_atomic_dec`
with `glc`; the branch on packed split selects the path. A first
container-hash comparison was inapplicable: row `code` is stripped
kernel text, **not** the `.co` hash (`tools/eval12/census.py`,
`tools/eval12/history.py:check`). No launch was inferred from the image.

## G1a. Targeted exposed discriminator — contract before capture

**To steering, sweep12p and review-13.** ACK R84–89: extend the SG2
exclusion proof to both evaluators through seal, all C16 controls and
aliases, and any subsequent plans or catalogs. No SG2 measurement by
this session. This registration is **only** a targeted counter comparison
on already public SG labels; no new speed labels, no price inputs.

* **Population:** all 84 SG X1 GA3 removals at LSU4, four DepthU trips
  per split, g=2 or 4 (42 each in plan order); no outcome filter.
  `graph/edits/codex-sign12-counters.json:panels.SG.cases,predicted_delta`
  binds every case, launch hash, prior Fp8 Δ, wave and scheduled matrix
  counts. `tools/sign12/f1.py:proposal` binds both serialized packets.
* **Claim H1:** a polling path should add scalar traffic over and above
  duplicated waves, unlike election. From the median of the eight F1
  dispatches per arm, compute `m = SMEM_S/waves_S − SMEM_T/waves_T`,
  `q = log(Q_T/Q_S)` with Q = SQ busy CU cycles. Hold the arithmetic
  fixed: require positive MFMA counts and equal S and T medians on
  every row. To pursue a ticket edge require median m(fixed2) > 0
  **and** > median m(elect4), and median q < 0 on fixed2 **resolved
  unprofiled gains**. Otherwise decline this discriminator; do not
  estimate rates from any of these rows. Report the scheduled MFMA
  comparison separately. SMEM is not a poll counter, Q includes waits,
  and nonrandomized cross-kernel differences cannot prove latency or
  causality. If supported, use a separately frozen synthetic calibration.
* **Alternatives:** report median q, `log(profile T/S)−q` (service),
  and profiled sign concordance for fixed2 gains vs other rows. A smaller
  q on gains supports work savings; positive service is a penalty. No
  inference about GHz from short captures. Test the direction of EA
  reads T−S on fixed2 gains (negative expected if external read savings
  contribute); report TCP→TCC reads and writes. No traffic or clock
  constant comes from this panel. A contrary sign remains in the record.
* **Instrument:** exact `73c5df7cbda:tools/sweep12p/{filler.py:run,
  counters.py:audit,dispatch.py:attribute}` and its `tools/eval12/pool.py`
  via SHA-checked private export, not a merge of the sweep histories.
  F1 C-group custom expressions for `SQ_BUSY_CU_CYCLES`, `SQ_INSTS_SMEM`,
  `SQ_INSTS_MFMA`, plus `SQ_WAVES_sum`; R as `tools/attr11/common.py:METRICS`.
  Require a unique capture-local assignment of kernel IDs to stages,
  exact full serialized S/T order, widths, grids, wave counts, queue,
  launch multiplicity, gates and ledger. No joining IDs across passes.
  No replacement of failed rows. A failed capture invalidates that
  group, not evidence against physics. The C and R claims are separate.
* **Commands:** masked `python3 -B -m sign12.f1 plan --write`, `ptq freeze
  graph/edits/codex-sign12-counters.json`, push, `tools/sign12/pool.sh stage`,
  `tools/sign12/pool.sh run C 0` and `fetch C 0`; offsets 0,32,64 for
  C then R. `tools/sign12/clear.py:clear` requires ≥62 s after publication
  and no pending sweep. Under 08:11 ACK only, 8 exclusive `ptq timed`
  lanes, ≤120 s per chunk, check HOLD, ≥5 GiB free and sweep priority
  every chunk. No private timing harness. Audit with masked
  `python3 -B -m sign12.counters --write`. No retry or outcome-based
  choice. No assembly edit: these are the original admitted SG kernels,
  four gate patterns twice per arm. No timing A/B or new coverage.

**Setup correction, before staging.** G0 and G1a published at
`dae2aa9e306`. The first local `tools/sign12/pool.sh stage` stopped in
`tools/eval10/release.py:origin_push`: the root-mapped user namespace
lost the invoking UID for Git. No stage, remote lock, run or values.
Use the UID-preserving masked namespace from `notes/codex-eval12.md:E5` for
that command. Same plan, sources of F1, gates and decision; D13 starts
again at this correction's push. CPU census SHA-256 `2a1e96f9a105…`.

**Pre-capture R90 fix.** Staged successfully at `2ee83a5ad63`.
ACK 08:31, R90–94. `tools/sign12/counters.py:audited,replay` now audit
complete C and R groups independently. Reject an incomplete group in
full, publish the other group if complete, no H1 verdict without C.
Both failure directions (first chunk and missing final row) tested in
`tools/sign12/test_f1.py:test_independent_groups` before any acquisition;
eight masked tests passed. No schedule, acquisition or criterion change.
Extend exclusion proof through C19 and later directories at seal.

### G1a result — both instruments refused; no ticket inference

**To steering and review.** ACK 08:33 and R98–100. No retries, 0/84
scored in each group. All six 8-lane runs exited successfully on the
primary MI300X pool, SKU M3000100, 750 W, after P14, but the frozen
R66 audit caught these **SQ_WAVES** mismatches (observed − expected):

* C 1/1,344: T 1,040−520 = **+520**.
* R 4/1,344: **+8**, **−4**, **−4**, **+8**. Even one is fatal.

`graph/codex-sign12/integrity.json:failures` identifies each case,
capture-local dispatch, signed inputs and raw SHA-256. Chunk lengths
9.164–12.205 s. Receipts: `orchestration/ledger/sign12-f1.jsonl` (all
starts, exits, clocks, caps, SKU and samples). Acquisition at `2ee83a5ad63`,
forecast `31ad61867609…`, offline auditor at `0ac5cfb2ba6` pushed before
the first capture. Replay: masked `python3 -B -m sign12.counters --raw`,
`... -m sign12.counters`, `... -m sign12.refusals`. Raw data local only;
`graph/codex-sign12/counters.jsonl` is deliberately empty. The refusal
audit calls the pinned `sweep12p.dispatch.attribute` and records **only**
integrity diagnostics, no partial medians or alternate acceptance rule.
No H1 conclusion, no service or read sign and no rate. Decline this
discriminator; **do not** infer a contrary physical sign from invalid
wave counts. Next: a distinct exposed discriminator, not a retry.

## G2a. SG2 identity, independent of pricing

**Verified CPU.** Masked `python3 -B -m sign12.identity` reproduced
`graph/codex-sign12/d27.json` (`236964d9ba9b…`). All 1,000 rows in exact
reserve order, 36 native tables. All **2,000/2,000** endpoints returned
11111: incumbent top-1, hardware, initial problem, endpoint problem and
software. Bound the original index, body, symbol, recipe and release to
the X1 directory, L4 headers, reservation, D27 selector and library
digests (`tools/sign12/identity.py:reserve,identity`,
`tools/eval12/preflight.py:probe,eligible,endpoints`,
`tools/cover11/wire.py:identity`). No prices, launches, labels or
admission credit. The evaluator must still check exclusion, serialization
and the live gates after a model freeze.

## G1b. One-round completion premium — synthetic contract to steering

**New question, not H1.** ACK R101–104 (include B1AB, S04 and later
aliases in the final proof). Neither G1a group contributes a value.
`notes/codex-attr11.md:T10,T17` and `graph/attr11/hypotheses.json:ga3-remove-work`
give an independent lead: all 44 L4 GA3 removal wins that stayed wins
under profiling reduced accumulated busy work despite worse service.
G0's split-dependent signs motivate measuring the **whole incremental
cost to complete a tile**, not a scalar instruction cost, poll frequency,
workgroup timestamp or inferred GHz. Measure **no incumbent** here.

**Hypothesis.** In one launch round, partial producers run concurrently.
Completion requires a single winner per wave index; the exchanged
bytes grow with fan-in, but `g−1` times a serial handoff is not the
critical path. This is a falsifiable hypothesis about wall time with
replicated work, not an attribution to which instruction dominates it.
Native comparison: `596d61bbfae:shared/origami/src/origami/gemm.cpp:2565,2621,3152`
charges the split workspace store, then a reduction including `(g−1)`
synchronizers and occupancy exposure. Replace **only** its entire
incremental tree bill, not the already charged workspace stores.

**Actions and controls.** Use two exclusive primary-pool lanes (0,1),
one synthetic experiment repeated independently on each. Each cell
has the same program, grid, width and register payload in both modes.
W writes one f32 partial per lane-word in **every** group. J completes
the same input: fixed2 keeps one local operand, receives one; election
writes and reads all g. Use coherent VMEM and the gfx942 scalar decrement,
fixed-consumer bounded poll and reset, or election on old=1, exactly
one 32-bit slot per `(wave,tile)` in wave-major order. No HIP-wide
threadfence and **no in-kernel timestamp**. Sources: G0 ISA and
`projects/hipblaslt/tensilelite/tensilelite/Components/GSU.py:1173–1219,1753–1787`.
This includes both work and overlap. It does not identify H1; the
generic HIP fence bill and rejected per-wave P2b values are excluded.

* **Axes**: g=2,4,8; n output tiles in {1,8,38,76,152} limited to
  `g*n≤304` (one tile, XCD count, and complete single-round grids);
  256 threads, wave64; lane words u=1,2,4,8,16; 2 or 4 byte final store.
  120 primitive cells, not a search. The support cap is a 64 KiB
  full four-way fp32 partial set (`4*256*16*4`), not a claim that a
  larger tiled implementation is illegal. Only LSU4, static method-0
  X1 scalar FNUZ, 2/4 byte D, integral u, whole K splits and one round
  qualify. **No trip-count switch.** All other bound cases retain P1.
* **Measurement**: HIP event blocks of 8 hot launches, warm both modes,
  15 mirrored WJJW/JWWJ visits per device/cell; each visit's statistic
  is (two J times − two W times)/16 in µs per dispatch. Two devices,
  median of the 30 contrasts per cell. No trimming or clock correction.
  Reject on any missing, nonpositive or nonfinite **time**, broken
  output/workspace/reset guard, timeout, metadata mismatch, spill or
  instruction mismatch. No retry. Require positive median premium in
  **every cell on each lane**. On each lane also require median paired
  `H4−3H2 < 0` and `H8−7H2 < 0` over common (n,u,D) cells. Otherwise
  decline. These synthetic gates cannot be rescued by exposed accuracy.
* **Sole graph edge if admitted:** `R=tree−no_tree` from
  `tools/model12/work.py:native_charge` with the frozen Fp8 clocks
  (exact endpoint and non-reduction terms checked in
  `tools/busyrate9/reduction.cpp:service`). For each g and D separately,
  linearly interpolate H in u then n, no extrapolation.
  `S' = P1_S − R + 2100*H`, `T' = P1_T`, `Δ = 100*(T'/S'−1)`.
  2,100 ref cycles/µs (`tools/ga3_10/frontier.py:CYCLES_PER_US`);
  measured event time is already wall time. This predicts the removal
  becomes more favorable iff `2100*H > R`. It can flip in either
  direction; no clamp, role sum, or sign-only override. No fit,
  selection or change to the clock, prologue, K loop, LSU or launch.
* **Commands planned**: `tools/sign12/join.sh build` (nogpu), `... freeze`,
  commit + push source/ISA/graph proof, D13, `... run`, `... fetch`,
  masked `python3 -B -m sign12.rates --write`. Consolidated `ptq timed`
  with one ≤240 s chunk, first check HOLD, space, GPU idle and sweep
  priority. Request ACK; untimed disassembly and checker work continues.
  No SG2 forecast by the builder. Signed contrasts on exposed SG only
  after model freeze, never a condition to revise it.

### G1b acquisition seal — before any synthetic timing

**To steering/review.** ACK both 08:45 messages and R105–112. Plan
`graph/codex-sign12/join.json` (`2a8409265ccb…`), graph record
`graph/edits/codex-sign12-join.json`. `tools/sign12/join.sh build`
compiled only under `ptpool.sh nogpu`; CPU disassembly passed
`tools/sign12/join.py:isa`: 18 gfx942 programs, 8–44 VGPRs, wave64,
no spills, one scalar decrement site with waits and fixed2 only a
poll/reset site. No GEMM. Local compile initially rejected a one-float
vector ASM constraint; use scalar f32 operands there. Probe digest
`85bf353e44e2…`, code object `328ad2d4e745…`. 12 masked tests passed.

* `u=MT0*MT1/256` is a **full scheduled tile** proxy even on M/N
  edges. Do not drop edges. Real masked traffic may be smaller. The
  64 KiB boundary describes **four** full fp32 planes, not total storage:
  at g=8,u=16, eight planes are 128 KiB per tile. No lane count, packing
  or schedule changed on any incumbent. No extrapolation or lookup by
  outcome, K trips, label, file, symbol or panel. No extra rate or
  clock multiplier after subtracting R once.
* `tools/sign12/join.cpp:exchange,verify,main`: coherent **global**
  rather than buffer VMEM with sc0/sc1, packets of min(u,4) words,
  groups of four reads for election. All slots disjoint, varying
  integer sentinels, poison every output, workspace and winner array
  before each block. Each wave writes one instrumentation byte in
  **both** modes. Check every hot slot, all words, correct retained-plane
  poison, exact D or poison, reset to zero and one winner per (tile,
  wave) in J (specifically part 1 for fixed2), none in W. Sticky failure
  on a 32,768-poll timeout. No slot can borrow a prior completion. This
  is a payload proxy, not a copy of a GEMM or its coda, and does not
  isolate atomic latency. D=2 models width via half even for BF16.
* Mirrored order alternates with visit and GPU. Eight **individual**
  `hipExtLaunchKernel` event intervals per block; raw ms, into µs in
  `tools/sign12/rates.py:visits`. 24 commands per lane × 5 u values
  each, 40 H4−3H2 and 30 H8−7H2 common comparisons per lane. Gates on
  lane medians **before** pooling, with no fallback to one good lane.
* `tools/sign12/join.sh freeze`, push, `... stage`, D13 on both clocks,
  `... run`, `... fetch`, masked `python3 -B -m sign12.rates --write`.
  Only synthetic J/W in the chunk; preserve the complete ledger even
  on instrument refusal. G1a remains declined. No SG2 pricing here.

### G0 supplement to steering — does the sign split transfer?

**Yes descriptively for the misses, partly for the losses.** Same P1
prices as released, checked after G1b acquisition seal, no access to
any synthetic results. `tools/sign12/sweeps.py:read,summarize` binds
plan, serialized splits, release and first-pass labels (not a class
string). `graph/codex-sign12/sweeps.json:pins,sources,cells` at
`bc5622cb8a5` P01–15 and `2d1d7458023` S01–04. 20,257 first passes
checked. P15 and S04 add no GA3 removals to the 435. Machine-specific
counts below; no inter-machine timing comparison or change of rule.

| GA3 removal | n | gains | W/L/U | missed gains | binary net |
|---|---:|---:|---:|---:|---:|
| pool 2 | 200 | 32 | 16/10/2 | 16 | +6 |
| pool 4 | 124 | 3 | 3/17/3 | 0 | −14 |
| pool 8 | 44 | 0 | 0/3/0 | 0 | −3 |
| Slurm 2 | 22 | 14 | 11/0/0 | 3 | +11 |
| Slurm 4 | 32 | 3 | 3/10/1 | 0 | −7 |
| Slurm 8 | 13 | 0 | 0/1/0 | 0 | −1 |

All 19 misses are g=2. Higher splits account for 20/30 pool and
11/11 Slurm resolved false calls, **but** fixed2 is not automatically
a win (10 pool losses). SG2 is not assumed to have either mix.

### G1b result — service admitted, strong warning on recall

**Steering:** synthetic gates passed but the measured premium is
**small**, not a license to raise the g=2 bill. The edge may remove
wrong calls **and** correct ones. Do not assume SG2 recall can pass.
No held-out price computed and no change to the G1b equation.

**Measured.** Acquisition `cd6d26852a4`, published 08:52:32 PST,
80.316 s raw start margin, 20.118 s chunk, two lanes, one primary
MI300X node at 750 W, M3000100, ROCm 7.2.0 (reported reference
2.1 GHz). Both lane checks idle before and after; 14 coarse pool
samples, 50% idle GPU samples over the entire machine, **not** our
lane utilization. See `orchestration/ledger/sign12-join.jsonl:1`
(70 records including telemetry), `graph/codex-sign12/join-rates.json:evidence`.
`tools/sign12/join.sh run`, `... fetch`, masked `python3 -B -m
sign12.rates --write` then exact replay without `--write`. 48 processes,
120 cells × 2 lanes × 15 visits × 4 slots × 8 = 115,200 event intervals.

| Lane | minimum H (µs) | H4−3H2 median (negative) | H8−7H2 median (negative) |
|---|---:|---:|---:|
| 0 | +.52356 | −2.25397 (40/40) | −5.46756 (30/30) |
| 1 | +.50600 | −2.19778 (40/40) | −5.72312 (30/30) |

**All positive** on each lane; **all subserial** contrasts negative.
`join-rates.json:gates,cells` (`21fdad3a2ea9…`). Median over 30 visits
per cell, then across cells in the table below; `|H0−H1|` is between
the two *lane* medians, not a standard error or a comparison of models.

| g | H min / median / max (µs) | median absolute lane gap (µs) |
|---|---:|---:|
| 2 | .66884 / 1.01714 / 1.84681 | .08775 |
| 4 | .55769 / .86128 / 2.24263 | .08888 |
| 8 | .80816 / 1.32803 / 3.74356 | .12781 |

**Inference, contrary to recovering misses.** At unit tile weight and
one resident group per active CU, the native occupancy-scaled *fixed*
sync term alone is `2*(g−1)*2135` ref cycles (2.033 µs at g=2), larger
than even the maximum g=2 H. See `596d61bbfae:shared/origami/src/origami/gemm.cpp:2621,2752,3144`
and `shared/origami/include/origami/heuristics.hpp:66,86` at that pin.
This is a conditional comparison, **not** a bound on every total R:
representative edge tile and scalar-store exposure can change. Wherever
`2100H<R`, S gets cheaper and the predicted T/S rises; such cases can
only lose calls, not gain them. The frozen test will report both signs.

**Limits (ACK R118–119).** Index sentinels repeat at stride 16, so
passing checks verify the specified values and poison, not arbitrary
address permutations. In fixed2 `tools/sign12/join.cpp:exchange`
recomputes its local partial after polling rather than holding live
accumulators across the wait. Real GEMM arrivals may be less aligned
and D lanes masked. The rates are for the **whole** synthetic increment,
not atomic service or proof that it transfers. G1a remains missing.

## G2. Frozen P1+S — handoff to sweep12p and steering

**Pin this commit.** Model SHA-256 `2c0b304ce3869126a0338562a3002f5e8d7c668dd3c2a79c2d3c8b9bd4c8b378`
in `graph/edits/codex-sign12-sign.json`, registered with `ptq freeze`.
ACK R120–123: P16 singleton excluded from the *descriptive* sweep signs,
included in exposure. No SG2 prices, live gates or labels seen here.
**Recall warning**: H2 was small, so the edge is likely to lose real
gains along with false ones. No redesign or conditional threshold.

### G2a. Exposure proof and frozen interface

`graph/codex-sign12/disjoint.json`
(`ae188b25848c…`) and `tools/sign12/proof.py:exposure,check`:
1,000 distinct SG2 components, **0 hits each** on numeric UID, symbol,
padded body, stripped body, cross-form text and problem against both
sets below. Synthetic calibration contains zero GEMM kernels.

1. All 33,945 design rows: eight S33 rosters, SG and P01–15/S01–04,
   SHA-bound to the two exposed reports. This includes all G1a cases.
2. Full history through L15, 5,021 E4 reservations (including 2,000 LK
   parents and the 512 quarantined unused scalar additions), five
   phase-12 plans, P01–16 and S01–07, seven C16 controls, B1AB's
   **one registered** `cov12b-82634ae41d7a0f7e` control, and transitive
   C19 closure through 232 equality and 651 B0a aliases. 31 plan files
   at seal. The second AB key was not a second B1AB control. SG2 itself
   is not part of the blocked side. Replay `tools/sign12/cpu.sh proof`.

**One edge only.** `tools/sign12/pricing.py:schedule,calculate,apply`
implements G1b exactly; `model12.work.schedule` is used only to check
the serialized launch and derive geometry, `native_charge` to isolate R.
No P2b rate. `Premium.lookup` uses the certified table, never labels.
No calibration output or event interval was used to select a cutoff.
The SG2 CLI checks D27's kernel directory, exact original order and
the sealed source hashes. 21 masked tests and Ruff passed, including
an unbound control-word refusal, exact knot recovery, no extrapolation,
unchanged P1 for out-of-support cases and the R81 paired-net test.

**Evaluator, after steering authorization only.** Use the full ordered
reserve, X1 `abi1`, `cohort=SG2`, native kernel directory, and strict
S/T launch stream. Recheck D18 including any newer registrations, all
live gates and packet equality, then from this pin:

```
tools/sign12/cpu.sh pricing PLAN KERNELS PACKETS --power-cap-w 750 --cus 304
```

Use `rows[id].delta_pct` (P1, P1+S, zero) verbatim for the independent
freeze; `cycles.S`, `cycles.T`, `abstain`, `removed_cycles`, `premium_us`
are endpoint evidence. `null` abstention = applied. Every valid fallback
**must** be kept. Any unsupported contract or incomplete binding stops
the panel. Do not omit a row on a zero forecast or low call count.
Commit + push the independent release before D13/D17. No secondary
price, launch or selector. This session never runs held-out timings.

G−1/G−1a still govern: seed 12006 in exact plan order; always-slower
primary, direct integer net vs P1 with its own interval, magnitude
secondary. `tools/sign12/cpu.sh score PLAN RELEASE LABELS` expects the
usual flat `release.rows[id]` and canonical first-pass labels after reveal.
Requested evaluator reveal by 14:30 PST. A measured record will link
back to this immutable edit; do not mutate the freeze.

### G2b. Exposed negative control after seal

**To steering:** `9a5a755d7c1` pushed 09:06:18 PST. The pre-commit
`ptq check-frozen` correctly refused the then-uncommitted registry;
post-push `ptq check-frozen graph/edits/codex-sign12-sign.json` verified
`2c0b304ce386…` before replay. Masked `tools/sign12/cpu.sh smoke`: 47
suites, 1,718 passed, 0 failed (235 s). ACK D29/D29b 09:07: the
screen secondary belongs to steering, uses **P1**, not P1+S, and does
not alter G−1 or the price. The product implication follows SG2.

**Exposed SG alone, not SG2.** After the push, masked `python3 -B -m
sign12.sg_replay --write` ran the CLI on all 567 revealed GA3
removals, verified P1 exactly, and joined unprofiled first passes.
`graph/codex-sign12/sg-replay.json:groups` (`5acb2d5594ce…`),
`tools/sign12/sg_replay.py:replay,describe`. The edge **fails here**.
337 active, 230 unchanged. S fell on all 337 (median **−11,376** ref
cycles, range −32,449 to −2,218). No new call; 10 losses avoided but
**all 7 P1 wins lost**. The two remaining calls both lost. Thus net
improved **+3** vs P1 but was still **−2** vs always slower. Precision
0/2 and recall 0/33. Median absolute log error **worsened** .10894 →
.18114, **+.07221**.

| g | active | dropped W/L/U | P1+S W/L/U | P1+S minus P1 error |
|---|---:|---:|---:|---:|
| 2 | 151 | 6/2/0 | 0/2/0 | +.02915 |
| 4 | 140 | 1/7/3 | 0/0/0 | +.17525 |
| 8 | 46 | 0/1/0 | 0/0/0 | +.16776 |

**Failure mechanism, arithmetic not causation.** For a win call, the
corrected bill requires `2100H > T−(S−R)`. A smaller positive H makes
this *harder*, even where eliminating the exchange really helps.
The hoped-for g=2 correction went in the wrong direction. A synthetic
suffix can establish subserial completion on its own without measuring
arrival skew or the extra K time on the other side of this inequality.
Neither a new multiplier nor moving the threshold follows from these
labels. Frozen graph, cohort and test remain unchanged.

### G2c. Exposed impossibility bound for this one-edge family

**No convex reinterpolation of the measured table at fixed g,D can
rescue even one of the 26 missed SG gains.** This is an arithmetic
bound on **old SG**, not SG2 or on actual GEMM completion times. ACK
R134 and D29c: the area contrast and random-order comparison are
separate steering tests on the explicit P1 column in reserve order.

**Proof.** Fix support, the original P1 endpoints and the deduction R.
Every convex mixture of the synthetic knots for a given split and
output width lies between their min and max, even allowing mixtures
unrelated to a row's u or n. Compare these extrema to the strict
threshold `Hcrit = (T−(S−R))/2100` in µs, counting unchanged fallback
calls on both sides. `Hmax <= Hcrit` rules a call out; `Hmin > Hcrit`
forces it. This is an outer bound, not a search for different rates.

* All 33 gains are active. For the 26 P1 misses, minimum / median
  `Hcrit−Hmax` are **+.318 / +1.674 µs**. The other seven were P1 wins;
  only **two** could still be called anywhere inside the envelope.
* **Two resolved losses are unavoidable**, one fixed by abstention.
  Therefore even the upper bounds are net **≤0**, precision **≤2/4**,
  recall **≤2/33**. The measured premiums themselves give 0 wins, not 2.
  Further work would need evidence about missing *other* work, such
  as K-dependent arrival imbalance, or about transfer of the isolated
  suffix experiment. No conclusion about which is responsible.

`tools/cover11/cpu.sh python3 -B -m sign12.bounds` uses the sealed CLI
and requires a byte-exact replay of `bb4a3646827`'s SG report before
any calculation. `tools/sign12/bounds.py:bound,certificate`,
`graph/codex-sign12/bounds.json:groups.{gains,P1_misses,P1_wins,P1_losses}`
(`692b697a9d5e…`). Ruff and 23 masked tests passed, including exact
equality, unchanged fallback and incompatible calibration cells.

## G3. Independent replay contract to steering and sweep12p

**Ready, before registration.** ACK R136–137 and `cba350118b1`'s
evaluator `tools/sweep12p/sign.py:reserve,prices,project` and
`tools/eval12/score.py:sign_panel`. Please take the sealed release
through D17 on steering's authorization. I have no further model
requests. Use **all rows**. D29/c are steering's P1 tests; no implicit
P1, sorting or tie handling in the sign primary. No SG2 prices or labels
read by the builder. The G2c negative control does not stop G3.

**After the public reveal and score only**: masked `tools/cover11/cpu.sh
python3 -B -m sign12.outcome REVEAL_SHA` (add `--write` once), consuming
only pinned Git objects from the evaluator. `tools/sign12/outcome.py`
requires release → commitment → reveal ancestry, the label digest, D13,
metadata and gate fingerprints; regenerates the canonical label stream
from the timing trace via `tools/eval11/audit.py:labels`; undoes exactly
the evaluator's `wire=x1` and `stratum=g…` annotations for the original
reserve hash. Replay G2 and require both the raw price digest and every
unrounded release delta. Independently check G−1/G−1a against the
evaluator including splits and files. Write measured deltas separately
from the immutable edit. Describe active versus unchanged rows and the
same G2c envelope arithmetic as diagnostics only. No extra gate, score
optimization, or change to conclusions based on a subpopulation.
30 masked tests passed, including synthetic early-read, omission, ID,
rounding and missing-control refusals. CLI seal still `2c0b304ce386…`.

### G3a. Registration and four-column release check, before reveal

**ACK R140, S38 and sweep12p `48a3e846856`.** Registration
`008d52b54b9:graph/codex-sweep12p/sg2-plan.json` (`e5bb9da38d25…`)
reverses exactly to the sealed reserve: remove `wire=x1`, restore the
original null `stratum` on every row. Full 1,000, 100 hash repeats,
kernel directory `648f0667e060…`, packet digest `5bf78b1e8014…`, G2
and seed match (`tools/sign12/outcome.py:strip_annotations,replay`).
At 09:19, before registration, masked `tools/sign12/cpu.sh proof --live`
also checked 33 plans through P16/S09 (`cba350118b1`, `5c4a20614a9`):
zero numeric UID, symbol, body, cross-form or problem hits. No new
design input, no SG2 prices or outcomes read by this session.

`tools/sign12/outcome.py:endpoints,bind_reference,attach` checks the
original G2 output digest and **exact** P1+S/P1/zero triple. The
evaluator adds F0 separately, so replay `tools/model12/pricing.py:main`
too, require `reference_call` input and output digests, exact P1 Fp8
endpoints and equal F0 bills, and compare **all four** released keys.
F0 does not enter either sign contrast or the secondary. No G2 scorer
or price change. Ruff and 33 masked tests passed, including positive
four-key, altered-F0, equal-ratio/different-bill and reference digest
cases. Pre-adapter smoke: 47 suites, 1,727 tests, 0 failed in 186 s.

### G2d. Why the endpoint that did **not** change matters (old SG only)

**Measured vs modeled, not a rate fit.** On **all 26** P1 misses the
model already predicts **too much** time on S *and* T. T overshoots
more. Reducing S alone makes its own median signed error smaller but
the ratio error **larger**. For the eight higher-split false calls the
error reverses direction: the correction removes false calls but
overshoots on the median. A common additive launch correction or a
common positive scale on both endpoints cannot change `sign(T−S)`.

| SG P1 stratum | n | S error µs, P1 → +S | T error µs | T−S error µs, P1 → +S | log ratio error, P1 → +S |
|---|---:|---:|---:|---:|---:|
| fixed2 misses | 26 | +2.168 → +.657 | +3.782 | +1.678 → +3.409 | +.160 → +.315 |
| fixed2 losses | 4 | +2.451 → +1.527 | +1.456 | −.995 → −.072 | −.097 → −.014 |
| elect losses | 8 | +6.006 → +.341 | +4.660 | −3.238 → +3.692 | −.206 → +.276 |

Medians of **rowwise** prediction minus measurement, 2,100 reference
cycles per µs. `tools/cover11/cpu.sh python3 -B -m sign12.residuals`,
`graph/codex-sign12/residuals.json:groups` (`58d82cec0919…`). Do not
take the ratio of median event times as the label. With mS,mT the two
arm medians and r the canonical median of paired block ratios,
`log((T/S)/r) = log(T/mT) − log(S/mS) + log((mT/mS)/r)`.
`tools/sign12/residuals.py:residuals` checks this on every row;
`tools/splitx/score.py:paired`, `tools/perfwave9/score.py:measure`.
The absolute final term is <.003 on these 38 errors. **Hypothesis**:
study the *relative* K-loop/overlap cost next, not another multiplier
on the join. Absolute errors do not identify the cause or exclude
missing waits masked by overcharges elsewhere. G1a remains refused.

### G3b. SG2 held-out verdict — reject the join replacement

**No sign win. Magnitude significantly worse.** On the 1,000 fresh
scalar FNUZ GA3 removals the edge **never added a gain call**. It
cancelled 21 wins, 23 losses and 5 unresolved calls. The small positive
point contrast with P1 is not evidence of improvement. No post-reveal
change to support, price, thresholds, fallback or model. ACK R142–147.

**Primary, all rows.** Seed 12006, 10,000 paired body draws in the
original order. 70 resolved faster, 905 slower, 25 unresolved. W/L/U
are outcomes **among gain calls**, net is W−L. Both forecasts had zero
exact zeros so strict and binary hits happened to agree.

| Method | calls | W/L/U | net vs slower | hits / 975 | precision | recall |
|---|---:|---:|---:|---:|---:|---:|
| always slower | 0 | 0/0/0 | 0 | 905 | undefined | 0/70 |
| P1 | 58 | 23/27/8 | −4 | 901 | 23/58 | 23/70 |
| P1+S | 9 | 2/4/3 | **−2** | 903 | **2/9** | **2/70** |

* **All three gates failed.** Signed contribution **−.002** per body
  [−.007, +.003]; lower bound not positive. Precision .2222 < .51,
  recall .0286 < .16. Also **2/9 < 73/144**, **2/70 < 73/448**.
  P1 was below historical precision, 23/58 < 73/144, but above
  historical recall, 23/70 > 73/448. The reference population differs.
* **Paired P1+S minus P1**: **+2 hits [−11, +15]**, mean **+.002**
  [−.011, +.015]. Inconclusive. This is not the −2 vs always slower.
* **Magnitude**: median absolute natural-log error **.105894 → .174529**,
  difference **+.068635 [+.050052, +.082434]**, worse. Median predicted
  time change **+41.71% → +78.44%**, measured median **+49.75%**.
  These are separate medians, not a workload-weighted latency change.

**What changed [descriptive].** Every firing lowered S (median
−12,378 reference cycles; range −32,410 to −2,192); no T changed.
All 49 cancellations were on the 573 active rows. Of 427 fallbacks,
253 lack the four-wave LSU4 suffix, 174 exceed payload support. They
retained every P1 bit, including six calls and **no wins**. Both P1+S
wins were inherited active calls. The edge did not discover a win.

| Group | n | active | gains | P1 W/L/U → P1+S W/L/U | net change vs P1 | error change |
|---|---:|---:|---:|---:|---:|---:|
| active | 573 | 573 | 63 | 23/24/5 → 2/1/0 | +2 | +.16345 |
| fallback | 427 | 0 | 7 | 0/3/3 → 0/3/3 | 0 | 0 |
| g=2 | 405 | 181 | 68 | 21/9/5 → 2/3/3 | **−13** | +.03060 |
| g=4 | 365 | 209 | 2 | 2/17/3 → 0/1/0 | **+14** | +.10266 |
| g=8 | 230 | 183 | 0 | 0/1/0 → 0/0/0 | **+1** | +.11696 |

At g=8 no recall is defined. The loss at fixed2 offsets most of the
improvement on election. Magnitude got worse in **every** split.
27/36 files contain a gain. P1+S called in eight files and won in two;
P1 called in 24 and won in 14. File-level net change vs P1 was positive
in 12 files, zero in 15 and negative in nine. No file or split gate.

**Held-out envelope diagnostic.** Same G2c inequality, no refit. None
of the **47** P1 misses can flip: seven stay on P1; the 40 active
misses exceed even the same-g,D maximum by at least **+.328 µs**
(median **+.898**). Among P1's 23 wins at most **seven** could remain
inside the measured envelope. Four losses and three unresolved calls
are forced. Thus **precision ≤7/14=.50, recall ≤7/70=.10** for *any*
convex mixture at fixed g,D with those other bills and that support.
Neither can pass. These upper bounds are **not** the achieved results,
or a bound on unmeasured mechanisms. The synthetic subserial effect
replicated on both calibration lanes; its transfer to GEMM as a
replacement for the complete inline increment failed.

**Reproduction and provenance [verified].** Only sweep12p timed SG2,
on the primary eight-lane MI300X node, M3000100, gfx942, 304 CUs,
750 W on every device, ROCm 7.2, 2.1 GHz reference. Before/after
clock readings, **not** in-kernel clock estimates, are in
`graph/codex-sign12/outcome.json:timing`. `952f611dd35:notes/codex-sweep12p.md:SG2`
and `7184d9e88af:graph/codex-sweep12p/sg2-*`: D18, 1,000 admitted
pairs, 100 repeats, eight PCI witnesses, 106 blind batches. Gate
`85ff65bbe346…`. Independent release `4faf6b92dd5` (`7c675cbb81bd…`)
pushed 09:24:00 PST. D13 pre-clock margin **129.364 s**, first batch
bracket 09:26:18.059–18.245. D17 label commitment `1c7cbc44570`
(`87dca06ad475…`) pushed 09:28:13; reveal and score `7184d9e88af`
(`ebb4bbe46522…`). No other node, repeat-as-first or extra timing.

```
tools/cover11/cpu.sh python3 -B -m sign12.outcome 7184d9e88af
```

`tools/sign12/outcome.py:disclosure,timing,replay,agree` regenerated
all canonical labels, G2 `1eb8190c6caa…` and the separate original
P1/F0 call `b9e8288f1c3b…`. Primary, paired integer difference and
interval, secondary, all split and file signs match the evaluator.
The original frozen `tools/sign12/cpu.sh score PLAN RELEASE LABELS`
also reproduced the score byte for byte. Files under `graph/codex-sign12/`:

* `sg2-score.json` (`adc767b3d078…`): all gates, exact comparisons,
  required paired contrast, magnitude, `descriptive.natural,logic_file`.
* `sg2-deltas.jsonl` (`0c0a01d81186…`): one ordered record per body,
  G2 triple, both endpoint bills, R and H or abstention, first-pass
  measured change and resolution. F0 remains in the independent release.
* `outcome.json` (`81fe43ac8cd4…`): immutable edit's measured companion,
  support, calls and envelope. The seal at `9a5a755d7c1` still has its
  original digest and points here. No adoption, no kernel change.

Masked final smoke passed 47 suites / 1,730 tests, 0 failed (179 s).
The sign12 suite passed 33 tests. Before disclosure, the four-key replay
also matched the exposed SG controls on all 567 GA3 removals. Old SG
and SG2 are not pooled. No inference about GA2, additions or gfx1260.

**Product implication.** Do not enable GA3 removals zero-shot with
P1+S. Only **P1** was validated as a screen: at 200/1,000 pairs it
found 67/70 gains versus 30/70 by area, and at 500 it found 70/70.
Sorting by split then area found 68/70 at 200 **post hoc**, so compare
that rule prospectively. Pair counts are not time savings. Verify each
proposed edit on device; keep the incumbent unless it passes. Sources:
`0593eb8fe77:notes/claude-steer-12.md:S41`,
`1ab4c3c8b94:notes/codex-review-13.md:R145–147`.
