# Pricing an incumbent edit from exposed work

**Verdict.** A split-stride penalty substantially improves magnitude on
two problems, **not** the predicted recovery vs clamp. The identified
graph narrowly beats zero pooled and by problem in its own archive;
it loses on the original Stream-K family. On matched indexed rows the
peer's gated model wins. Do not enable a feature from these predictions.
The last section lists the specific edges and rows to take to graph-mag.

## Before measurements or peer fetch, 16 December 2026

**[H]** Splitting a tile can shorten one worker's chain without reducing
the service demanded from the whole chip. Conversely, an interleaved
split can break locality even though it spreads the starts. These are
different edges. Price both; do not infer a win from worker count alone.
This is an overlay, not a new kernel or an enable recommendation. Paths
are relative to `polymorphic-tensile/`; `T/` means
`../projects/hipblaslt/tensilelite/`. Symbols below refer to
`tools/codex_graph2.py` unless qualified.

**[F] Freeze protocol.** Base `6b6fb711d5e`. The experiments in the notes
and their failures were already known. This is a retrospective holdout
from **identification**, not a blind choice of hypotheses. The first
commit of `graph/codex-2/prior.csv` freezes the equations, constants,
calibration transform and 809 predictions before fetching either peer.
`tools/codex_graph2_freeze.py:population` reads the historical manifests
by digest and projects descriptors, not times, into `predict`. Its
`check_disjoint` compares reserved `(M,N,K)` against **both** ledgers
and the transfer archive irrespective of architecture, pin, dtype or edit.
No validation/test geometry is used to set a service. No curve search,
substitute solutions, Origami estimates, measured grids as predictors or
elapsed incumbent times. The reference is always the denominator of the
recorded comparison, not necessarily the unmodified incumbent.

### Frozen service graph [H]

* **Stream-K.** `schedule,stream_terms,peak`: for T output tiles, I K
  iterations, C compute units (CUs), resolved incumbent split g, worker
  grid G, compare `ceil(Tg/C) ceil(I/g)` with `ceil(G/C) ceil(TI/G)`
  steps. These are approximations, not a replay of scheduling. Per-step
  work is the maximum of padded operations at CU peak, both input panels
  at the lesser of 64 B/clock or L2/C, and half a dependent load (two
  in flight). Add one output service per critical segment. Never go below
  the larger of compulsory bytes/HBM and all panel bytes/L2. A thin output
  can hit this shared floor before filling the chip. Use chip constants
  from `tools/graph_core.py:ARCH` as scenarios, not its cost model; four
  real products for complex, slower input type for mixed. Do not transfer
  cache rates as hardware facts (`:ARCH` labels assumptions for gfx950).
* **Serial work.** Pay one dispatch on either path. The incumbent with
  g>1 also pays one dispatch and two partial-buffer passes at the last
  cache tier. A static cut pays a read latency and two partial transfers
  per tree level. A queue pays `parts-1` levels for last arrival. These
  idealizations omit overlap and special reduction algorithms. Charge
  218 issue cycles per persistent segment: one per extra instruction in
  the 16-branch + 202-instruction example in
  `graph/edits/feature-enable-p3-persistent-fixed-cost.json:nodes[0]`,
  **not** an instruction count for each kernel. The edit also incurs
  workspace and correctness gates (`notes/feature-enable.md` §§2, 12.7).
* **Stealing.** `queue_path`: eight home banks. For round-robin counts
  `d(n,q)=n//8+[q<n%8]`, charge `d(items,q)+d(G,q)` tickets plus
  `d(G,q-1 mod 8)` only on the stealing path. The terminal miss is per
  worker, not per item (`T/tensilelite/Components/WorkAssignment.py:555-638,683-771`;
  `notes/codex-ws.md` §Frozen tests). Use the greater of busiest-bank
  service and the dependent chain of pops. Assume equal jobs and no
  credit for unobserved skew. The stealing increment is S/Q, **not**
  S/A. Price effective static Hybrid arms as static, not as stealing.
  The item count, not the nominal split field on whole-tile launches,
  determines parts (`tools/codex_graph2_freeze.py:dynamic_parts`;
  `T/src/StreamK.cpp:334-348`).
* **Removal/column.** `address_terms,address_price` extend the earlier
  signed interval (`tools/codex_graph_model.py:rdna_service,coincidence_bounds,overlap`).
  Keep mandatory vs possible 256-byte class coincidences over a 4 KiB
  period, opposite-tile sharing and the lag-limited reload window. Expose
  a fraction `min(1,largest_input/64 MiB)` of that pressure for repeated
  calls. Take the maximum with the padded issue floor, add serial layout
  work multiplicatively and project the unit ratio onto the resulting
  interval. Structural identities remain exactly one. These are scenario
  intervals, not confidence intervals or measurements of channel hashing.
