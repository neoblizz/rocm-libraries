# Split fill and Stream-K: price only the exposed tail

## Decision and entry points

**Carry forward the schedule counts, not a general latency rule.**
Neither model beats zero on its primary historical panel by point or
paired interval (`graph/codex-mech/scores.json:panels.split,panels.SP`).
In separate comparisons, fill helps four underfilled problems and
static Stream-K beats two peer designs on three skinny problems. Each
subset spans only two kernels. No broad advantage and no deployment
decision. No kernel substitution, tuning sweep or product code change.

* **Count and cost separately:** `graph/edits/codex-mech-static-fanin.json:overlay`
  gives the v2 count proposal, with 14 regular skinny schedules and
  low-confidence timing edges. The unpriced override lives in
  `graph/edits/codex-mech-guard.json:overlay`. Do not infer a transfer
  cost from the count or interpret missing prices as zero.
* **Test the reference too:** `graph/edits/codex-mech-cross-fill.json:order_witness`
  rules out fixing a same-pin reversal by changing one common fill
  coefficient. `graph/edits/codex-mech-cross-score.json:panels` compares
  only launch-matched and validated peer SK trials. These are external
  replays, not additions to the historical tests.
* **Reproduce from the project directory** with the named evidence
  commits available: `python3 tools/test_codex_mech.py`, then
  `python3 tools/codex_mech_score.py --check`. The two external checks
  are `python3 tools/codex_mech_fill_score.py --check` and
  `python3 tools/codex_mech_cross_score.py --check`. Add `--raw` to
  either external check on a machine with the private trial archives.

## Protocol frozen before peer fetch or measurement, December 16, 2026

**Question.** How much of an unequal division of work really changes time?
A grid with twice as many workers has not halved the bytes the device
must deliver. Conversely, a bandwidth-only model gives a smaller grid
no credit for filling idle processors. Test one graph edit between these
limits. No search over kernels, flags or split factors. No library edits,
USO claim or proposed enable. Paths below are relative to
`polymorphic-tensile/`; `T/` denotes `projects/hipblaslt/tensilelite/`.

**[F] Scope and prior information.** `9b1cc2fa33a` is the base. This is
independent of the new peer, **not** blind to the historical reports
`notes/graph-mag.md` §§4–6, `notes/graph-mag-sk.md` §§2.3–2.5 and
`notes/codex-graph-2.md` (including the 4→8 cliff). Held out means no
kernel, problem or outcome from evaluation is used to estimate services.
Archive scores are retrodictions. The new identification contrasts are
prospective. `tools/codex_mech.py` is the frozen executable definition.

### Remove stagger, add an exposed idle-service edge [H]

On TN f16, batch one, mapping 0 and FP32 MultipleBuffer, compare a
mandatory clamp with that same clamped kernel plus GSU g. Let T be the
tile count, W = min(64 CUs, 32 WGPs × resident groups/WGP). Assume a
fluid continuation once the first issue slots fill: no benefit from
splitting already-full waves. The multiplier is

    F(g) = 1 + u_R max(0, W/(gT) − 1).

The extra edge `occupancy,tiles,GSU → IDLE_SERVICE → TIME` is negative
in g only for gT < W. `u_R` is the private fraction of full-grid service,
between zero (device-shared work only) and one (perfect scaling until
saturation). The WGP convention matters (`notes/graph-core.md` §4;
`graph/graph-v2.json:arch.gfx1201`). This is not measured residency.

`split_terms` adds a **common-phase** background to both arms. Let A be
the bytes of the varying weight, V the two inputs plus one output. Price

    [V + A × (cold × pair/2 + replay)] F(g) + [g>1] 8gMN.

`cold=min(1,A/64 MiB)`; pair is the probability that two distinct
(M-panel, split) starts occupy one 256 B class modulo 4096. Half a
transaction per participant in a serialized pair, not independent upper
and lower phases on the two arms. Start addresses use the runtime DU
increment for interleaving and a whole chunk for coalescing
(`T/tensilelite/Components/GSU.py:492-499,551-565`). The serial term is
write+read of g FP32 partials. No extra launch fit. For a secondary
comparison against shipped, restore its effective start count and shift.

`replay=max(0,1−period/WGM)` only for g>1 on already full grids;
`period=4096/gcd(4096,2 DU × interleave)` with interleave g or 1 for
coalesced. This is one **hypothesized** extra read of the share of a
mapping run that reuses a stride phase. It predicts onset at g=8 for
DU64 and DU192, at g=2 for DU256 with WGM8. It is motivated by known
failure cases (`notes/graph-mag.md` §5.8), not evidence of a channel map
or a new fit. Report the ablation u_R=0 to isolate fill from this term.

### Add static Stream-K: work, dependency and launch edges [F, H]

Scope: gfx942, incumbent GSU resolved to 1, static SK3 on the same tile,
USO off, no queue or steal, one-iteration granularity, 4-byte partials,
grid G ≤ 304. Use launch geometry, **not** an external grid predictor.
`T/src/StreamK.cpp:27-60` and `T/tensilelite/Components/StreamK.py:929-953`
give two meanings for the packed tile field. On the nonparallel path,
for J streamed tiles and I iterations, divide JI by G to get q,r. Cut at
`wq+min(w,r)`, not `w ceil(JI/G)`. Add (T−J)/G whole tiles to every
worker. Exactly one transfer pair per interior cut. Sum of segments must
be T + cuts. The host label `tree` does **not** imply a binary tree:
the edited symbols in `data/feature_enable_p3_measured_gfx942.csv:edit_kernel`
say `SKFTR0`; see `T/tensilelite/Components/StreamK.py:1475,1708-1806`.
Each nonowner publishes after its initial fragment; the owner consumes
peers in order. `static_work` computes the longest path by taking max
with each producer's ready time before adding a read. An uncut tile
pays nothing. For parallel(DP), packed = f = G/T, logical cuts T(f−1)
but **all Tf** partials are written and read; add a second dispatch
(`T/src/ContractionSolution.cpp:628-646,6793-6859`). No flag chain there.

**[H]** Normalize one partial read or write to `MT0 MT1 × 4 / panel`
iterations, where panel = DU × (MT0 bA + MT1 bB). A worker's cost in
parallel mode is `ceil(I/f)` plus one write and f reads. For either
algorithm let L be the longest worker service, B total service / 304,
including transfers. DP has L=ceil(T/304) I, B=TI/304. Use

    Q = B + u_C (L−B)
    t' = d + (t−d) Q_SK/Q_DP + setup + h × max_serial_peers + d × parallel.

Here t is the measured **incumbent only**, and h is excess time per
dependent handoff, not a cost per device-wide cut. This attenuates both
the gain on skinny grids (S) and the tail or fixup cost on partial tiles
(P). Compare against the ablation u_C=1. Report the structure-only arm
with `structural_anchor`: max of peak issue, L2 panel and DRAM compulsory
time × Q_DP/B_DP plus d (`graph/graph-v2.json:arch.gfx942`). This is a
scenario, not measured bandwidth or the product of a selection model.

