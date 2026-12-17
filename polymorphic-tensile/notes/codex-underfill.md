# Can sparse workgroups draw more bandwidth per CU?

Paths below are relative to `polymorphic-tensile/`, except `projects/`
and `shared/`. Base `6cec8bbf141`; T = `tools/underfill/`, G =
`graph/underfill/`. No change to a product kernel or selector.

## Verdict — graph-predict-7 items 1 and 2

**Leave the underfill price unassigned.** No cap weight passed a
transfer test. Zero here is the no-change comparator, not the assigned
price. No retuning, kernel substitution, product patch or new recovery
rule. The requests below are a chronological record, not open work.

| Question | Result | Evidence |
|---|---|---|
| Can F1 identify an L2-only cap on MI300X? | No. Maximum absolute log movement .00265 on probe levels and .00613 on panel pairs, below .02. No fit, H1 or H2. | F3, `fb82822d48b:G/bounds.json` |
| Did the local probe pass? | Narrowly. The fitted service-or-clock proxy moves no pair by even .01. No local panel timing. | F5 `eb0c7ef2f1e`, F8 `638eb8a5152` |
| Which MI300X arm has the larger absolute error with ext+cost? | Full busy contrast not identified. Event-time contrast unresolved overall; larger on the base for bridge2. No clock attribution. | F6–7, `03adceb4c42:G/gfx942-score.json` |
| Does ext+cost price the MI300X split better than zero? | No gain established on these 12 transfer UIDs: loss difference +.1427 [−.0259, .2475], descriptive. | F7, `graph/edits/codex-underfill-arms.json` |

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

## F3. Amendment and acquisition request [no timing or counters]