* **Split.** `split_terms,split_price`: assume a common row phase for the
  calibrated 64×64×64 f16 kernel. Charge row-origin coincidence of all
  tile/part starts. The driver after removing StaggerU becomes split index
  times DepthU, or a chunk for coalesced splits (`T/tensilelite/Components/GSU.py:492-499,551-565`;
  `notes/uso-column-mode.md` §§5.2, 5.6). For each operand with a second
  consumer, an interleaved stride **strictly above** two 256-byte granules
  exposes up to another pass in the unit prior. The two-granule horizon
  is a hypothesis motivated by prefetch depth 2 (`graph/kernels_gfx1201.csv:26`)
  and the known 4→8 cliff (`notes/uso-column-mode.md:597-614`). It is
  not a claim of a cache threshold. Add `2gMN*4` bytes for partials,
  no extra fitted launch or short-loop tax. Replay is an *effective*
  residual including any omitted post-kernel work, not a hardware counter.

See `graph/edits/codex-graph-2-service.json:edges` for signs, magnitudes
and regime conditions. `python3 tools/codex_graph2_freeze.py --check`
reproduces the points without scoring.

### Disjoint service identification [P]

**Exactly two local problems**, both TN f16, batch one, incumbent from
`graph/kernels_gfx1201.csv:26` (10613, scoped index 729; correspondence
in `notes/uso-column-mode.md` §5.3). Measure only this same solution
under the runtime launch edits. No codegen change; the runtime split
control and new invocation change arguments, not assembly
(`notes/uso-column-mode.md` §§5.1, 5.4). Pre-measurement forecasts from
`graph/codex-2/prior.json:pre_measurement`:

| M×N×K | edit vs on | prior latency | parameter |
| --- | --- | ---: | --- |
| 4352×128×16384 | USO1, GSU1 | +21.863% | excess read service per exposed collision |
| 3968×128×15872 | USO1, runtime GSU8, interleaved | +127.350% | extra pass-equivalents per at-risk byte |

Use nine mirrored blocks per problem, with both controls and the edit in
each block. Reduce by the median of the nine block ratios of arithmetic
mean times. Report run-to-run SD and control-pair noise. Validate before
timing; check exact kernel identity, split, axes and call count. Do not
interpret a timed result as a uniformity test. `identify_rdna` solves the
two linear equations in that order on the active memory branch. Require
positive exposure, positive residuals, each signal above its own control
noise and complete evidence. Otherwise the branch stays at the declared
prior and is labelled unidentified. The starting values mean half a
service per colliding pair (preceding interval prior) and one extra read.

**One MI300X service test**, no GEMM search. Nine complete blocks of a
minimal dispatch, dependent reads and return-valued atomics. Compare
128 to 64 steps in the same kernel per mechanism. Eight independent
counter lines, 304 workers total. Predeclare 2 µs dispatch, 256 cycles per
dependent read and 256 + 2×38 cycles per bank round (one 128-byte line
per worker at 64 B/clock) as order-of-magnitude scenarios. Predicted
128/64 deltas +79.596% reads, +83.496% tickets (`probe_predictions`).
`identify_cdna` takes median empty time and median paired differences
divided by 64. Require complete positive, resolved differences; otherwise
report priors, not inferred hardware. Transfer dependency and bank costs
to gfx950 **only as a cycle-scaled hypothesis**, not a device calibration.

### Fixed report [P]

Freeze identified forecasts **before scoring**. Report prior and identified
median absolute `log((100+pred)/(100+obs))` vs zero and midrank Spearman
per family and pooled, equal-problem sensitivity and ±1 percentage point.
Preserve the predecessor's n=720 as a compatibility statistic only. Mark
the `pin=-1` heuristic archive separately and exclude it from indexed
evidence. Report P3 separately (89 grid-matched, three intent-only rows
not scored). Do not count a queue win as a stealing win or imply 12 split
measurements are 12 independent problems. Compare the other model only
after both freezes, on matching actions, references and problems.

### Admission before timing [F, M]

Baseline and candidate use the same host rebuilt at `ad61d3d8344` (no
hipBLASLt diff from `6b6fb711d5e`). Commands from this directory:
`bash tools/codex_graph2_device/build.sh`, then
`python3 tools/codex_graph2_probe.py local gate`. The first device check
stopped before launches: HIP reports 32 processors here (not 64 CUs;
`graph/codex-2/gate.txt:9`, also `tools/col_ring/evidence.py:Trace`).
Corrected this runtime check, rebuilt the client only (`build.sh client`);
**no** change to the graph, jobs, geometry or prior. WSL `rocm-smi`
could not initialize; the launcher holds `orchestration/gpu-lock.sh`,
requires no device opener and runs the process check before launch
(`tools/codex_graph2_probe.py:locked_run`). Clock control unavailable.
Private pattern database unset; pattern lookup skipped, not a pass.

* CPU: `tools/codex_review_column.py:verify_build` passed on the
  existing scoped option-B control: renumbering 729 to 10613 matches
  full metadata, main object and post bodies identical to full; 718
  assembly sources checked against split builds. The tested **runtime**
  change uses only the control library (digests `graph/codex-2/gate.txt:1-7`),
  not those variants. No device-code patch. The predicted difference is
  in the packed word and induced work: from `0x01200001` to `1` or `8`
  with no coalescing, an extra reduction only on 8. See
  `tools/codex_review_column.py:split_launches` and
  `tools/codex_graph2_device/incumbent.cpp:Arm,hipExtModuleLaunchKernel`.
  Check index, UID, symbol, alpha/beta, pointers, geometry, stream,
  offsets, grid and post dispatch **on the actual route**, not UID alone.