### Identification reservations and falsification [P]

**Before any peer fetch.** Reserve only pin 10424 (TN f16
96×128×64; `graph/kernels_gfx1201.csv:13-16` and
`data/graph_mag_probe_gfx1201.csv:pin`) and phase-3 K12 (mixed fp8/f16
NT 16×64×16; `data/feature_enable_p3_cells_gfx942.csv:cell=12`). These
are shipped configurations probed at new shapes, not selection claims.
Predeclared fallback for a peer collision or preflight incompatibility:
another pin of identical geometry for R, K15 (same M,N, twice DU and K,
swapped input widths) for W and S. Publish amended priors before probes.
Never replace an ID kernel because of a timing result. No other kernels
to estimate hardware parameters. The common dispatch d=4.882718669 µs
and prior h=0.1263920858125 µs are independent zero-step and dependent
read proxies, not measured GEMM costs (`graph/codex-2/identification.json:services`).
Priors u_R=u_C=1/2 (midpoint between work and span), setup=0.

| cell | M × N × K | contrast | structural Δ latency |
|---|---|---|---:|
| R | 1536 × 128 × 14592 | USO1 g2 vs USO1 g1 | −38.0317% |
| W | 16 × 19456 × 4352 | SK3, 304 whole tiles vs DP | 0% |
| S | 16 × 9728 × 4352 | SK3, 152 tiles × 2 vs DP | −26.1800% |

Only these matched comparisons. Seven mirrored blocks, alternating
ABBA/BAAB, both calls of each arm per block; reduce by arithmetic mean
within arm and median across blocks. Check exact launch, UID, index,
size, path, errors and all repeats. Validate both arms before timing.
No use of discovery times. For a contrast set the floor to the larger
of the two median absolute within-arm differences (in µs, or relative
to that arm for ratios). Report SD. Require median relative null ≤5%
on each arm. No retries to select good noise. No fit from incomplete,
invalid or path-mismatched evidence. If unavailable use priors and name
the missing identification. Only GPU runs under exclusive admission.

* R: for ratio y=edit/base, `u_R=(E_serial−y B_serial)/(y B_idle−E_idle)`
  by `split_terms`. The 128-byte increment leaves phase class unchanged;
  only fill and known partial volume move. Require a reduction beyond null.
* W and S have identical I and DP span; only average DP work doubles.
  Thus `u_C=2(t_S−d)/(t_W−d)−1`. Estimate setup as W edit minus W
  incumbent if positive above W null; otherwise zero. Use S edit minus
  predicted time at h=0 for h (one serial peer) only if positive above
  its null and u_C identified. Test exposures against both endpoints:
  require (0,1), positive work and all leave-one-block-out estimates
  interior. Take medians of block estimates. No clipping or refitting.

### Held-out tests [P]

1. Primary split recovery: the five complete retained problems in
   `data/graph_mag_split_cells_gfx1201.csv`, g=2,4,8 vs matching uso1
   via the reported arm ratios. Separate the underfilled and full strata.
   Secondary: all 12 `graph/measurements.csv:case=option_b` vs their
   own acquisition's clamp, and vs on. No mixing experiments by label.
2. Primary gfx942 S and P: every validated, retained, full-repeat row in
   `data/graph_mag_sk_{idset,cells}_gfx942.csv` in those strata. Separate
   W/C controls. Do not promote skipped(size) to passed. Transfer check
   on supported launch-matched and validated historical gfx942 pure SK3
   actions, with the same identity and geometry exclusions. Report gaps.
3. Freeze predictions before scoring. Metric: median across problems
   of within-problem median absolute natural log ratio error, paired
   against zero change. 10,000 paired problem bootstrap resamples with
   replacement, seed 20261216, percentile 95% interval of the **difference
   of scores**. Same rule for peer intersection. Negative favors this
   model; upper endpoint <0 for a resolved win; no population claim on
   one kernel. Report separate S/P, mechanism-off and prior controls.
   No choice of winners by looking across ablations. No price authorizes
   an enable or says anything about bitwise equivalence.

## CPU admission after the structural freeze, before GPU use

* **[F] R1.** Pin 10424 is **not historically unseen**: it occurs in
  `data/graph_mag_{probe,id_cells}_gfx1201.csv:16,25,35` in the old
  camping ID. The new graph uses none of those values or fitted vectors.
  Disjointness here is between **this model's** IDs and evaluation, and
  between the two new sessions' IDs. Old option B and S/P themselves
  appeared in prior research. K12 was used on a different problem in
  `data/feature_enable_p3_cells_gfx942.csv:cell=12`; exclude that kernel
  entirely from transfer. No assumption of index stability across builds.
* **[F] R2.** USO off alone does not guarantee global first-extra.
  `T/src/StreamK.cpp:443-468` can request per-tile extras when an integral
  number of workers divides a tile unevenly. `tools/codex_mech_graph.py:admitted_work`
  rejects this ambiguity before calling the frozen global arithmetic.
  `tools/test_codex_mech.py:Structure.test_ambiguous_extra_iters` checks
  T=2,I=5,G=4 and divisible and parallel controls. W and S have I=272.
* **[F]** `tools/codex_mech_local.py:build,run` uses the released full
  build's host and objects read-only, pin 10424, UID 366143595504560442,
  not the scoped 729 of earlier work. One code object, runtime words 1
  and 2, and a PostGSU2 helper in the latter. No assembly-producing
  change. `tools/codex_mech_incumbent.patch` specializes the argument
  and output checks of `tools/codex_graph2_device/incumbent.cpp` only in
  the private build directory, requiring zero mismatches on **both** arms.
* **[F]** K12 uses the existing scoped build, same tuned incumbent and
  its static SK3 edit. CPU comparison on the actual code object:
  `graph/codex-mech/assembly.json:1` and `tools/codex_mech_graph.py:assembly`.
  Unbundle gfx942, disassemble, partition by function address, discard
  disassembly address/encoding comments and labels, retain operands. 1
  pair compared, 1 different (3,736 vs 4,165 instruction lines including
  padding; representative diff in JSON). Pattern check skipped: no
  harness database. No change to either compiled kernel or its assembly.

### Correctness and path receipts (before ABBA)

* **[M]** Local gfx1201 workstation, ROCm 7.2, `python3 tools/codex_mech_local.py
  build` then `gate` (automatic `orchestration/gpu-lock.sh`; on WSL the
  management driver did not report utilization, so require no dxg users
  and the shared busy guard). `graph/codex-mech/gate.txt:1` pins the
  build. Lines 13–26: both runtime words, 16/32 groups, direct/post,
  exact CPU reference then identical row or column bits **within** each
  result at both prefills. Different row/column digests across arms:
  not bitwise equality **between** kernels. No extrapolation beyond R.
  Process exit 0 with a signal-pool cleanup warning. R6: the offline
  receipt now refuses a known nonuniform reference in a uniform test and
  an all-zero digest with positive count (`tools/codex_mech_local.py:read`).
  Arbitrary hashes are not bitwise evidence; the check runs in
  `tools/codex_graph2_device/incumbent.cpp:Arm::gate`. Raw SHA-256 locks
  include the device, binary and all validation lines (`tools/codex_mech_id.py:GATES`).
