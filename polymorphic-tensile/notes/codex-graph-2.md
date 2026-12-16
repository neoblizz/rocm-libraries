# Pricing an incumbent edit from exposed work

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