* GPU: `graph/codex-2/gate.txt:10-39`. GSU8: 992 groups, 16,252,928
  scratch bytes and PostGSU8/VW4; clamp: 136 groups, zero scratch.
  Exact integer-scaled outer products passed on every output. Of
  557,056 and 507,904 outputs, respectively 6,464 and 4,224 differed
  bitwise from the first row under replicated rows on the **on** arms;
  zero under both edits. Replicated columns: zero differences in every
  arm. Two different output prefills gave identical hashes per arm and
  pattern (`incumbent.cpp:Problem::fill,Arm::gate`). This witnesses
  within-call row inequivalence, **not** stochastic run-to-run drift or
  proof of universal USO. The gate process exited zero with a HIP
  shutdown warning about two leaked signals; no timing in that process.

Timing admission fixed before acquisition: `tools/codex_graph2_probe.py:contrast`
requires the median relative signal to exceed **both** the median absolute
control/control difference and the SD of nine block ratios. No trimming,
no retry for noise. The local timing process must repeat all checks with
matching hashes. The MI300X service probe has no GEMM binding: validate
dependent-chain output, each counter and the sum of returned tickets
per bank (`tools/codex_graph2_device/service.cpp:main`). Its zero-step
case includes one result store. Its clock readings bracket the run at
idle; do not infer locked boost rates.

**[M] Local timing, 16 December.** `python3 tools/codex_graph2_probe.py
local measure` at `f0f097719a4`, identical host/client hashes and gate
outputs, same exit-zero signal-pool warning. `graph/codex-2/measure.txt:1-60,61-111`:
one process, 9 alternating ABBA/BAAB blocks per contrast, 4 warm + 48
event-timed calls per slot, 942 checked main launches per arm including
6 validation calls, 942 post calls on split only. Runtime/driver
70226015/70226015, HIP clock field 2,520,000 kHz. Median paired latency
+12.188% and +81.327%, both below prior and resolved (paired SD 1.285,
0.774 pp, null 1.562%, 0.886%). These **slowdowns** identify costs, not
recoveries. The input pattern for timing is general, not a replicated
operand (`incumbent.cpp:experiment`); correctness precedes timing.

**[F] Remote preflight correction.** The first attempt stopped at device
admission, no service launch: the inventory's MI300X exposed a generic
graphics marketing string. Instead require the observed physical regime
explicitly: card model 0x74a9, gfx942, 304 CUs, wave64, 2.1 GHz nominal,
191–192 GiB visible (`tools/codex_graph2_device/service.sh:guard`,
`service.cpp:main`). No change to probes, timing plan, prices or equations.

### Identification freeze, before historical scoring

**[M] Remote timing, 16 December.** At `e74c8632d24`, copy only
`tools/codex_graph2_device/{service.sh,service.cpp}` to an empty directory
on an idle MI300X node, `bash service.sh > service.txt` with successful
exit, then `python3 tools/codex_graph2_probe.py verify service FILE`.
No benchmark of a held-out GEMM. Same executable and code path per
64→128 contrast, 9 complete mirrored blocks of 2 slots per probe,
8 warm / 64 timed, one process. ROCm runtime/driver 70226015/70226015;
SCLK/MCLK 132/900 MHz idle before and after (not locked). No private
pattern DB. See `graph/codex-2/service.txt:1-11,12-101,102-103`,
`tools/codex_graph2_device/service.sh:guard` and
`tools/codex_graph2_probe.py:read_service,contrast`. Host-dependent
commands and large binaries are not archived. Scripts and raw records
are hash-bound by `tools/codex_graph2_identify.py:admitted`.

| 128 vs 64 | prior | observed | ratio SD | null | median us at 64 → 128 |
| --- | ---: | ---: | ---: | ---: | ---: |
| dependent reads | +79.596% | +87.912% | 0.550 pp | 0.565% | 9.219 → 17.310 |
| 8 ticket lines | +83.496% | +94.889% | 1.028 pp | 0.083% | 30.919 → 60.256 |

**[M→H]** `graph/codex-2/identification.json:contrasts,services,log_jacobian,leave_one_block_range,slope_checks`
contains the SDs (including times), inputs and inversions. Dropping one
block at a time is a sensitivity check, **not** a confidence interval.

| service | identified | drop-one range |
| --- | ---: | ---: |
| excess service / weighted coincidence | 0.28401 | 0.28152–0.29837 |
| extra pass-equivalents | 0.54754 | 0.54643–0.54774 |
| zero-step dispatch proxy (µs) | 4.88272 | 4.76245–4.88366 |
| dependent step (µs) | 0.12639 | 0.12636–0.12663 |
| 38-worker ticket round (µs) | 0.45840 | 0.45797–0.45868 |

* Local log-price/log-service Jacobian `[[.11396,0],[.01200,.29765]]`,
  determinant .03392 (`tools/codex_graph2_identify.py:elasticity`).
  Both contrasts invert exactly by construction. Two equations identify
  two effective services **conditional on** the assumed cache horizon,
  launch model and binding. This is not independent confirmation of
  replay, the channel period or the exponent. No kernel holdout for split.