* **[M]** MI300X, ROCm 7.2, same prior scoped P3 build read-only, no
  rebuild of the stack in either experiment. Stage the two sources and
  pinned `bench/remote/fe2_run.py` together; `python3 codex_mech_remote.py
  build` then `gate`. `graph/codex-mech/sk-gate.jsonl:1` locks binaries;
  lines 2–5 pin indices 32/33, UIDs, names, launch packets and two launches
  per validation. All four `--verify_strict` passed; tolerance, **not**
  bitwise. Ignore validation-call timings. `tools/codex_mech_trace.cpp:hipExtModuleLaunchKernel`
  compares the invariant fields of every packet, including in the timed
  process. No profiling or diagnostic summaries in timed calls. Zero
  KFD users and idle management readings required on the allocated board;
  clocks observed, not locked (`tools/codex_mech_remote.py:idle,run`).
* **[F]** Earlier validation attempts were rejected, not timed samples.
  Two before GEMM: packed arguments end at the last 8-byte `batchOffsetB`
  (offsets 196/236), not the rounded ELF size, see
  `T/src/hip/HipSolutionAdapter.cpp:1400-1404`. Next, a solution-name
  mismatch: actual P3 `K1` token pinned from the build, not inferred from
  an archive alias. Then pointer presence: W needs **zero** allocated
  bytes but `T/src/ContractionSolution.cpp:1149-1152` still supplies
  pointers. Pin both non-null and validate W=0, S=1,245,184 bytes in
  both launch summaries (`tools/codex_mech_remote.py:check`). No changed
  geometry, UID or kernel. These are tests of the pinned binaries, not a
  claim about building from a fresh checkout.

### Identification results, December 16 [M]

One timed run on each device at `5a9b7b014eb`. Local command
`python3 tools/codex_mech_local.py measure`, same warning and idle checks
as the gate. Seven ABBA/BAAB blocks × 4 slots × (4 warm + 48 hot) HIP
events on the same buffers plus the gate (`tools/codex_graph2_device/incumbent.cpp:experiment`,
specialization as above; `graph/codex-mech/measure.txt:13-56`). Remote
command `python3 codex_mech_remote.py measure` using the staged driver,
alternating W/S order and mirrors, 32 warm + 512 hot per slot, 512 MiB
rotation request, wall timer, 544 observed launches/slot. Management
SCLK/MCLK 132/900 MHz **at idle** before and after, not clocks under load
(`graph/codex-mech/sk-measure.jsonl:1-58`). No retries. The two protocols
are not directly interchangeable; all contrasts are within protocol.

| cell | prior % | measured % | SD pp | null % | base / edit µs (arm medians) |
|---|---:|---:|---:|---:|---:|
| R | −38.0317 | −39.4805 | 1.4440 | 0.6124 | 136.2285 / 82.5879 |
| W | 0 | +0.1907 | 0.0435 | 0.0357 | 125.8435 / 126.1125 |
| S | −26.1800 | −46.2455 | 0.1364 | 0.1692 | 124.5860 / 66.9639 |

Source `graph/codex-mech/id.json:contrasts` and
`graph/edits/codex-mech-identification.json:predictions`. Median of
block ratios, not ratio of arm medians. All three pass the null rule.
Even the prior with the S incumbent anchor (−30.67%) understates the
gain. The fitted S prediction (−45.98%) is **not** held-out evidence.
The R first block is retained. Leave-one-block-out medians are
0.54289–0.54781 for u_R and 0.97902–0.97915 for u_C. Use **0.54441**,
**0.97909** respectively and **+0.240 µs** setup (W null 0.045 µs).
Reject h=−0.2011 µs (S null 0.1133 µs): a negative handoff is not
physical here. Keep **0.126392 µs** as declared, not zero and not a
measured fixup cost (`graph/codex-mech/id.json:identification`).
**[H]** Near-full exposure is plausible on a tiny 16×64 tile but may
over-credit the shrinkage of long paths on high-throughput tiles. A
small leave-block interval on one kernel says nothing about transfer.

Reproduce offline from `polymorphic-tensile/`:
`python3 tools/codex_mech_receipts.py --check` and
`python3 tools/test_codex_mech.py`. The first checks original estimator,
both gates, all timing receipts, exact slots and reduction, and graph
records. R3 paired resampling is specified above. R4 found no session
issue. R5: drop K12 including aliases from any common comparison;
do not redefine the peer's full set. No steering at this checkpoint.

### Pre-score admission and raw replay [F]

* Reviewer R6/R7 at `4aa82dc0135`: 0/33 synthetic and 0/33 published
  local negative controls admitted (`tools/codex_review_local4.py:audit`
  on the review branch). R8 found eight additional contradictions that
  the **acquisition** parser alone did not catch. None passed the hash
  pins. Supplemental `tools/codex_mech_guard.py:read` checks typed
  context, exact device and support lines, rotations (W 161 MiB/4, S
  80 MiB/7, capped at 1 for validation), per-stage columns and epilogue
  settings. Against `tools/codex_review_remote4.py:faults` this pre-score
  entry point admits 0/51, accepts the original and reproduces unchanged
  ID bytes. The original driver, hash locks and data were not edited.
* `python3 tools/codex_mech_replay.py --check` is the additional CPU
  replay with private archives. `graph/codex-mech/replay.json` is its
  portable receipt, **not** replacement raw evidence. Source summaries
  and the split and SK raw manifests are pinned to `9b1cc2fa33a`.
  `tools/codex_mech_replay.py:local` checks all probes and all retained
  slots using `tools/graph_mag_split.py:parse_probe,load_cells` with
  mean, pct, no S2 exception. `:stream` checks launch summaries and
  validations and replays both runs, UID/index, log echoes, order and
  reduction (`tools/graph_mag_sk.py:read_run,slots,contrast`), no fit.
  Thirty geometries, 21 pass/pass, nine skipped(size) for geometry only.
* `tools/codex_mech_replay.py:p3,p3_slots` checks the three full source
  batches containing the seven eligible P3 SK3 contrasts, all 48 slots
  and echoes per included cell, and the validation and launch of both
  relevant arms. The other two interleaved arms are not contrasts. The
  hashes for P3 are taken **now**, not claimed contemporaneous. P2's
  `timing.csv` has `cell,arm,block,pos,us,iters` without UID or index;
  reject even when the summary reports validation. Keep old option B
  **only as a label-reproduction diagnostic**, separate from every
  admitted score: the old slot CSV and raw result headers do not give
  a launched UID (`tools/codex_review_blocks.py:validate_block`; see
  `notes/uso-column-mode.md` §5 on UID reuse among library variants).
  No imputation from another launch. Forecast all 12 original labels as
  declared; neither their error nor their gate summaries certify a run.

## Held-out forecast freeze [P]