**Request one `APPROVED acquisition <full F3 SHA>` followed by
`issued <UTC>` for exactly the three G/*-request.json files.** Local
gfx1201 **probe only**, 12 batches, events only. MI300X **item 2 only**,
bare GPU 0: 12 unsplit probe batches and 36 split pairs, one run each
including the interleaved busy dispatches below. These are descriptive
forecasts, not the item 1 cap test. No other lane, tuning, new probe,
clock adjustment or retime. A local panel still needs a pass plus separate
`constants` and `freeze` grants. Steering T3–8 and relaunch accepted.

### Untimed gates [measured]

`T/audit.py:seal` publishes before `decode`; permit `4c259289934` binds
the driver at `85d65394f14`, design `ba0e51b3f13`, and grants dated
2026-12-17 14:38:54 UTC. G/{probe,panel}-gate-{arch}-{raw,summary}.json:

| GPU | Probe raw pin / levels | Panel raw pin / pairs | Refused |
|---|---|---|---:|
| local gfx1201 | `f655102b883` / 84 | `797651a72e6` / 18 | 0 |
| MI300X | `9ab6e43c5e3` / 84 | `37a5738d57e` / 36 | 0 |

All 276 **arms** passed exact product and both repeated-axis gates, two
poisons each (`T/trace.py:verify,verify_gate`, raw `attempts[].end.stdout`).
USO1 on; not comparing arbitrary outputs across GSU. HIP runtime/driver
70226015/70226015 on both. The 30 local invocations emitted precisely
`tools/splitx/protocol.py:WARNING`, none on MI300X. First staging failed
at `git archive` on a relative path before remote execution. Retried
staging only from repo root; `T/remote.sh:stage` now uses `git -C ..`.
The unmodified launcher verified every linked image and UID at execution.

### Item 1: primary stop and local test [CPU]

**Not identifiable with F1 on MI300X.** Require a peak-service change
of at least 0.02 in the absolute log level/reference ratio. On this
FP16 NN probe, compute exceeds L2 per iteration in every underfilled
case. No level or pair clears the floor. No primary b_cu estimate, H1
or incremental H2 test. No primary measurement *for this fit*. This
does not rule out leverage on other tiles: review-8 R12 #23 found
individual phase-6 bodies with larger ranges, retrospectively.

`T/freeze.py:bounds,pair_bound`, G/bounds.json:arches.*.{levels,pairs,summary}
report cycles at both ends for each arm. For fair/fastest cycles U/L
and after/before 1/0, `[L1/U0,U1/L0]` is an outer interval allowing
independent service. Also bound the maximum **with one shared b** by
bisecting service intervals, applying the same monotone enclosure locally
until the best attained movement and upper bound differ by ≤1e−6 log
units. This is a CPU bound on the F2 model, not tuning or a forecast.

| Arch | L2 > compute / 72 | Probe range in abs log | ≥.02 | Panel max outer / common | Common ≥.02 |
|---|---:|---|---:|---|---:|
| gfx942 | 0 | .000099–.002648 | 0 | .006129 / .006129 | 0/36 |
| gfx1201 | 60 | .04489–.58061 | 72 | .149846 / .087577 | 6/18 |

Neither outer interval set allows a sign change. Keep all assigned
rows, including the co-resident multi-step stratum. If we reach the
descriptive local panel, only magnitude can improve. Screen remains
G/screen.json (ledger 7 v2, tool `7f277940cdb`), no new assignment.

**Local estimator and stop.** F2 except for the 0.02 floor and these
boundary guards. `T/cap.py:inverse,fit` clips slower-than-fair requests
to [share,share], reachable requests to the smallest matching service
(including exact plateau), and faster-than-plateau requests to
[first plateau service, peak]. Use 60 bisections, relative tolerance
1e−12. The pair of medians of lower and upper limits is a **censoring
diagnostic**, not a confidence interval. Use the lower median for F2's
point estimate and each body-held-out fold, never a macro-held-out
claim. Stop on insufficient F2 support, failure to strictly shrink
the held-out median absolute log quotient, **or either endpoint in the
full diagnostic interval**. Do not fit or freeze a rescue after stop.
Even success measures *service-or-clock*; local events cannot separate them.

**Synthetic only.** `T/test_cap.py` (6 tests) and G/bounds.json:synthetic_only
replay R15 #29: all 72 local levels at 90% of fastest, references
unchanged. Held-out loss .318267 → .105394, but median inverse limits
[181.187,1932.660] include peak: **stop**. No evaluation labels used.

### Item 2: an independent identification study [locked before timing]

`graph/edits/codex-underfill-arms-freeze.json:rows` freezes stock and
ext+cost **cycles**, reference µs (2100 cycles/µs, not a clock reading)
and signed changes for every primary arm: 84 probe levels including 12
references, 36 pairs. For a probe `after` is the level, `before` the
full reference; no split. F2 freeze remains the local prior. F2 block
orders, repetitions, postflight and CI seed apply. Use `T/busy.hpp:capture`
and `T/batch.cpp:measure` only on MI300X. In each block pair the extra
counter dispatch with the preceding **first** event slot. Sum maxima
of GRBM_GUI_ACTIVE over eight XCDs (B, cycles), and sum corresponding
SDK end−start times (C, ns) over the actual dispatches. One dispatch
on the direct arm, two on the split arm. E = preceding event average in ns.
Report B/C, C/E and B/E per case (block medians and ranges) and B/C
per dispatch position. Check medians of B/C per position and B/E per
arm against [0.5,1.10] × HIP reported GHz. **Not identified** on the
affected arm if the check fails; preserve evidence and timings, no
replacement. Require full paired support for a paired cycle contrast.

`B/E = (B/C) × (C/E)` **per block**. B/C includes duty; C/E includes
counter replay, scope and gaps. These are effective rates, not measured
frequency. Use median B over blocks for observed busy cycles, median of
within-block mirror means for event time. Report predicted/observed
and absolute relative errors separately, by arm, probe level and
panel stratum; use paired differences of arm absolute errors (base
minus split). F2 UID-cluster percentile intervals, median within UID
then across UIDs. A larger error is supported only when the interval
excludes zero; otherwise direction unresolved. Missing support means no
claim for the whole stratum. No causal clock attribution: C11's F is
already in the split price and includes submission effects
(`tools/splitcost/fit.py:coefficients`; R18 #32). Do not add a second
launch or helper charge. Score stock, ext+cost and zero on panel events
as a descriptive replication, **not** a cap test or a new fit.

Replay from `polymorphic-tensile/`, with both F2 builds:

```sh
root=$HOME/pt-data/codex-underfill
export PYTHONPATH=tools:$root/ext/py
python3 -B -m underfill.freeze
python3 -B -m pytest -q tools/underfill/test_cap.py
python3 -B -m underfill.registration
python3 -B -m underfill.audit decode panel-gate gfx1201
```

## F3a. Scorer replay [synthetic, before acquisition]

F3 pin `fb82822d48b6891a309772a83accf9f5cc748b2d` remains the requested
acquisition pin. `python3 -B -m pytest -q tools/underfill` with the F3
environment: 20 tests. No change to F3 inputs or predictions. The new
tests reject duplicate keys, misplaced approvals, wrong indices and
UIDs, reordered or partial repeats, contradictory gate counts and
incomplete or impossible counter records. `T/test_score.py` exercises
the complete F3 synthetic primary frame, the censoring of implausible
cycle comparisons, block pairing and an independent bootstrap contrast.
`T/observations.py:evidence` uses published raw and summary commits, not
private files; `T/arms.py:arm` and `T/statistics.py:endpoint_summary`
keep invalid rates as diagnostics but omit their busy attribution.
`T/statistics.py:accuracy` subtracts comparator losses after aggregation;
one floor for direction, two floors for resolved size, retaining all
cases for the descriptive median loss.

## F3b. T9 contact correction [before timing]

T9 granted F3 acquisition at 16:15:28 UTC, published in `aefc741301b`.
R20 #29,34 independently reproduced F3 and the four raw gate summaries.
Steering identified one more set-valued inverse: an exact match at the
fastest price. **Amend F3 before acquisition:** `T/cap.py:inverse` now
uses [first plateau service, peak] for exact contact too. Keep `at-plateau`
distinct from `above-plateau` using F3's 1e−12 tolerance. Both all-contact
and all-faster tests must stop (`T/test_cap.py:test_unreachable_saturation_must_stop`).
No change to launcher, forecast, domains, split assignment or requests.
The fit will report the contact count and compare F3 with F3b on the same
published observations. If no contact, identical output is required.

## F4. Local probe receipts [measured; before fitting]

`1831aa94710:G/probe-gfx1201-raw.json:attempts` covers 16:17:08.336141
to 16:21:54.081705 UTC on December 17. T9 permit `aefc741301b`, F3
forecast, local gfx1201 HIP runtime/driver 70226015/70226015, clocks
unlocked. `PYTHONPATH=tools python3 -B -m underfill.collect probe local
--permit-sha <SHA256 of G/probe-gfx1201-permit.json> --limit N` (N ≤ 4),
one `orchestration/gpu-lock.sh` per series. WSL reported no initialized
driver to `rocm-smi --showuse`; `tools/splitx/collect.py:idle` therefore
checked device users and workloads. No counters.

**10/12 accepted.** `G/probe-gfx1201-summary.json:passed,refused`.
One prelaunch deferral (`3ea420c9748440dd`), later launched once. Two
postflight failures (`5d8a02b5ac9f4268`, `9709a1cf08b633ff`), cause
unknown: keep the raw launches but **exclude all seven levels** of each,
including its reference. No replacements or reruns. Only the known
`tools/splitx/protocol.py:WARNING` on accepted launches. F3 and F3b
`T/audit.py:decode` both reproduced `37ef2cfd3c45…` from the published
raw. The decoder, protocol and trace files are identical at those pins.

## F5. Local stop check and constants request [probe only]

**Request `APPROVED constants <full F5 SHA>` with `issued <UTC>`**
to freeze the local descriptive panel, not to time it. No panel outcome
entered this calculation. `PYTHONPATH=tools:$root/ext/py python3 -B -m
underfill.fit` reproduces `G/constants.json` (`9709eb56d193…`) and
`graph/edits/codex-underfill-local.json` (`fc8f44d6a220…`) from F4.

**Pass, narrowly.** From 10 complete series, 60 underfilled levels,
six bodies and four tile shapes, the registered pooled median |log q|
fell from .032175 to .029605 holding each body out. The all-probe
median inverse limits both equal 30.966150 bytes/cycle/CU, strictly
inside [30.197811, 1932.659933]. This is a **service-or-clock proxy**,
2.54% above fair share, not a measurement of L2 bandwidth. Of the 60
targets, 24 asked for less than fair share, 31 were interior, five
were faster than the plateau and **zero** touched it. F3 `fb82822d48b`
and F3b `08c2b88392c` produce identical fit SHA-256 `3c6d5bc6031d…`
(`G/constants.json:contact_replay`, `T/fit.py:replay`). No endpoint stop.

**Heterogeneity, not a new stop rule.** Medians of |log q| within
each held-out body, from `G/constants.json:rows,folds`. Only three
of six improved. Two bodies have a single surviving K series. Even
after the edit one body has a median absolute log error above 1.

| Body prefix | Held out / trained | Fold service | Uncapped | Held out |
|---|---:|---:|---:|---:|
| 1f2f205c | 12 / 48 | 31.126 | .10136 | .11295 |
| 976bd07a | 12 / 48 | 31.075 | .02011 | .02829 |
| b9e26431 | 6 / 54 | 30.890 | .02906 | .02506 |
| d57af04d | 12 / 48 | 30.578 | .01037 | .00560 |
| f2911bea | 12 / 48 | 31.075 | .09194 | .10668 |
| fa273491 | 6 / 54 | 30.890 | 1.18284 | 1.17230 |

The probe is not the held-out transfer test. Do not assign this price
to MI300X or install a graph weight. Only the F1 local BF16 TT pairs
are eligible for a forecast, then a separate freeze grant.

### T10 support and overlap check

T10 arrived at 16:24 UTC, **after** F4 decode and F5 publication.
Counting only `warning` or `complete` attempt IDs in the sealed F4 raw
and joining to `G/plan.json` by `series` (no event payloads) gives the
same **10 series, six bodies, four (MT0, MT1) shapes**. F2 support
was enforced in `T/cap.py:fit` before inversion. No change to eligibility.

No attempt overlaps steering's reported 16:22:01–11 test window: even
the last local closing bracket was 16:21:54.081705. The failed postflights
ended at 16:17:39.941713 and 16:20:39.784322, the one busy preflight at
16:18:03.284928. **Possible confound on the second refusal:** this
session's CPU pytest run overlapped it and loads HIP-linked Origami
(`T/test_cap.py:probes`, `T/model.py:native`). There is no attribution
of the device opener in the receipts. No times from either refusal enter
the fit. Serialize HIP-linked CPU replays with the GPU lock as well.

Review-8 R21 #35–38 (`4aa2e322381`) independently reproduced the
forecasts, permits and F4/F6 decodes. Its CPU replay **may** have
overlapped the deferred 16:18:03 preflight; there was no launch then.
It found no evidence of overlap with accepted timings. The F2a screen
first appears at `85d65394f14`; F1 inputs are unchanged.

## F6. MI300X item 2 receipts [measured; before scoring]

`T/remote.sh` detached `run` batches (probe 1+6+5, panel 1+8+8+8+8+3),
then `pull` per stage. One visible, bus-checked MI300X, GPU 0. HIP
runtime/driver 70226015/70226015, 304 workers. F3 forecast, T9 permit
`aefc741301b`, same driver and gate inputs. No deferrals, repeats,
refusals or substitutions. `T/audit.py:seal,decode`, `T/trace.py:verify_time`:

| G/*-gfx942-raw.json pin | Cases | Event slots | Counter dispatches | Workstation UTC | Node UTC |
|---|---:|---:|---:|---|---|
| probe `2b9f0f108db` | 12 × 7 levels | 1176 | 588 | 16:17:14.225–16:19:11.499 | 16:16:21.545–16:18:18.492 |
| panel `c40e184692a` | 36 pairs | 1152 | 864 | 16:19:18.848–16:22:56.418 | 16:18:25.996–16:22:03.624 |

Outer brackets on December 17, rounded to milliseconds. Use **workstation**
clock for authorization; never compare the other clock to a permit time.
All idle samples read 132/900 MHz (SCLK/MCLK); neither these nor HIP's
2100 MHz property are clock measurements during a GEMM. Successful
packet validation does not imply the F3 rate plausibility tests pass.

## F7. MI300X item 2 verdict [measured, descriptive]

**The model overprices unsplit busy service. Which arm has the larger
absolute error over the full panel? Not identified for cycles, unresolved
for event time.** Ext+cost predicted 1.752 times measured busy cycles
on the base, but the base and split **event-time** errors are not
separated overall. Of 36 splits, 11 failed the counter plausibility
gate. Do not extrapolate from the remaining 25. On event times, the
combined split price does **not** establish a gain over zero. No H1/H2,
no primary cap fit, no new weight. These FP16 NN transfers are not a
reclassification of the old BF16 results.

`PYTHONPATH=tools python3 -B -m underfill.score gfx942` reproduces
`G/gfx942-score.json` and `graph/edits/codex-underfill-arms.json` from
F3, F6 (`92ecae5324d`) and the raw pins. Tables below use F3's paired
UID bootstrap and 95% percentile intervals. Median within UID then
across UIDs, **not** a median over arbitrary rows. All per-case ranges,
dispatch positions, errors, event SDs, model cycles and reference µs:
`codex-underfill-arms.json:rows[].{before,after,base_arm,split_arm,paired_errors}`.

### Probe: busy service and time tell different stories

`G/gfx942-score.json:probe.0–6`, six UIDs, two K values each; all
84 rates passed. B/C and B/E in busy cycles/ns; C/E dimensionless.
P/B = ext+cost cycles / median busy cycles. T/obs = reference µs /
observed median mirror-mean µs. E in the rate uses the **first** slot,
not the mirror mean. The identity B/E = (B/C)(C/E) holds within block,
not necessarily between the displayed medians.

| Active / 304 | B/C | C/E | B/E | P/B [95%] | T/obs [95%] |
|---:|---:|---:|---:|---|---|
| 9 | 2.218 | .930 | 2.064 | 1.600 [1.134, 1.658] | 1.632 [1.150, 1.682] |
| 20 | 2.207 | .996 | 2.195 | 1.608 [1.190, 1.670] | 1.640 [1.249, 1.748] |
| 40 | 2.196 | .998 | 2.189 | 1.596 [1.091, 1.662] | 1.625 [1.140, 1.725] |
| 80 | 2.032 | 1.010 | 2.028 | 1.584 [1.214, 1.655] | 1.516 [1.191, 1.573] |
| 144 | 1.668 | 1.006 | 1.655 | 1.564 [1.366, 1.643] | 1.250 [1.088, 1.281] |
| 224 | 1.379 | 1.007 | 1.393 | 1.536 [1.382, 1.618] | 1.021 [.906, 1.031] |
| 304 | 1.172 | .998 | 1.201 | 1.517 [1.311, 1.593] | .840 [.724, .858] |

The full reference is **also** overpriced against busy cycles, but
underpriced in reference-clock time. The effective rate varies with
fill. B/C still confounds frequency with duty and C/E captures scope
and replay differences. This is not evidence of a particular clock
policy. The F3 L2-only bound cannot explain these gaps on F1.

### Panel: absolute error and relative error are different questions

`G/gfx942-score.json:panel.all.endpoints` and the corresponding cuts.
Every base passed. On 11 split arms the helper's median B/C exceeded
2.31 (range 2.365–4.781); one also failed arm B/E. No main-position
failure. Keep all 36 event pairs. The split busy cell below is **25
pairs on 10 UIDs only**; all other cells have 36 pairs on 12 UIDs.

| Price / arm | P/B [95%] | T/obs [95%] | B/C | C/E | B/E |
|---|---|---|---:|---:|---:|
| stock, base | 1.752 [1.514, 1.807] | 1.231 [1.093, 1.400] | 1.635 | .998 | 1.649 |
| stock, split | 1.600 [1.377, 2.055] | 1.142 [.972, 1.630] | 1.524 | 1.008 | 1.519 |
| ext+cost, base | 1.752 [1.514, 1.807] | 1.231 [1.093, 1.400] | 1.635 | .998 | 1.649 |
| ext+cost, split | 1.222 [1.194, 1.271] | .870 [.722, 1.042] | 1.524 | 1.008 | 1.519 |

Rate columns include all arms as diagnostics, not validated clocks.
**Diagnostic only, not an attribution claim:** on the 25 complete busy
pairs, ext+cost base minus split absolute relative error was +.452
[.197, .570]. Each stratum lacks some pairs
(long4 10/12, bridge2 5/12, near2 10/12); **no whole-stratum cycle
contrast passes F3**. Split price includes C11's F once, with submission
effects. The residual against busy cycles is not pure issue error.

| Ext+cost, event time | Base/split relative quotient [95%] | Paired abs. relative error, base − split [95%] | Larger error |
|---|---|---|---|
| All | 1.339 [1.270, 1.458] | +.075 [−.058, .248] | unresolved |
| long4 | 1.521 [1.364, 1.660] | +.114 [−.094, .372] | unresolved |
| bridge2 | 1.379 [1.270, 1.481] | +.139 [.041, .359] | base |
| near2 | 1.088 [1.068, 1.124] | +.025 [−.054, .095] | unresolved |

The pooled relative quotient clearly exceeds one. That alone does not
assign absolute error. For contrast, stock's pooled paired event error
difference is −.186 [−.256, −.095], larger on the split.

### Panel: does this price beat zero?

`G/gfx942-score.json:panel.*.accuracy`. Stock predicts exactly no
change on 36/36. Loss = median absolute log latency-ratio error. One
mirror floor resolves sign; two resolve size. F3 counts 26/35 correct
directions, only 4/35 absolute sizes and 2/35 signed changes within
one floor. Pooled UID Spearman .399 [−.412, .885]. This is a descriptive
replication, not a new hypothesis test.

| Cut | n | Observed % | Ext+cost % | Stock = zero loss | Ext+cost loss | Difference [95%] |
|---|---:|---:|---:|---:|---:|---|
| All | 36 | +7.84 | −26.98 | .1524 | .2951 | +.1427 [−.0259, .2475] |
| long4 | 12 | −6.75 | −38.37 | .1167 | .4235 | +.3068 [.1746, .4023] |
| bridge2 | 12 | −9.08 | −29.66 | .1469 | .3232 | +.1763 [−.0145, .2760] |
| near2 | 12 | +42.54 | +32.50 | .3545 | .0861 | −.2684 [−.2858, −.1374] |
| C < grid ≤ S on either arm | 17 | +17.05 | −.93 | .1655 | .2084 | +.0429 [−.0998, .1137] |
| Other | 19 | −3.07 | −40.15 | .1125 | .2951 | +.1826 [−.0869, .3887] |

The near2 slowdown is easier to price than the long4 benefit. Long4
had seven resolved wins, four resolved losses and one unresolved case;
bridge2 had seven wins and five losses; all 12 near2 were slower. No
post hoc selection by stratum. Panel median block SD was 5.79 percentage
points vs 1.24 for the mirror floor: resolved here means the registered
floor criterion, not a guarantee of stable wins or deployment readiness.

## F8. Local transfer stop [CPU only, no panel forecasts or times]

**Probe pass (narrow): local service-or-clock 2.54% above fair share;
transfer to the F1 local panel not identifiable at this value** (maximum
movement .005075 < .02). Steering T11 (`6bb6e3af2c5:notes/claude-steer-7.md:T17`)
checked F5 and declined the constants grant. This is a subsequent
decision on **model leverage**, not a change to the F2/F3 probe rule or
a failure on measured panel outcomes. No local panel freeze, permit,
timing or score. No implication of a causal L2 mechanism, no transfer
to MI300X and no new graph weight.

`T/movement.py:diagnostic,movement` evaluates the F1 curves only at
F5's 30.966150 and checks the F3 bounds. Let d be log(price there /
fair price) on an arm. The last column is the **signed shift** of the
split/base log ratio, d_split − d_base. This is not the split speedup.
Equal fractional changes cancel. All 36 |d| and all 18 absolute shifts
are below .02; none of the shifts reaches even .01. F3's six sensitive
local pairs were defined at the **largest attainable** movement, not at
this near-share value. Full identities, activity and unrounded shifts:
`graph/edits/codex-underfill-local-stop.json:rows,summary`.

| F1 index | Stratum | Absolute base d | Absolute split d | Signed shift |
|---:|---|---:|---:|---:|
| 3352 | long4 | 0.00001434 | 0.00000000 | 0.00001434 |
| 3352 | bridge2 | 0.00001432 | 0.00002409 | -0.00000977 |
| 3352 | near2 | 0.00000000 | 0.00000000 | 0.00000000 |
| 3094 | long4 | 0.00507487 | 0.00000000 | 0.00507487 |
| 3094 | bridge2 | 0.00486694 | 0.00372213 | 0.00114481 |
| 3094 | near2 | 0.00000000 | 0.00000000 | 0.00000000 |
| 3166 | long4 | 0.00401838 | 0.00000000 | 0.00401838 |
| 3166 | bridge2 | 0.00401347 | 0.00000000 | 0.00401347 |
| 3166 | near2 | 0.00000000 | 0.00000000 | 0.00000000 |
| 3173 | long4 | 0.00223654 | 0.00000000 | 0.00223654 |
| 3173 | bridge2 | 0.00218288 | 0.00000000 | 0.00218288 |
| 3173 | near2 | 0.00000000 | 0.00000000 | 0.00000000 |
| 3217 | long4 | 0.00476684 | 0.00000000 | 0.00476684 |
| 3217 | bridge2 | 0.00481554 | 0.00450702 | 0.00030852 |
| 3217 | near2 | 0.00422515 | 0.00000000 | 0.00422515 |
| 3116 | long4 | 0.00212197 | 0.00000000 | 0.00212197 |
| 3116 | bridge2 | 0.00210337 | 0.00000000 | 0.00210337 |
| 3116 | near2 | 0.00000000 | 0.00000000 | 0.00000000 |

CPU reproduction, from `polymorphic-tensile/` with the F2 builds:

```sh
root=$HOME/pt-data/codex-underfill
export PYTHONPATH=tools:$root/ext/py OPENBLAS_NUM_THREADS=1
orchestration/gpu-lock.sh python3 -B -m underfill.fit
orchestration/gpu-lock.sh python3 -B -m underfill.movement
python3 -B -m underfill.score gfx942
orchestration/gpu-lock.sh python3 -B -m pytest -q tools/underfill tools/splitcost tools/splitx
```