* **Counterevidence to the shared-intercept assumption.** Median
  `2*t64−t128` is 1.112 µs and 1.580 µs; the zero-step median is
  4.883 µs (SD .195). Possible host enqueue limitation for the tiny
  case. The positive step differences are well resolved, but measured
  zero-step time is not identified as a serial GEMM intercept. Retain
  the preregistered proxy; **do not switch to the smaller numbers**.
  This synthetic test has neither network locality controls nor GEMM
  overlap. A queue cost prediction is not a measured work-stealing win.

`python3 tools/codex_graph2_identify.py --check` validates both freezes.
Identified forecast SHA-256
`772a7ad4b299c2933c8115d95a086853e1cfc99f65ae5a78fc071c84ea7b44e7`.
`graph/edits/codex-graph-2-identification.json` records the edge changes,
including **negative** evidence for split-8. Equal-problem sensitivity
uses the median of within-problem median absolute log errors (group by
arch, M, N, K, batch as in `tools/codex_graph_evidence.py:Regime.problem`);
also drop each such group from pooled row errors in turn. Unknown or
constant ranks are undefined, not zero. Report ±1 pp on every point,
not just on nonzero predictions. No peer forecasts read or scores run
at this freeze.

### Retrospective score after `ec576e6a2fc` [M]

Use `python3 tools/codex_graph2_score.py --check` and
`python3 tools/test_codex_graph2.py`. The CPU replay requires the local
historical Git object `772a96a6b38` (`tools/codex_graph_p3.py:SOURCE`).
`tools/codex_graph2_archive.py:ledger,verify_p3,verify_ws,bind` regenerate
the two ledgers and the exact forecasts. They check the archive's
acquisition lines, denominators, grids, coverage, launch summaries,
WS pins, slot order and measured means. P3's later summary adds
`identity_binding`; all other fields agree with the original. Three
P3 grid mismatches and two P2 mismatches are intent only; eight other
P2 comparisons lack passing validation (`graph/codex/p3-replay.csv:scope`,
`graph/codex/measurements.csv:scope`). None gets a price or a score.

**Evidence boundary.** These are aggregate archive replays, **not**
equivalent to today's `BIND` and launch evidence. Historical `pin` may
be a source solution index rather than a runtime ordinal. P2 lacks
complete UID proof. P3 has validated compiled summaries and edit UIDs
but not both runtime UID/index pairs in the table. The 12 original WS
contrasts have checkable pins and ordered slots (`data/codex_ws_slots.csv:2-161`,
`data/codex_ws_pins.json:pins`, `data/codex_ws_plan.json:arms`); two
separate witness launches per cell do **not** prove any particular steal
occurred during timing. Earlier mapping analyses retained reduced frames,
including heuristic `-1`, CV and null flags. Do not accept partial raw
repeats for a new run. No historical row can authorize deployment:
`graph/codex-2/scored.csv:release_eligible` is false throughout. Proof
classes, failure flags and source lines stay attached, not silently
converted into successful guards. No new uniformity claim from these rows.

**R9 clarification: a source guard is not a measured null.**
`scored.csv:noise_pct` is the source's threshold in percentage points.
Join `frame,line` to `graph/codex/measurements.csv:noise_kind` or
`graph/codex/p3-replay.csv:noise_kind`. In the 720: 567 median absolute
null, 68 legacy null maximum, 10 duplicate SD, 61 source guard, and 14
unknown. All 89 transfer thresholds are source guards. The corresponding
`scores.csv:within_noise` field is coverage of these heterogeneous
thresholds, not an SD or probability. For example, 210/567 ID vs 204/567
zero satisfy the median-null thresholds but 17/61 vs 19/61 satisfy the
original stream guards, and 33/89 vs 34/89 the P3 guards. The latter
include decision floors (`tools/feature_enable_p2.py:_contrast,1463-1464`,
`tools/codex_ws/report.py:summarize`); see `tools/codex_graph_model.py:metrics`
for the predicate and denominator. In contrast, the fresh probe null
comes directly from paired base slots (`tools/codex_graph2_probe.py:contrast`).

**Median absolute log time error**, lower is better. `ID` is the frozen
identified graph, `prev` the earlier signed interval, `ρ` midrank Spearman
of ID percentages. `±1` is the fraction within 1 percentage point, ID / zero.
No fitting, family-dependent model switching, or ranking the subset of
nonzero estimates. Source `graph/codex-2/scores.csv:10-37,166-171`;
`tools/codex_graph2_score.py:paired,groups`.

| frame / family | rows / problems | zero | prev | prior | ID | ρ | ±1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| predecessor | 720/91 | .017027 | .016905 | .016714 | .016603 | .557 | .406/.397 |
| split | 12/2 | .357104 | .256115 | .084058 | .044952 | .873 | .250/.000 |
| stream | 61/34 | .065630 | .084525 | .060085 | .084919 | .299 | .164/.180 |
| removal | 330/57 | .021674 | .019440 | .019440 | .017369 | .595 | .370/.364 |
| column | 115/22 | .023557 | .022608 | .022501 | .022608 | .625 | .304/.296 |
| policy | 168/42 | .004062 | .004062 | .004062 | .004030 | .536 | .655/.649 |
| remap | 34/4 | .013818 | .016552 | .016552 | .016547 | .862 | .353/.353 |
| separate P3 transfer | 89/21 | .073994 | — | .027394 | .041050 | .508 | .213/.213 |