After identification and before scoring: `tools/codex_mech_panel.py:build`
and `tools/codex_mech_forecast.py:document` freeze 43 admitted contrasts
plus 24 catalogue comparisons. Every operation, reference, evidence row,
regime, graph path, baseline geometry, control and **signed contribution
to latency in percentage points** is in `graph/edits/codex-mech-frozen.json`.
The sum of the contributions must equal the forecast. The overlay is a
replacement projection, not an additive surcharge to the old graph. No
estimated times or penalties from another model. `forecast()` takes
only a case and five services. An immutable archive supplies the
reference, never the edit time, to the anchored prediction. Graph edits
for these data are retrospective: the old outcomes were already public
within the project. The new ID is not used as a held-out observation.

* Split: one score per `(arch,M,N,K,batch)`, not per acquisition. Use the
  arm and USO1 deltas against the same base from the four complete
  repeats. This is a ratio of reported ratios, **not** a median of
  paired slot recoveries. Drop the high-null problem and the crash, no
  three-repeat exception (`data/graph_mag_split_cells_gfx1201.csv:18,22`).
  Tiny underfilled stratum: 28 groups is only one problem. ID 10424 is
  absent, as is its tile. In labels match the strict source lines and
  MID, never pool the two acquisitions of g4 before grouping by problem.
  WGP occupancy for the label-only pin from `data/graph_mag_probe_gfx1201.csv:65`.
* Stream: realized geometry and anchors from
  `data/graph_mag_sk_{idset,cells}_gfx942.csv` (median incumbent for
  anchor, ratio of means for label), and
  `data/feature_enable_p3_{frozen,measured}_gfx942.csv` (mean incumbent,
  ratio of means). Use max CU grid 304, static, effective GSU 1, batch
  one, no queues, `SKFTR0`. Peak units from `tools/graph_core.py:70-71`;
  mixed f16/FP8 uses f16 compute, FP8/BF8 uses FP8. Compare S+P primary,
  then S, P, and W+C controls. Keep P3 separate: it is not kernel-disjoint
  from the primary **test** set. Both are disjoint from ID. Across all
  30 geometry-only rows, 2,994 cuts, 3,146 transfer pairs, 667,828,224
  bytes, including validation skips, matching R2. No skips in the score.
* Project each partial path onto work and span. Report its no-fix and
  fixed `Q_SK/Q_DP` as `raw_ratio` and `path_ratio`. `fill_us` is the
  no-fix effect; `transfer_us` is the extra exposed span and volume;
  `handoff_us` is serial excess or a conversion dispatch. Their sum plus
  setup is the delta. For splits assign the interaction of placement
  and exposure to `IDLE_SERVICE` (`tools/codex_mech_forecast.py:split,stream`).
* Bootstrap: sort problem keys, draw an array with replacement with
  `numpy.random.default_rng(20261216)` per panel, 10,000 rows, same
  sampled keys for all methods. Linear percentiles of paired differences
  of medians, not a median of paired differences. A degenerate one-key
  interval never establishes a resolved win. Report medians by problem,
  not a gate to enable any feature. Peer joins require the same
  denominator, arm, acquisition and problem. R9 independently reproduced
  the guard and ID arithmetic; no evidence of transfer yet.

## Held-out results [M, D]

**Neither primary beats zero.** Lower is better. Unit: absolute natural
log latency ratio error; `gap` = identified minus zero. Negative favors
the graph. Paired intervals describe this problem sample, not sampling
uncertainty over hardware, kernels or new runs. Forecast commit
`a1f964b879e`, scored with `tools/codex_mech_score.py:run,panels,paired`.
All numbers and exact keys: `graph/codex-mech/scores.json:panels`.
Signed component values, measurements and evidence for each eligible
contrast: `graph/edits/codex-mech-heldout.json:edits`.

| panel | actions/problems/kernels | graph | prior | off | structure | zero | gap [95%] |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Split vs clamp** | 15/5/4 | .19978 | .19978 | .20818 | .19978 | .12107 | +.07871 [−.26933,+.16496] |
| under | 3/1/1 | .14175 | .10758 | .37394 | .14175 | .34588 | −.20413 (one problem) |
| full | 12/4/3 | .20398 | .20398 | .20398 | .20398 | .09404 | +.10994 [−.26933,+.16496] |
| **S+P** | 12/12/4 | .32885 | .25418 | .33135 | .28544 | .16441 | +.16445 [−.15582,+.61168] |
| S | 7/7/2 | .61122 | .37759 | .62009 | .63083 | .42971 | +.18151 [−.77380,+.91743] |
| P | 5/5/2 | .14518 | .06498 | .14833 | .13706 | .05322 | +.09196 [−.06829,+.25450] |
| W+C | 9/9/5 | .02170 | .01839 | .02170 | .01658 | .01839 | +.00331 [−.01270,+.00400] |
| P3 transfer | 7/7/7 | .08470 | .01904 | .08762 | .23320 | .25712 | −.17242 [−.26834,+.33424] |

No resolved win over zero on admitted evidence. The wrong-way point
estimates are **not** resolved losses either. The small improvement
over setting u_C=1 on S+P is −.00250 [−.01407,−.000036], far short of
closing the gap to zero. Removing R's idle edge worsens the point score
by .00840; the CI touches zero. The prior beats identification in the
single underfilled problem and on S, P and transfer. No control is
selected post hoc.

### What breaks [D]

* Only three of 15 split contrasts **can** benefit from the new fill
  edge. On 10435 at 1792×128×12800, g2/g4/g8 vs clamp predict
  −33.29/−41.69/−38.59%, observed −26.02/−31.80/−29.24%.
  The sign and rank are right, magnitude too large. At 10472 g4 the
  fill term is exactly zero; the graph credits 16.17 pp spread against
  8.60 pp partial traffic, predicting −7.57% instead of +12.87%.
  At 10514 g2 the hypothesized replay cost still underprices +74.38%
  as +19.61%. No replacement u_R can fix these full cells
  (`graph/edits/codex-mech-heldout.json:edits`, pins 10435, 10472, 10514;
  `data/graph_mag_split_cells_gfx1201.csv:2-9,26-29`).
* S 124 (K19) and 128 (K11) both cut 152 tiles once. Computed work/span
  ratios both ≈.51, predictions −44.60%, −47.18%, observations +2.09%,
  −33.56%. A count is not a price. P 112 and 113 both cut 150 times
  on K8: including the path changes raw .84/.76 to 1.07/.89; observed
  1.079/1.039. P 116 and 117 (K26) overprice both. Exact count admission
  did not identify the relative service of a partial and an input panel
  (`graph/edits/codex-mech-heldout.json:edits`, keys `stream/124`,
  `stream/128`, `stream/112`, `stream/113`, `stream/116`, `stream/117`).
* On catalogue **labels only**, ratio vs clamp .14195 vs .30723 zero,
  gap −.16528 [−.21097,−.11959]; vs on .09432 vs .39675 zero, gap
  −.30243 [−.30487,−.30000]. Both are two problems on one full kernel,
  so **none** of this improvement is fill. No slot UID, no admission,
  no measured graph win (`graph/codex-mech/scores.json:excluded_catalogue`).
  This distinction also matters for any peer comparison.

