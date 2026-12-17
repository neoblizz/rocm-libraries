# Can sparse workgroups draw more bandwidth per CU?

Paths below are relative to `polymorphic-tensile/`, except `projects/`
and `shared/`. Base `6cec8bbf141`; T = `tools/underfill/`, G =
`graph/underfill/`. No change to a product kernel or selector.

## F0. Scope request, CPU only

**Request for steering:** reserve MI300X FP16 **NN** plain Equality and
local gfx1201 BF16 **TT** GridBased. No launch requested yet. Use C2's
USO1 GSU1 on an incumbent authenticated at its shipped source key; vary
the problem, not the algorithm. On a passing probe only, compare the
same incumbent to its assigned GSU2/4 edit, not to a new selection. This
is a transfer experiment, not the library's pick at the new sizes.
**Assumption:** C11 F/R/W transfer from BF16 TN/NN to FP16 NN (same
element widths and dense FP32 workspace, different type) and from TN
to TT locally. Do not refit them. Separate architectures and conclusions.

**Verified starting point.** `notes/claude-steer-6.md:T16.3–5`,
`notes/codex-splitcost.md:C21` and review-8 R1 #2: the old 1.380 and
1.308 quotients imply an expensive unsplit base *relative* to the split,
not an identified absolute error in either arm. Review-8 R3 #5: distinguish
resident slots from CUs. In `371a329f7b6:shared/origami/src/origami/`,
`gemm_extensions.cpp:schedule` sets active CUs separately from
`resident_workers`; `gemm.cpp:memory_latency_impl` scales both L2 load
and bandwidth by active CUs. Extra per-CU service is a hypothesis. Check
actual roof activity and sensitivity before timing. A flat curve cannot
identify a cap. No improvement out of fold means stop, not a second fit.