* **Small pooled gain, not a general solution.** 156 better / 518
  ties / 46 worse than zero. The median gap is −.000424, with all
  single-problem deletion gaps negative [−.001724, −.000071]. One vote
  per problem: .019026 vs .019742 zero; the prior loses on this view
  (.022789). These are sensitivity checks, **not** significance tests.
  Indexed only n639: .015632 vs .016038; 81 heuristic rows as a separate
  compatibility control: .027708 vs .027708. Indexed without explicit
  null/CV/conflict flags n610: .015205 vs .015703. Drop policy n552:
  .024600 vs .028604. See `scores.csv:10-13,62-81,162-165` in that directory.
* **Removal gain depends on weighting.** Equal-problem ID ties zero at
  .015637 for removal, improves on column (.034550 vs .049752), and
  loses on remap (.019811 vs .013025). High remap rank is not enough.
  The column graph produces 95 zero prices (`scores.csv:14-29`).
* **Offer the stride cost edge, not a split decision.** Both split
  problems improve in median magnitude, all 12 contrasts beat zero,
  only three land within 1 pp. Interleaved split-8 on the first problem
  is still +83.93% predicted vs +111.65% observed; the second is +77.37%
  vs +78.07% (`scored.csv:702,707`). Even the best observed split here
  is +10.97% vs on. All six 4-way prices are **wrong direction vs the
  matched clamp**: predicted +3.88 to +16.40%, observed −33.58 to −13.86%.
  The same clamp can have a projected zero price despite a large
  observed loss (`scored.csv:697-699`). The substitution edit must price
  **both** endpoints. See `graph/edits/codex-graph-2-split.json:contrasts`,
  `tools/codex_graph_evidence.py:mapping_trials` for the within-repeat
  geometric reduction, and `tools/codex_graph2_score.py:split_record` for
  the forecast ratio and scratch. No parity, product patch or enable.
* **Reject unconditional CDNA transfer.** On 61 historical stream rows,
  the identified model loses even after deleting any one problem.
  Incumbent resolved `g=1`: .039904 vs .054062; **g>1**: .455195 vs
  .097127. P3 repeats this split (.023092 vs .074087 for g=1, .114877
  vs .050269 for g>1). P3's aggregate gain is not a gfx942 success:
  .107719 vs .031078 on gfx942, .028842 vs .100070 on gfx950. Twenty
  of 21 P3 problem keys already occur in the first stream frame
  (`scored.csv:problem` intersect by frame and family). No pooling.
  See `scores.csv:110-125,166-183`.
* **Do not confuse S/Q with S/A.** P3 S/Q .008900 vs .018233 zero,
  17/22 closer. The four original S/Q slots grouped into contrasts
  lose (.012042 vs .008673). Queue vs incumbent loses on P3 (.110265 vs
  .105300), as does static (.153043 vs .073994). See
  `scores.csv:126-141,184-195`; e.g. `scored.csv:710-712` records
  Q/A −40.14%, S/A −37.83% but S/Q **+3.85%**, not a stealing win.

### Next diagnostic, not a new fit [F, H]

At `scored.csv:155` (gfx942, 14 tiles, 16 iterations, incumbent g=5,
grid 28), ID says −31.86% vs measured **+33.58%**. The frozen model
`tools/codex_graph2.py:stream_terms` charges every g>1 incumbent a
second launch, and no edit a second launch. That is **structurally
wrong**: non-grouped `T/src/ContractionSolution.cpp:5542-5551,7399-7403`
exempts resolved mode 3 (single-kernel accumulation) from the GSU
conversion and separately checks parallel reduction. Widening a common
intercept cannot repair arbitrary sign errors. Diagnostic planned on
the same known archive: for each arm split cost into launch count and
nonlaunch service; take the analytic ratio endpoints at zero and infinite
common dispatch. Count misses even allowing source noise. Test the
conditional conversion edge separately as a **post-score** graph
counterfactual, never changing the reported forecasts or choosing a fit.

### Conditional launch diagnostic [F, H, post-score]

**The fixed cost cannot be the whole error.** At `3c43faad9d2` the
diagnostic was declared after seeing archive errors. No timing, search,
constant change or refreeze. `python3 tools/codex_graph2_dispatch.py
--check` removes the original dispatch terms from both predicted times,
retaining traffic and fixup. With nonlaunch services B, E and positive
dispatch counts b, e, `R(D)=(E+eD)/(B+bD)`. Its derivative has the sign
of `eB−bE`, so the **whole** range for nonnegative D is bounded by
`E/B` and `e/b`. A miss outside that range by more than the source floor
cannot be fixed even by choosing a separate dispatch constant for each
contrast. Being inside the bounds does **not** establish a common D.

* `tools/codex_graph2_dispatch.py:launch_counts,diagnostic` test one
  edge change: charge an additional dispatch for nonadaptive `_GSUAMB_`
  with g>1 but not `_GSUAMBSK_`, and for a static parallel reduction with
  a grid at least twice the tile count. S/Q has no incumbent conversion
  on **either** side. This is a scenario, not proof of actual launches:
  `inc_kernel` identifies the named algorithm; `reduction` in this archive
  is a planned static value (`tools/feature_enable.py:623-635`). SK4 here
  does not use that static parallel plan (`tools/feature_enable_p3.py:174-186`).
  Runtime movement to a different reduction, adaptive GSUA or extra
  helpers requires the actual launch snapshot (`T/src/ContractionSolution.cpp:6793-6859,8142-8169`),
  not a guess from g or the proposed grid. No external cost model used.