Reproduce with `python3 tools/codex_mech_score.py --check` (portable:
no private raw directory needed) and `python3 tools/test_codex_mech.py`.

### Challenge the result, not the protocol [D, post hoc]

R10 and R11: `tools/codex_mech_direct.py:reconstruct` takes each
repeat's geometric mean of the two mirrored means **within** arm, then
the median of the four split/USO1 ratios. This changes a label by up to
7.583 pp (10514 g8, +89.777 to +97.360%,
`graph/codex-mech/direct.json:contrasts`). `tools/codex_mech_sensitivity.py:diagnose`
also drops any Stream-K row with **either** reported maximum arm null
above 5%. Source `graph/codex-mech/sensitivity.json:nulls,panels`.
This excludes 121 and 130 (edit nulls 6.6928%, 5.8628%,
`data/graph_mag_sk_cells_gfx942.csv:22,31`) and P3 cells 8, 11, 19, 26.
The source floor can be small while the edited arm is noisy. These
diagnostics retain every frozen price and are not replacement endpoints.

| panel | problems | graph / zero | gap [95%] | gap range omitting one test kernel |
|---|---:|---:|---:|---:|
| split | 5 | .19978 / .12107 | +.07871 [−.26933,+.16496] | −.14610 to +.10994 |
| directly paired | 5 | .19809 / .11939 | +.07871 [−.26937,+.16735] | −.12822 to +.11195 |
| S+P | 12 | .32885 / .16441 | +.16445 [−.15582,+.61168] | +.11981 to +.27397 |
| S+P both ≤5% | 11 | .34999 / .11744 | +.23254 [−.10122,+.62895] | +.15334 to +.46582 |
| W+C both ≤5% | 8 | .01593 / .01658 | −.00065 [−.00729,+.00365] | −.00461 to +.00331 |
| P3 original | 7 | .08470 / .25712 | −.17242 [−.26834,+.33424] | −.13620 to −.00162 |
| P3 both ≤5% | 3 | .03534 / .25712 | −.22178 [−.26834,+.33424] | −.13392 to +.16737 |