**Build.** `bash tools/underfill/device.sh "$HOME/pt-data/codex-underfill/device" "$HOME/pt-data/codex-splitcost/build-gfx942"`
uses the C1 generator, unchanged hipBLASLt tree (`git diff d611b122582
6cec8bbf141 -- projects/hipblaslt`), a single unmodified NN logic file
and no device. Reuse C3 host libraries and the complete local release.
No assembly change to A/B: check actual ELF text, mapping and invocation
instead. Harness database unset; pattern check skipped. Admission must
check the full historical union, including refusals, aliases and source
as well as run keys (review-8 R1–2 #1), and ledger 7 at `22a3ab2d44c`.

## F1. Reserve the cohorts before pricing [CPU, no launches]

**Coordination request (review-8 R4):** please exclude G/CANDIDATES-*.json
and the corresponding G/plan.json:panels.*.kernels.*.aliases from D2.
No grant requested until the model, forecast and protocol are registered.
T1/T2 accepted. `PYTHONPATH=tools python3 -B -m underfill.register`
replays F0's actual images, ledger and selection. G/plan.json SHA-256
`9183cf421ba7941ab1e7960c03a615d7584e41a7505e138f882aa97ddd0f4793`.

**Verified.** `T/inventory.py:release,exclusions,exposed` uses
`tools/usotail/registry.py:object_table` to join every key through the
serialized pick and UID inverse to the actual symbol, ABI and ELF text.
Zero StaggerU normalizes mapping to zero (49 NN records; `projects/hipblaslt/tensilelite/tensilelite/SolutionStructs/Solution.py:5534–5536`).
C2 compatibility filter: `tools/splitcost/inventory.py:compatible`.
Reject either ledger tier (no reservations), including any alias, local
index and typed macro, and the mapping-qualified historical indices from
review-8 `fc76670b8be:tools/codex_review_exposure8.py --keys`. Ledger 7
is a **superset** of that audit, e.g. 413 vs 288 bodies due to the new
soft tier. The `admit` calls in `T/register.py` screen both anchor and
run tuples; the info hits are untyped tiles only. Recheck complete peer
rosters when published. Not evidence about any unpublished runs.

| G/inventory.json + G/plan.json | logic keys | records / texts | fresh texts | probe / panel UIDs | admit tuples | hard / soft / info |
|---|---:|---:|---:|---:|---:|---:|
| gfx942 NN FP16 | 110 | 87 / 76 | 18 | 6 / 12 | 138 | 0 / 0 / 62 |
| gfx1201 TT BF16 | 7,000 | 369 / 330 | 38 | 6 / 6 | 114 | 0 / 0 / 23 |

**Design.** `T/register.py:PROBES,GRIDS,series,panel,activity`. Fixed
probe indices span multiple shapes with S=C (304 or 64), avoiding any
multiple-step reference artifact. Two long K series per body, starting
at 8192 and 12288; advance the **whole series** by 256 on a problem
collision. Seven levels, last T=S=C. No probe split. Disjoint evaluation
by body, typed macro, alias, index, symbol, UID, source and run key.
One representative per remaining main text (local: per macro), ordered
by hash. `tools/splitcost/register.py:transfer` assigns one edit per
shape in C2's long4, bridge2, near2 regimes. Preserve the whole panel
regardless of price, publish refusals, never replace. `rows[].activity`
lists before, then after: slots using units × occupancy vs active CUs,
and the separate multi-step-within-residency flag (`gemm_extensions.cpp:trace_panels,schedule`).
Report the flagged stratum separately. Even a successful panel does not
establish a general law for all active-CU edits (review-8 R4 #9).

## F2. Register the L2 hypothesis, forecasts and stop rule [CPU only]

**Request `APPROVED probe <F2 full SHA>` and `APPROVED panel <F2 full SHA>`,
each followed by `issued <UTC>`, for untimed gates only**, local first,
then bare GPU 0. Bind the launcher separately before dispatch; no timing
or counters until a further `acquisition` grant. No panel timing unless
that arch passes the stop, with `constants` and `freeze` grants in order.

**Verified model.** Paths in this paragraph at `371a329f7b6`, relative
to `shared/origami/`. `src/origami/gemm_extensions.cpp:schedule,trace_panels,estimate_with_mechanisms`
sets active A=min(grid,C), rounds=ceil(grid/C) here and prices the
memory model with `detail::price_tile`. In `src/origami/gemm.cpp:2087–2136`
active scales both the L2 load and the L2 denominator P·A/C, P =
`mem1_perf_ratio`. MALL and DRAM instead share an occupancy factor
`min(1,.015 A)` on gfx942 and `min(1,.17 A)` on gfx1201
(`compute_mem_bw_from_occupancy`; `include/origami/hardware.hpp:355,361`).
The diagnostic records memory-roof cycles **per K iteration** and slack
from the largest memory term, not a claim that the entire tile is
memory bound. `G/roofs.json:rows,support`, before any device exposure:

| arch | probe memory roof L2 / MALL / DRAM | sensitive / underfull | shapes¹ / bodies | panel arms L2 / MALL / DRAM | panel pairs with C < grid ≤ S |
|---|---:|---:|---:|---:|---:|
| gfx942 | 82 / 2 / 0 | 72 / 72 | 3 / 6 | 67 / 5 / 0 | 17 / 36 |
| gfx1201 | 84 / 0 / 0 | 72 / 72 | 4 / 6 | 36 / 0 / 0 | 10 / 18 |

¹ Distinct MT0 × MT1. No probe hits the separate rounds/occupancy
discrepancy. Panel counts flag **either** arm; retain them in the test
and report that stratum separately. No pricing refusal. Maximal service
changes every underfilled probe price by >1e−10 relative and no reference.
**Choose L2 only**, because it binds on every underfilled probe; no
change to MALL or DRAM, store service, split charge, traffic or schedule.

**Hypothesis, not an identity.** On `perf:GRID_FILL->TIME`, increase
available per-CU service while retaining the active-byte numerator:
`bw(A) = min(P,A b_cu)`. One b_cu in bytes/engine cycle/CU per arch,
domain [P/C,P]. Lower endpoints 26.6291 (gfx942), 30.1978 (gfx1201).
`T/roof.cpp:Roof::price` changes the effective denominator in a copy
only for the native tile call; add rounds × tile difference. No knob
search, no NN. `T/model.py:cost` transfers the arithmetic of
`tools/splitcost/service.hpp:estimate_with_split_cost` explicitly **outside**
that function's calibrated type/layout guards (F0 assumption); use its
own native post, once. `T/model.py:endpoint,diagnostic` checks isolated
stock `e10dc962140`, disabled ext and the pinned ext stock, grid/partial
traffic, and byte-identical cycles and diagnostic objects with cap absent
or set to stock share vs the independent unwrapped path, all **276**
endpoints. No enabled panel forecasts. Reproduce twice from this tree
with separate `tools/graph_origami/build.sh` stock and ext builds:

```sh
root=$HOME/pt-data/codex-underfill
PYTHONPATH=tools:$root/ext/py python3 -B -m underfill.model
PYTHONPATH=tools python3 -B -m underfill.design
```

`graph/edits/codex-underfill-probe-freeze.json` freezes the control
predictions (level relative to reference), plus the peak-service bound,
not a fitted value. No fitting or panel test on these outcomes yet.

### Measurement and analysis lock

* Authenticate the F1 source pick and supported transferred algorithm;
  verify every dispatch, including GSU, grid, pointers, strides and helper,
  on **both** gates and timing. USO1 on all. Before timing: exact product
  and repeated-row and repeated-column bitwise checks with two poisons
  per arm. No claim of bitwise equality *across* reduction orders. Lock,
  pre/post idle, attested device, detached remote transport, independent
  workstation and compute brackets per attempt. Only prelaunch busy
  can defer. Publish any refusal, no retime, no replacement. Unexpected
  failure stops for review. No clock or power changes. No trimming.
* Probe: **one body and K per batch**, all seven levels, seven blocks,
  cyclic order shifted by block then its mirror. Fixed buffers; 4 warm,
  24 hot HIP-event-dispatched GEMMs per slot. Average mirror slots per
  level within block. `obs_l/obs_ref` = median of the seven **within-block**
  ratios. Per non-reference point `q = (pred_l/pred_ref)/(obs_l/obs_ref)`.
  The common clock scale cancels, not within-block clock drift. Only
  complete series with six sensitive levels; require ≥4 distinct bodies
  across ≥2 distinct MT0 × MT1 per arch or **not identifiable**. Omit an
  entire incomplete series, not just the missing point.
* Solve for service by inverting the monotone level price at q=1, clipped
  to reachable prices. Use 60 bisections, smallest matching b on a flat
  ceiling (relative tolerance 1e−12); report both clipped tails, especially
  requests **below** fair share as lower boundaries. One arch estimate =
  median inverse over all training points. Leave **all** data for one
  body out, including both K series, then predict that body. Pool held-out
  points exactly once. **Stop** on that arch unless capped median |log q|
  is strictly smaller than uncapped. Also stop on a final stock boundary.
  Only after passing, freeze the same estimator using all probe bodies.
  No refit, price lookup, rescue by strata, or use of cycle labels to fit.
* Item 2: MI300X only, additional same-stream counter dispatch directly
  after the first timed slot of each level/arm **in each block**, outside
  the event window. `graph/origami/demand/counters.txt:89`,
  `tools/usotail/reader.cpp:initialize,main` and ROCprofiler-SDK
  `dispatch_counting_service.h:rocprofiler_dispatch_counting_service_data_t`:
  collect GRBM_GUI_ACTIVE on eight XCDs with start/end ns, per dispatch.
  Take the maximum over XCDs (as `tools/origami_ext/acquire.py:definitions`),
  then sum split main and actual post, not host gaps. Check dispatch
  cycles/ns and arm cycles/(1000 × paired event µs). Plausibility gate:
  each **median over blocks**, separately for each dispatch position and
  each arm, in [0.5,1.10] × reported engine GHz. Report raw range too.
  Require positive durations and complete counters. Mismatch invalidates
  cycle attribution on the affected case; do not infer a clock from a
  reference profile. Give median predicted/observed busy cycles and
  absolute error with UID-cluster CIs. Busy service excludes dispatch gaps
  that the event and C11 can include. If not validated, say **not
  identified**. If stopped before panel, only probe bases, **no split arm
  identification**. Local is descriptive, event quotients only, no counters.
* Panel only if eligible: C2 long4/bridge2/near2, one fixed assignment
  per problem, eight ABBA/BAAB blocks with 4 warm and 48 hot per slot.
  `tools/splitx/score.py:paired` for change, SD, mirror floor; C17 units
  (signed log bias, absolute log loss, signed-change and absolute-size
  errors separately). Compare stock, ext+cost, ext+cost+cap and zero on
  all complete, commonly priced transfers. Primary gfx942: median absolute
  log latency-ratio error within UID, then median across UIDs, **subtract
  after aggregation**. Paired 95% percentile intervals, 10,000 draws over
  sorted UIDs with replacement, NumPy default RNG seed 7107, preserving
  all rows for each draw. H1 cap−zero upper endpoint <0; only then H2
  cap−uncapped upper endpoint <0. Both needed to endorse the cap, only
  in this regime. Other cuts descriptive. No automatic product action.

## F2a. Launcher binding and relaunch [CPU]

Steering T3–8 and the relaunch override F2: **no MI300X fit or cap
test**. The primary study is separate arm identification. Local only:
test a service-or-clock proxy. Registration F3 must precede timing.
In F2 “binds” means largest **memory** term, not largest term overall.
Review-8 R6 #13, R12 #23 and R18 #31: hold out bodies, not macros;
do not generalize this FP16 probe's sensitivity to all MI300X kernels.

`PYTHONPATH=tools python3 -B -m underfill.prepare runtime` replays
G/screen.json and G/runtime.json. Ledger 7 revision 2, tool 2.1
(`7f277940cdb`): 0 hard, 0 soft on both F1 exports and no shared or
index-only keys across those and both detaxis exports at `6a0f98dc10a`.
Chanphase stopped before GEMMs (`fa6fd7232fd:notes/codex-chanphase.md:P13`).
The host library does not define the index namespace (review-8 R7 #15):
G/screen.json carries each device crosswalk separately. No pool changes.

`T/build.sh`, `T/driver.patch` and `T/batch.cpp:main` build on
`tools/splitx/probe.cpp:Arm,Packet`. Same code objects, no assembly edit:
verify changed problem and launch packets instead. `T/prepare.py:prepare`
requires the two-line dated grant for each stage and a published code pin;
`T/collect.py:run,acquire` gates each batch with `orchestration/gpu-lock.sh`,
`tools/splitx/collect.py:idle,lock_guard,bracket`, exact images and linked
libraries, and records raw transcripts without scoring. Bare GPU 0 only,
one visible device, PCI attested; `T/remote.sh` detaches every transport.
No local profiling. The F2 probe and panel grants cover **gates only**.