* `graph/codex-2/dispatch-summary.csv:2-11`: **13/61 and 20/89** outside
  even with source floor under the frozen path. Conditional counts at the
  fixed ID proxy improve the MBSK subgroup from .455195 to .016779 and
  .293603 to .011213 (7 and 9 contrasts), but worsen MB (.399293→.438783,
  .153043→.327722). The diagnostic pooled errors are .066346 and .025289;
  the number outside the full bounds actually **rises** to 16 and 21.
  Example `dispatch.csv:19`: −31.86% becomes +23.10% versus +33.58%
  measured, simply by removing the extra dispatch from the denominator.
  See `graph/edits/codex-graph-2-dispatch.json`. Correct the dependency,
  not just its price. Do **not** use this diagnostic for a headline score.

Independent R10 check (`5737cd78161:notes/codex-review-3.md:338-369`,
`tools/codex_review_dispatch2.py:interval,bound`) goes further: the
unrefuted D intervals need not have a common intersection. Even allowing
one D per architecture, at least 31/61 and 48/89 are outside jointly on
the frozen paths. `dispatch.csv:3,11` and `:72,63` are disjoint pairs.

### When no nonnegative calibration can fix the recovery sign [F, M]

**[F]** A projected zero is not necessarily an identity. Consider two
address states with the same issue floor and no extra layout work. Their
read intervals before the floor are `[1+c f, 1+c p+reload]`, for forced
and possible debt f, p and nonnegative c. If `f_on ≤ p_off` **and**
`f_off ≤ p_on`, they overlap for **every** c≥0, even after taking the
maximum with the same issue floor. The resulting ratio interval always
contains 1. This is a limitation of the graph's conservative projection,
not of the hardware. See `tools/codex_graph2.py:address_terms,address_price`,
`tools/codex_graph2_exposure.py:certificate` and
`graph/edits/codex-graph-2-overlap.json`.

**[M]** Of 110 removal and 14 column contrasts with this certificate
(excluding structural identities), 61 and 13 have observed magnitudes
above both 1 pp and the recorded source floor. Median absolute column
effect is 9.90% in that group (`graph/codex-2/exposure.csv:2-10`).
The certificate is about the **model**, not an assertion the source
floors are statistically equivalent. `identity` here means the model
finds no change, not an instruction-level trace proving equal time.

**[F→M]** At 3584×128×18944 both forced clamp-path terms are zero.
Meanwhile g=4 has no replay term and its issue floor is inactive.
The frozen split/clamp forecast ratio is therefore
`(1 + extra + c*debt)/(1 + c*base)`, bounded below by
`min(1 + extra, debt/base) = 1.103704` for both interleaved and coalesced
parts. Observed −33.58%, −33.00%, −32.79%: even perfect calibration of c
cannot match **the sign**. See `graph/codex-2/split-bounds.csv:2-4` and
`tools/codex_graph2_exposure.py:split_floor` (`--check`). The split and
address branches use different row-phase assumptions; independent bounds
lose the correlation of the two arms. Next graph edit should carry a
shared row/issue-phase constraint across the two arms before dividing.
Until then label this zero **unpriced**, not safe to deploy. The zero
still counts against the forecast score.
As reviewer R12 pointed out, this bound is on the **projected point**
(`tools/codex_graph2.py:Price.pct`), not every possible latency inside
the interval and not every physical alignment.

### Admission correction and peer protocol [F, P]

**R7 correction.** The identification work deliberately exercises the
**pinned transfer** of 10613 to disjoint shapes, not proof that a
heuristic selects it first there. The archive byte digests had protected
the published runs, but before hashing the reader accepted consistent
yet impossible records (`8f48d58db0e:tools/codex_review_service.py:exact_digest`;
reviewer round 7). `tools/codex_graph2_probe.py:exact_digest,read_local`
now independently encodes the analytical output in column-major binary16,
requires the nonzero count to be divisible by the replicated extent
on a passing axis, and excludes row zero itself from possible row
mismatches. The acquisition manifest retains its original hashes;
`tools/codex_graph2_identify.py:REPLAY_READERS` pins the stronger replay.
`tools/test_codex_graph2.py:Probes.test_freeze_chain,test_consistent_but_impossible_gate_pairs`
check the original Git blobs, strict publication order and coherent
mutations of both records. No changes to raw data, prices or scores.

**Freeze the comparison roster before inspecting peer forecasts.**
`python3 tools/codex_graph2_common.py --check` validates
`graph/codex-2/common-roster.csv` (SHA-256
`0fba287aab89eb15aab932b66d2f009048088b82d6daa4a77286ad0d18aa8147`).
This is a fixed intersection, not a claim of maximal overlap.

* Primary historical comparison: previous `graph/codex/v3-prices.csv`
  crosswalk, excluding the retired singleton. 330 indexed pairs: 232
  removal, 25 column, 12 remap and 61 stream. Also report the established
  333-row compatibility panel including three heuristics. Check source,
  arch, geometry, widths, pin, reference, action and actual path before
  joining (`tools/codex_graph2_common.py:verify_pair,roster`). Only use
  base `tools/graph_core.py:regime` to cross-check width metadata, not for
  any independent price.