S+P still loses at the point estimate after **any** one test kernel is
removed. Both selectors are sensitive to which problems, not just which
arms, are sampled. Intervals here use the declared seed throughout (the
reviewer's independent 4104 replay need not have identical endpoints).

### Can a better exposure constant fix this? [D, post hoc]

No, within this model and stated margins. `tools/codex_mech_bounds.py:ratio_interval`
intersects `0 ≤ u ≤ 1` with the two linear inequalities for
`lo ≤ (a+b u)/(c+d u) ≤ hi`, using positive service. Margins are
symmetric in pp, **not confidence intervals**: use the original floor,
also both arm nulls on Stream-K. The following are consistency checks,
not calibration. Exact witnesses: `graph/codex-mech/bounds.json:cases`.

* Only u_R in [.32592,.43936] can simultaneously reach all three 10435
  observations within those margins, below the .54441 ID estimate. On
  full grids both idle coefficients vanish and 12/12 are outside the
  margins. Changing exposure cannot repair their background terms.
* K19 **parallel(DP)** 126 and 127 have no serial handoff price. They
  require u_C in [.09127,.12383] and [.14257,.18575] respectively,
  disjoint, even though the **same** kernel is involved. K8 partials
  111 and 113 require [.58285,.69742] and [.05273,.37274]. Giving
  each kernel its own constant would not suffice with other terms fixed.
* Stronger: drop **all** incremental SK charges except transfer work;
  keep only common dispatch d and permit any u_C. The fractional-linear
  `Q_SK/Q_DP` is a weighted mean of `B_SK/B_DP` and `L_SK/L_DP` with
  nonnegative denominator weights. Its minimum is at an endpoint. At
  K26 116 and 117 the model therefore cannot cost less than **+62.076%
  and +42.572%**, vs +23.537±1.168% and +5.467±1.000%. Raising a
  nonnegative launch or handoff penalty only makes this worse. W 104
  is the separate zero-cut counterexample: −2.949±1% cannot come from
  any nonnegative SK surcharge on otherwise unchanged service.

**Graph proposal, not an enable.** Split the
`PARTIAL_TILE_FIXUP → EXPOSED_SPAN` edge at `PARTIAL_PANEL_SERVICE`.
Let κ be effective service per partial byte divided by service per panel
byte. The frozen model assumes κ=1. A variable κ scales transfer events
in `B_SK` and each line `iterations + events × κ × partial/panel` in the
span envelope. `tools/codex_mech_bounds.py:path_lines` reconstructs these
lines independently from tile fragments. Readiness of a peer at position
j contributes its first fragment, its publish and the remaining reads;
the maximum over owner and peer paths reproduces the frozen span at 1.
For **some** exposure to fit at least one endpoint must not exceed the
observed upper ratio after removing common dispatch. Solve each endpoint's
linear inequalities, take the larger cap. 116/117 imply κ ≤ .45552/.41586
respectively (`graph/edits/codex-mech-guard.json:predictions`). These are
necessary upper bounds, **not** candidate values. They could also be a
symptom of overpricing the raw span. Leave this edge unpriced until
independent evidence identifies the exchange or invalidates the work/span
model. Do not feed back labels or extrapolate a winner.

Checks: `python3 tools/codex_mech_sensitivity.py --check`,
`python3 tools/codex_mech_bounds.py --check`. For the raw direct ratios,
`python3 tools/codex_mech_direct.py --check` additionally needs the
archived slots. R11 independently reproduced the original 43 contrasts
and 80 intervals (`notes/codex-review-4.md:R11` on the review branch).

### Canonical bridge and peer matching contract [F, P]

`python3 tools/codex_mech_bridge.py --check` loads a temporary v2
overlay through `tools/graph_core.py:Graph`, round-trips each new edge,
executes `apply_edit` on structural fixtures carrying the incumbent tile
and effective GSU 1, and checks all 43 admitted operations and reference
closures. The fixture's stagger fields exercise the clamp, not a claim of
an additional argument capture. The session projection, **not** default
`graph_core.predict`, prices those paths. Cutting
`perf:IDLE_SERVICE->TIME` removes the term from **both** denominators and
numerators and changes just the three underfilled contrasts. Replacing
the unit partial-service edge by the unpriced guard makes the 17
transfer-bearing paths return `None`, not a zero price. This is a guard
test, not an alternative scored subset (`graph/codex-mech/bridge.json:1`).
R12 independently matched 14 P3 archive hashes and 168 relevant slots.
Five of seven P3 test kernels also occur in the primary stream archive;
these are distinct acquisitions, not independent kernel replications
(`notes/codex-review-4.md:R12` on the review branch).

**Before reading the peer models.** Compare frozen prices, not each
side's own best control. Match by archive, physical dimensions, exact
incumbent, realized path and denominator. P3 must use the seven explicit
MIDs in `graph/codex-mech/bridge.json:p3_mid` (intersection only).
In the two primary archives use the same verified cell or the matching
split and clamp with a common acquisition; compose the peer ratio if
it prints both legs vs on. Use the same loss and paired seed with
`our score − peer score`. Report in-sample overlap separately, neither
an extrapolation test nor part of a mutual holdout. No peer price
means no matched comparison. Option B remains label-only. For any
additional common shapes on peer ID, reapply the **unchanged** model to
their supported launch facts only; do not re-estimate. No pooling
across different benchmark protocols. No use of K12 or 10424 for a
disjoint comparison, including aliases. Misleading comparisons of
different denominators would be worse than empty coverage.

**R22 correction (replay only).** I reproduced the reviewer's five
mispriced faults in seven at `5e8aad9d9e8`. Partial-service edges with
the right ID but different formula, sign or endpoint and rows missing
an incumbent UID or edited index reached a numeric answer. Published
inputs were not affected. `tools/codex_mech_bridge.py:document,seals,price`
now admits only the original typed records, fixed services and
independently reconstructed normalized v2 views (ordinary, the idle
cut, the explicit unpriced guard, or both). It is not a general graph
evaluator. `tools/test_codex_mech.py:Diagnostics` checks changed and
absent bindings and edge definitions. Prediction change on the 43
accepted rows: zero; the same 3 prices change on the cut and 17 abstain
under the guard. `graph/codex-mech/bridge.json` unchanged.
Replayed `073ced9bdc9e:tools/codex_review_bridge4.py ad8d825786c e69ecd72dce`
without diagnostic mode: 0/7 faults still priced. R23 confirmed.

**M3 extension freeze.** Peer design `3ad736bf4c1`, probe table
only. Before consulting peer prices or timing outcomes, apply the
unchanged model to 203–205 and 207–209. Freeze the exact affine
prediction (slope × incumbent µs + intercept µs) and structural fallback
in graph/edits/codex-mech-cross-sk.json. Refuse 210 (validation skipped)
and 201/202/206 (R2 guard: uneven splits with possible per-tile extras).
The publication order relative to the peer's *device run* is not
controlled here. This is a cross-projection on peer ID, not our primary.

### To graph-mag-2: M3 count and price disagreements [F, D]

Pins: their `3ad736bf4c1`, our `2398682d911`. See
`graph/codex-mech/peer-sk-design.json:geometric_comparison` and
`tools/codex_mech_peer_sk.py:compare_counts,replay_controls`. R14 also
finds these geometry issues. Keep both original price tables unchanged.

* 201/202/206: the `tools/graph_core.py:1876-1899` ceil-stride proxy
  counts 35/160/213 inside cuts versus 37/183/235 under a global
  first-extra prefix or 20/144/200 with per-tile extras. The launch
  summaries alone do not settle this (`T/src/StreamK.cpp:443-468`).
  Abstain on actual counts and prices unless the mode is identified.
* 204/205: 176/91 **cuts** are right, but the parallel path transfers
  **192/104** partials, including the owners. That is 786432/851968
  logical write + read bytes rather than 720896/745472. A separate
  conversion launch, not four/three serial handoffs
  (`T/src/ContractionSolution.cpp:628-646,6793-6859`). These are full
  tile equivalents before edge masking, not measured DRAM bytes.
* 207–209: peak two segments not three; the longest owner chain still
  consumes one peer although `split_depth` is zero. In 203, f=3 indeed
  gives two peers. Keep log₂ as an exposure hypothesis, not a decoded
  dependency (`T/tensilelite/Components/StreamK.py:1475,1708-1806`).
  Separate exact segment, transfer and dispatch edges from the unknown
  cost of exposing each one. Do not promote skipped 210 to validation.

**Structural forecasts disagree even in sign.** On 203, 204, 207,
ours vs their A/B: −50.64 vs +105.24/+30.56, −80.52 vs +153.24/+21.77,
+2.65 vs −6.16/−9.53 percent. Different baseline-time hypotheses;
not an isolated edge contrast. A uses 7.1896 µs × ceil(log₂ f) and
fix multiplier .22972; B effectively zero split time, multiplier .28009
and DRAM efficiency .61042. Both scale work using active groups per
wave, ours by exposed span. Independent replay of their anchored rules
(`tools/graph_mag2_sk.py:129-192` and
`graph/edits/graph-mag2-sk-frozen.json:design_constants` at their pin)
matches all 72 control values within the exported anchor precision.

**Historical diagnostic only.** Their A and B were fit to the old
30 cells, including nine skipped validations. On the common 21
pass/pass cells the 12 S+P score .32885 ours vs .04271 A, .03599 B,
.16441 zero (`graph/codex-mech/peer-sk-design.json:panels`). This is
in-sample for them; the peer prices are diagnostic, **not** accepted
calibration evidence. Evaluate the six new contrasts separately at
the same measured incumbent. Report A and B, not a selected refit,
and repeat the comparison where both nulls are ≤5%.

### M3 external comparison at fixed coefficients [M, D]

The frozen model **wins on the three admitted S problems**, not on the
combined test. These are new shapes on two kernels already in their
training, not a new kernel-disjoint E evaluation. Do not extrapolate
to the other three S probes (ambiguous) or erase the old primary miss.
R14: the A/B comparison describes their frozen protocol **despite**
the skipped validation in their old calibration. No new estimate uses
those skips. We use neither their subsequent fit nor their model choice.

Peer timing `cadbe20211f:data/graph_mag2_sk_cells_gfx942.csv:4-6,8-10`.
`tools/codex_mech_cross_score.py:audit,admit,price` checked all 27 files
against the immutable manifest, two probe stages and validation where
performed, pinned UIDs, indices, exact summary and fallback fields, all
240 slot echoes and reductions. Nine pass/pass probes, six prepriced
and admitted (144 slot calls). All six have both maximum arm nulls
≤5%; the sensitivity is identical. Unchanged affine prediction at the
same median incumbent time as A and B; label is ratio of means.
Reproduce `python3 tools/codex_mech_cross_score.py --check` from the
published commits, append `--raw` to repeat private archive checks.

| cell | measured % | ours % | A % | B % | max arm null % |
|---|---:|---:|---:|---:|---:|
| S203 | −43.93 | −51.41 | +6.94 | −63.88 | .53 |
| S204 | −66.44 | −71.66 | −13.23 | −83.21 | .49 |
| S205 | −77.23 | −71.07 | −43.34 | −86.38 | 1.33 |
| P207 | +2.68 | +1.64 | −7.31 | −9.34 | .67 |
| P208 | −11.56 | −19.09 | −20.91 | −25.31 | 3.54 |
| P209 | +.38 | +14.86 | +.16 | +1.02 | 2.24 |

`graph/edits/codex-mech-cross-score.json:edits,panels,structure_panels`
holds both sets of predictions and paired intervals. Same 10,000
resamples of problems, not slots or kernels, per comparison:

| panel | ours | A | B | zero | ours−A [95%] | ours−B [95%] | ours−zero [95%] |
|---|---:|---:|---:|---:|---:|---:|---:|
| S+P | .13897 | .37866 | .30440 | .35070 | −.23969 [−.76179,+.08254] | −.16542 [−.43408,+.06935] | −.21173 [−1.08159,+.11969] |
| S | .16905 | .91182 | .51355 | 1.09179 | −.74277 [−.78080,−.50248] | −.34450 [−.52366,−.27408] | −.92274 [−1.24044,−.43535] |
| P | .08892 | .10236 | .12451 | .02641 | −.01344 [−.09226,+.13265] | −.03559 [−.11441,+.12843] | +.06252 [−.03397,+.13101] |

Structure-only on S: .27124 vs 2.02097 A, 1.28873 B, 1.09179 zero;
same direction. The three S misses still exceed both observed nulls.
P209 (K26) again contradicts unit service: necessary multiplier ≤.69542
under the same post hoc nonnegative-SK-cost relaxation at a 2.2412 pp
margin. No exposure alone explains S205 at 1.3278 pp with frozen fixed
costs (`edits[0].predictions:consistency`, not a confidence level).

**No mutual E test.** Exact join on the seven archived P3 MIDs vs
`f2a9605eb73:graph/eval/graph-mag2-sk-e-predictions.csv:mid` yields
zero. E has 305 rows / 145 problems including 52 Stream-K/stealing;
R5 sensitivity removing K12 aliases in
`graph/eval/graph-mag2-split.csv:96,139-141` gives 301 / 144 including
48, still zero matches (`graph/edits/codex-mech-cross-score.json:peer_E`).
No score on unmatched problems. This is a separate sensitivity, not a
new definition of E.

### Proposal to graph-core: derive fan-in, do not infer a tree [D, H]

Take the **count** edit, keep the **price** experimental. The v2
projection in `graph/edits/codex-mech-static-fanin.json:overlay` is an
alternative to the base static price on regular S only. It adds
`SK_REALIZATION → SK_FAN_IN`, routes the partial and fill effects
through `EXPOSED_SPAN`, and prices handoffs separately. The same
`add_node(StreamK)` as the base, same tile, GSU 1, USO off; no new
argument, packing, kernel or additional costs beyond the represented
SK action (partial workspace, code object, possible second launch).
It is not a product change, pattern to enable automatically, or a
modification to default `graph_core.predict`.

Let f=G/T be an integer ≥2 and p the parallel indicator. Require
I≥f, G≤304, and for the linear tree path f dividing I. Every worker
then has one segment; C=T(f−1) cuts, X=C+pT transfer pairs, H=(1−p)(f−1)
serial peers. In units of an input panel, call a partial U. With equal
tree fragments the first producer is ready one U after the owner's
mainloop and the owner consumes f−1 such units. With parallel reduction
the longest producer writes once and the conversion reads f times.
Thus **under the frozen unit-cost hypothesis**:

    mean = (TI + 2XU)/304, span = ceil(I/f) + (f+p)U
    extra = setup + Hh + pd

Use the frozen Q ratio, not another fit. `tools/codex_mech_fanin.py:counts,price,proposal`
independently evaluates this closed form on 7 historic S, 4 P3 and 3
M3 cases. Canonical clamp/contract, counts, three signed time terms and
prices agree with the enumerated forecasts on all 14. The alternate
edges live only in a temporary v2 view; a missing or unpriced input
refuses, not a zero delta. `tools/test_codex_mech.py:StaticFanIn` also
checks mispacking, wrong path and uneven cases. P is outside this
projection; see the unpriced `PARTIAL_PANEL_SERVICE` guard above.

**Counterweight to the M3 result.** On all six matched problems the
independent A/B calculations agree with the subsequently published
`bf363edd51e:graph/edits/graph-mag2-sk-split-chain-saturation.json:cells`
to export precision. Their unchanged **phase-2** control beats our
point on S (.10620 vs .16905, ours minus it +.06285 [−.09640,+.13327])
and S+P (.12662 vs .13897), not P (.14704 vs .08892); none resolves
(`graph/edits/codex-mech-static-fanin.json:phase2_control`). This
additional diagnostic was not the predeclared A/B comparison. The win
over both proposed peer edits and zero on three problems is not a
case for replacing the incumbent predictor. R16: the later 40-cell
fit also includes skipped validation; not used here.

**R18–R21 update.** R19 independently verified all 14 S counts and
prices and 51 helper refusals. In particular **P3 S alone** loses at the
point on four problems (.41727 vs .29873 zero); this is not the full
P3 panel (`f97649051fb:notes/codex-review-4.md:R19`, review branch;
`graph/edits/codex-mech-static-fanin.json:edits`, mids starting `p3/`).
Their later peer freeze `048df86e664:graph/graph-mag2-sk-constants-passpass.json:rows`
removes the ten skipped validations, leaving 30; it supersedes their
E fit, **not** the earlier A/B design forecasts. The same 52 test MIDs,
identities and denominators, no matched P3 even before removing the four
K12 aliases (`graph/eval/graph-mag2-sk-e-predictions-passpass.csv` there;
`tools/test_codex_mech.py:PeerDesign.test_passpass_replacement_support`).
No substitution of post-measurement coefficients into the comparison.

### M2 geometry extension [P]

`ad8d825786c:data/graph_mag2_m2_{set,probe}_gfx1201.csv:2-17` only,
before reading peer M2 prices or results. Freeze **33** contrasts vs
their own USO1 g1 on all 11 admitted problems. E exclusions stay out.
`tools/codex_mech_cross_split.py:project` and
`graph/edits/codex-mech-cross-split.json:predictions` apply the original
model: 18 underfilled, 15 full. No pin 10424 or 96×128×64 collision
here or in the 22 M1 probes at `c7fa8405e8d:data/graph_mag2_m1_probe_gfx1201.csv:2-23`.
This is not a claim about old training data or actual timing start.
Require validation and all repeats. Compare paired problem errors to
zero, their declared primary fill_wgp, fill_cu, nofill and our cut.
Compose ratios against the common clamp, never subtract percentages.

### To graph-mag-2: M2 disagreements [F, D]

`5e8aad9d9e8` vs `ad8d825786c:graph/edits/graph-mag2-m2-frozen.json:cells`.
Their validation target is against **base**, ours recovery against
**clamp**. For each model divide its split ratio by its own clamp ratio.
`tools/codex_mech_peer_split.py:compare,fill_log` ties all 33 actions to
the probes and reconciles the primary dlog paths to print precision.
The models disagree on sign in six cases. Examples in
`graph/codex-mech/peer-split-design.json:contrasts`:

* 10445 (48 groups), g8: −15.49% vs +35.92%. Our fill credit −15.34 pp
  vs theirs −5.62 pp. **Most** of this gap isn't fill. 10638 (40
  groups), g8: −19.12 vs +30.16, credits −26.42 vs −24.20 pp.
  Their compute factor is full here, but memory fill isn't: with at
  least four waves per group the 32-WGP threshold is distinct from
  64/1.25168 groups (`tools/graph_core.py:1875-1888` and
  `graph/graph-mag2-fill-constants.json:arms.fill_wgp` at their pin).