* Separately, all 12 option-B split contrasts and their four associated
  clamps. Verify **both** original strict repeats, symbol configuration
  and scoped pin. The established source reductions differ: median of
  two percentages rounded to three decimals (`tools/graph_core_ingest.py:src_optb`)
  vs geometric mean of time ratios (`tools/codex_graph_evidence.py:mapping_trials`).
  Largest discrepancy .085 pp. `tools/codex_graph2_common.py:verify_split`
  reproduces both. Never match by choosing the closest outcome.
* Give every model the **same** canonical observation for each key;
  report local precision as sensitivity, not an alternative winner. Use
  the common error, ±1 pp, paired wins and equal-problem scores. Keep
  ordinary and gated estimates distinct. No comparison of disjoint pooled
  medians, no post-score intervention or selection among design variants.

### Matched comparison and concrete issues for graph-mag [M, H]

Forecast publications: local `ec576e6a2fc`, roster `dec10e63122`, peer
`5f3004ab67b` (scoreboard followed at `0debb36c51c`). `python3
tools/codex_graph2_compare.py --check` reads the peer as data, without
executing branch code. If a history rewrite retires that object,
`tools/codex_graph2_compare.py:peer_revision` requires one introduction
of the freeze in `origin/pt/graph-mag` (or merged `HEAD` without the
remote ref). Alternatively pass `--peer` and the full replacement
commit ID. In either case all content hashes must match. The
publication, forecast SHA `d0b00ace74e0b872…`, tool and input digests,
893 canonical IDs, labels, masks, references and both ID sets are
checked in `tools/codex_graph2_compare.py:peer_files,read_peer,verify_price,verify_design`.
All 108 peer ID cells (92 retained) clear our two weight shapes, but
two retained pins also use 10613 (`5f3004ab67b:data/graph_mag_id_cells_gfx1201.csv:pin`).
This is not kernel-disjoint. No raw peer timing or bitwise certification
is inferred here.

**Fairness.** Ours is one frozen vector across all families. Peer uses
the disjoint triple plus purged fold estimates of the other parameters;
its structure arm does not use measured base time, anchored may use it.
Peer gating cuts the camping term outside its identified band, abstaining
on near-zero remainder. Abstentions count as zero in pooled errors, not
as issued prices. See `5f3004ab67b:tools/graph_mag_eval.py:fit_pinned,gated,summary`
and `5f3004ab67b:tools/graph_core_eval.py:prepare,predict_row`. Use
`graph/codex-2/peer-rows.csv:peer_line` for exact physical lines of
`5f3004ab67b:graph/eval/graph-mag-predictions.csv`. No outcome-based
choice among arms. The ±1 pp and paired error counts use a common
observation, not incomparable source guards.

Median absolute log errors (`graph/codex-2/peer-scores.csv:2-8,37-85,107-120,163-169`):

| panel | n | zero | local ID | peer structure | peer anchored | peer gated structure |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| indexed | 330 | .020979 | .018941 | .019206 | .019206 | .017800 |
| indexed, one vote per problem | 84 | .036493 | .035663 | .032753 | .031109 | .032523 |
| historical incl. 3 heuristics | 333 | .020498 | .018897 | .018763 | .018763 | .017653 |
| removal | 232 | .015307 | .014345 | .014616 | .014616 | .013024 |
| column | 25 | .022501 | .022501 | .016778 | .016778 | .016778 |
| remap | 12 | .007979 | .008662 | .007886 | .007886 | .007841 |
| stream | 61 | .065630 | .084919 | .101112 | .077424 | .101112 |
| separate split | 12 | .357113 | .044944 | .252289 | .241754 | .252289 |

The tiny indexed median advantage over ungated structure reverses either
by problem or with the three legacy rows. Local is closer / tied / worse
on 140 / 46 / 144 indexed rows, ρ .496 vs .568, ±1 pp .385 vs .367
(.388 zero). The peer abstains on 124 indexed rows. On its 206 priced
rows local ties zero at .069073; peer gated structure .048074, gated
anchored .046592. **Priced does not mean memory-only or nonzero.** Among
those 206 there are 177 memory, 16 compute and 13 transition rows; 66
gated-structure and 94 local estimates are zero (`peer-rows.csv:band,peer_abstain`,
`tools/test_codex_graph2.py:Graph.test_common_support`). The split advantage
survives the alternative geometric reduction: .044952 vs .252663 peer
structure. No global winner claim.

Reviewer R16 independently matched all 349 joins and 168 summaries
(`7aa00d40333:notes/codex-review-3.md:568-619`). In particular, even the
stream **prior**'s apparent row win (.060085 vs .065630) reverses by
problem (.129196 vs .058337; ID .165437; `peer-scores.csv:65-71`). R17's
catalogue warning concerns a different calculation. These comparisons
use each measured action, **not** a representative of a pattern:
`tools/codex_graph2_common.py:verify_pair,verify_split` require the exact
queue grid, parts, denominator and split route including coalescing.
For example, `peer-rows.csv:335-338` prices g4 and g8 separately vs on;
`tools/codex_graph2_score.py:split_record` recomputes recovery vs the
matching clamp in the **same** study.

**[M] Exact recovery, post-score check declared at `c13154f902b`.**
The split win vs on **reverses** when the question is whether to change
the clamped kernel. `python3 tools/codex_graph2_common.py --check` binds
the 12 measured actions and four triggers in
`graph/patterns/graph-core-uso1-split.json:measured_recovery` to the
locked roster. It checks both reductions and divides the two prices
from the **same** frozen local vector. All 12 identified ratios are too
high; all six g4 actions are predicted slower than their clamps despite
being faster. Source: `graph/codex-2/recovery.csv:2-13`,
`tools/codex_graph2_common.py:recoveries,recovery_errors`;
`graph/edits/codex-graph-2-transfer.json:recovery_pattern`.

| Split vs clamp, 12 actions / 2 problems | zero | prior | ID |
| --- | ---: | ---: | ---: |
| Canonical ratio of rounded vs-on deltas | .309949 | .372202 | .347590 |
| Within-repeat ratios, geometric mean | .309894 | .372008 | .347647 |

Why: the signed log error of a recovery is the split error **minus**
the clamp error. For `m45cc72fc5c`, +77.37% vs +78.07% looks accurate,
but the denominator `m9ddf8970ff` was predicted unchanged vs +65.09%
observed. Hence +77.37% vs only +7.86% for recovery (`peer-rows.csv:336,338`,
`recovery.csv:6`). Do not divide the peer's published `option_b` and
`su_removal` prices as if they shared a vector: the purge and fit differ
by family (`5f3004ab67b:tools/graph_mag_eval.py:cmd_run,fit_pinned`).
Reviewer R18's separate catalogue calculation used full calibration,
not those folds (`668bdbedddb:notes/codex-review-3.md:Round 18`).
No new fit, price selection or hardware measurement.

**Issues to graph-mag (by canonical ID).**

1. **Account for interleaved stride separately from start spread.**
   `m45cc72fc5c`: g=8, +18.60% peer structure / +21.70% anchored vs
   +78.07% observed; local +77.37%. `m6cb411ebbe`: +34.13% peer
   structure vs +111.67% observed; local +83.93%. Local is closer on
   10/12 vs either ungated arm, but has only two distinct problems.
   Attach `cx2.stride → cx2.spill` after the phase calculation
   (`5f3004ab67b:tools/graph_core.py:split_starts_k,split_phases`),
   test the 512-byte boundary and coalescing exception, and do not use
   a projected-zero clamp to claim recovery. `peer-rows.csv:323-338`.
2. **Do not scale serial conversion time by an iteration-count ratio.**
   `m46b2966ba5`: T=1, I=64, g=65, G=8. Proposed base path one step,
   SK eight plus fixup. Both peer arms +766.67%, local −34.80%, observed
   +4.21% with a **36.63 pp guard** (weak direction, large magnitude
   discrepancy). Verify actual nonempty splits and isolate conversion
   before applying the path ratio. `mff6e741a69`: peer +101.56%, local
   −31.86%, measured +33.58%; the separate MBSK diagnostic gives +23.10%.
   See `graph/measurements.csv:448,455`, `peer-rows.csv:55,59`,
   `dispatch.csv:15,19`, `5f3004ab67b:tools/graph_core.py:1849-1854,1880-1924`.
3. **Test competing lane and fabric floors for g=1 only, not a universal
   replacement.** On 40 such stream rows .039904 local vs .054914 peer
   structure and .054062 zero; on 21 g>1 rows local .455195, peer
   structure .309973, anchored .155293, zero .097127. S/Q has only
   four rows; the peer zero medians here beat our drain point estimate
   (`peer-scores.csv:107-120,142-148`). No stealing enable.
   **R21 counterexample:** `m29b8705b87`, g=1, T=123, G=246: +32.46%
   observed, 1.01 pp guard. Peer anchored −49.33%, local +0.82%.
   Even the maximum for any nonnegative common dispatch is +0.93% here;
   the reviewer's separate upper bound over the peer's signed service
   box is −15.01%. Both miss. Conversely at g=65 (`m46b2966ba5`) the
   peer box has minimum +85.62%, but our much wider dispatch interval
   does **not** exclude the observation. Do not conflate the two bounds
   or promote g=1 as a guard. See `graph/measurements.csv:436,448`,
   `peer-rows.csv:47,55`, `dispatch.csv:7,15` and
   `0bdab87a2c7:notes/codex-review-3.md:Round 21`.
4. **Counterexamples to our approach.** On the 118 common indexed
   memory-band removal rows, peer .041760 vs local .070379. On
   `mecd4101804` both substantially miss +114.82% (local +1.71%, peer
   +16.33%). `m1d241414f8` column −22.11%: peer −13.90% vs local
   −5.81%. Do not replace peer camping globally with the signed
   projection. `peer-scores.csv:93-99`, `peer-rows.csv:119,210`.

Proposals: `graph/edits/codex-graph-2-transfer.json`, `-split.json`,
`-overlap.json`, `-dispatch.json`; tests in `tools/test_codex_graph2.py`.
These are graph-research changes, **not** a product fix or tuned patch
series. No third-party PR, tracker post, kernel replacement or retune.