* The three 8-group problems all share 10591, 16 waves per group,
  occupancy 1. At 2048×128×11008 g4: −57.01 vs −69.35%, credits −70.21
  vs −91.94 pp. The larger gain here and smaller gain at 48 groups
  are falsifiable. The five full problems get zero credit in both.
  No new threshold inferred from test outcomes.

**Two edge cuts.** Their `nofill` changes the fitted background as
well (`tools/graph_mag2_fill.py:293-324` at their pin). For a one-edge
check hold the WGP coefficients fixed, remove just the published
`GRID_FILL` dlog contrast, rounded to six decimals. Our ablation also
holds all remaining parameters fixed. For g=1 serial B and idle I,
let L be the normalized `IDLE_SERVICE` summand at the original
denominator and d₀ the prediction at u=0, both in pp. Recomputing **both**
arms makes the total fill credit `L − d₀ uI/(B+uI)`, not just L. Example:
10435 g2, −36.600 direct plus −2.314 through normalization = −38.914 pp
(`tools/codex_mech_cross_split.py:idle_cut` and
`graph/codex-mech/peer-split-design.json:historical_under`). The
other services do not change, their denominator does.

### M2 external recovery: collect the fill credit, not an enable [M, D]

**Timing disclosure (R23).** External replay of a **prior rule**, not
a pre-acquisition price file. December 16, 2026, UTC−08: our original
identified forecasts `a1f964b879e` 16:28:09; their M2 freeze `ad8d825786c`
16:54:52; first timing header 16:55:03; our M2 projection `5e8aad9d9e8`
16:56:09, after the start of six of 44 repeats. The projection used
probes and the prior model only, before consulting prices or outcomes.

`tools/codex_mech_fill_score.py:audit,ledger` replays the 60-file manifest
at `767e3ab34dc:data/graph_mag2_m2_raw_manifest.txt`, including the
headers, through the `9b1cc2fa33a:tools/graph_mag_split.py:parse_probe,cells_table`
reader bound to the M2 identities. All 16 probes, including validation
of five arms, and the entire 11 × 4 × 12 timing schedule reproduce the
committed ledger. Pin both the manifest and data, not a score file.
Three problems fail the original median null ≤3% rule (3.33, 3.20,
3.30%; `data/graph_mag2_m2_cells_gfx1201.csv:2,26,34` at that commit).
No incomplete-repeat exception. This leaves eight problems, six pins,
384 slot calls, 24 contrasts. `tools/test_codex_mech.py:PeerFill`
checks slots' aggregate identities, ledger mutations and v2 edit
closure on every admitted recovery. `python3 tools/codex_mech_fill_score.py
--check --raw` for full replay, omit `--raw` for the pinned data check.

**Per problem, vs clamp**, same paired protocol, fixed models.
`graph/codex-mech/peer-split-score.json:panels,directly_paired` and
`graph/edits/codex-mech-cross-fill.json:edits` contain prices, terms,
intervals and source lines. WGP is their primary. Off is our idle cut.

| panel | problems/pins | ours | off | WGP | CU | nofill | zero | ours−zero [95%] | ours−WGP [95%] |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| all | 8/6 | .18513 | .32519 | .20106 | .16994 | .30206 | .19338 | −.00825 [−.82457,+.14745] | −.01593 [−.08196,+.15576] |
| under | 4/2 | .14702 | .86879 | .12273 | .08023 | 1.15360 | .94131 | −.79429 [−.97907,−.00177] | +.02428 [−.10651,+.27189] |
| full | 4/4 | .22540 | .22540 | .21217 | .21536 | .20932 | .12960 | +.09580 [−.01790,+.30924] | +.01323 [−.02349,+.15513] |

**Where the graph helps.** Underfilled only: retaining
`SummationSplit → IDLE_SERVICE → TIME` beats cutting it by .72177
[.04601,.96821]; their fixed-coefficient `GRID_FILL` beats its cut by
1.03266 [.17050,1.35093]. Neither helps full grids. Keep the v2 idle
edge as a hypothesis with saturation and denominator closure, not as
an additional credit on top of their fill model. No resolved comparison
between us. Three of four underfilled problems use **one** pin, 10591.
Only 10638 bridges the 32–63 group range. Its tiny .00177 error advantage
over zero is not evidence for a threshold. The historical primary still
misses. No cumulative pooled claim across protocols.

Sensitivity: pair g and USO1 **within** each repeat, then take the
median. Printed repeat times reproduce raw ratios within .001 pp;
this choice shifts the observed contrast by up to 1.762 pp. All:
.19182 vs .19914 zero, gap [−.82439,+.14629]; under: .14828 vs .94301,
gap [−.97910,−.00512]. Direction of the result survives. On the
disagreement 10638 g8 the actual was **+5.94%**, not −19.12% or
+30.16% (`data/graph_mag2_m2_cells_gfx1201.csv:30,33`). At 10603 g8
both credits are zero and both prices miss: +69.48/+48.37 vs **−8.14%**
(`:42,45`), another background failure. Excluded 10445 is not scored.

R25, post hoc leverage: take one median error per problem as before,
then one median per kernel. On all eight problems this **reverses** our
point vs zero: .18513 vs .14720, gap +.03793 [−.45909,+.22270]. With
problem weighting, omitting any one kernel gives a gap from −.03673 to
+.07446. Underfilled only, omitting 10591 leaves one case and an
advantage of just .00177. No generalization claim on two pins
(`tools/codex_mech_fill_score.py:dependence`,
`graph/codex-mech/peer-split-score.json:post_hoc_dependence`).

**Different question, R22.** Their C1–C3 use pooled split arms against
shipped, not the matched recovery endpoint. From the same pinned trials
(`graph/codex-mech/peer-split-score.json:peer_vs_base`): C1 holds at the
point (.16349 WGP vs .43444 nofill, .18631 zero); C2 holds on three
quarter-filled problems (all nine split arms faster than shipped by
more than their own floors); C3 fails on the one retained 32–63 case
(.28008 WGP vs .15363 CU). No arm chosen based on measured times.

### Why a single fill coefficient fails even on one kernel [D, post hoc]

10591 g2, M=2048, N=128, K=11008 vs 24576. Eight groups, 32 slots,
same start class for both parts. Within each problem the main service B
is unchanged by the split; the common FP32 post costs 4,194,304 logical
bytes. Thus the time ratio is `(1+u_R+post/B)/(1+3u_R)`. The difference
of percent deltas, shorter K minus longer K, must be **positive for any
shared u_R in [0,1]**: +.98482 to +3.93928 pp. Observed **−18.41374 pp**,
or −18.25828 with direct pairing. Even adding both descriptive leg-max
floors leaves −16.68894 pp, not a statistical bound. This is an ordering
contradiction within the frozen structure, not a claim to know whether
service changes, placement or another effect caused it.
See `tools/codex_mech_fill_score.py:order_witness`,
`graph/edits/codex-mech-cross-fill.json:order_witness`, and
`767e3ab34dc:data/graph_mag2_m2_cells_gfx1201.csv:6-7,14-15`.
