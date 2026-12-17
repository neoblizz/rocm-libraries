# Can the graph price split-K on fresh MI300X ExactLogic incumbents?

**Yes against zero on these 43 bodies, not to within measurement noise.**
The frozen extension reduced median absolute log error from **0.61701
to 0.33955** (S6). It predicted the direction correctly on 43/43, but
so did simply voting for automatic GSU. Every prediction made splitting
look too good. No incumbent change is justified by this test.

## S0. Contract before predictions, gates or timing (December 17, 2026)

**Question.** Does the fixed native Origami extension beat *no change* on
median absolute log ratio error? No kernel choice, tuning, transfer to a
different problem, fitted correction or production change. All paths below
are under `polymorphic-tensile/` unless otherwise specified.

**Prior results, not this panel.** `notes/codex-splitx.md:B30` found a
gain over zero on 20 UIDs, mostly losses to splitting; the three underfilled
cases went the other way on magnitude. `notes/codex-splitcost.md:C17`
could not establish a gain on 25 held-out transfer UIDs despite good sign
and rank. `notes/claude-steer-7.md:T18.2,T20` likewise did not establish a
gain overall. Do not reuse any of those measurements as labels or prices.

**Claim and command.** Build the CPU frame from the scoped Equality and
FP16 GridBased releases of `tools/detaxis/build.sh:devices` and the two
BF16 B-transposed GridBased families (`tools/split8/devices.sh`). Only
batch-one source keys, one problem per main text, one prescribed split per
problem. Check both exposure tiers through phase 6, the phase-7 frames and
wave 1, including body aliases, UID, symbol, typed macro tile with DepthU,
and problem. Stratify across dtype, layout, size, fill and macro. Use the
library's first heuristic answer and require identity with the serialized
incumbent. A miss or gate failure is a refusal, never a substitute.

**Graph intervention.** Compare USO1 forced GSU=1 (A) to USO1 GSU=2 or 4
(B), keeping the incumbent's coalescing and round-robin bits. If automatic
GSU already prescribes 2 or 4, B is the split setting and A the unsplit
counterfactual; label orientation explicitly. The main text stays fixed:
compare packed launch words, grid, workspace and the additional PostGSU
instead of pretending this runtime edit creates a new assembly kernel
(`projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:calculateAutoGSU`,
`:2122`, `:4969`; `tools/splitx/probe.cpp:Packet::bind,Arm`). Include the
helper in the event time. Use `tools/graph_origami/backend.py:close,predict`
and the fixed mechanisms of `tools/graph_origami/extensions.py:resolved_launch,options`
on the same recipe at both endpoints. Stock's unmodelled split is a
baseline, not evidence of physical equality. Commit hashes and predictions
before timing; `orchestration/bin/ptq` for freeze, check and ledger;
`orchestration/ptpool.sh` only, on the primary 750 W machine.

**Measurement and decision.** Reuse `tools/splitx/probe.cpp:gate,timed`:
bitwise exact-product and duplicate rows and columns with replay under
different poison, then 8 alternating ABBA/BAAB blocks (4 warm + 48 hot
calls per slot). `tools/splitx/score.py:paired`: median of block ratios of
two-slot means, positive = slower. Report block-ratio SD and same-arm
mirror floor (larger arm's median absolute mirror difference divided by
pair mean). Count direction resolved beyond the floor and size beyond
twice the floor; additionally report sensitivity to the larger of SD and
mirror floor. Ties do not predict a direction; constant rank is undefined.
Report Spearman and median |ln(predicted B/A) − ln(measured B/A)| on all
valid pairs. Primary comparison: extension median loss minus zero's,
paired bootstrap over unique bodies, 10,000 draws, 95% percentile interval;
improvement requires the upper endpoint below zero. Cuts are descriptive.
No blanket enablement follows even from a win.

**Hypothesis, not a CPU price.** A larger filled grid might lower effective
cycles/ns. `notes/claude-steer-7.md:T20` shows why neither the reference
clock nor a fitted constant near 1.55 identifies the effect. In a separate
counter replay on this pool, extend `tools/underfill/busy.hpp:select,receive`
to collect tie-high `GRBM_COUNT` (G) and `GRBM_GUI_ACTIVE` (B) together per
dispatch and XCC, with matching profiler duration C. Record a HIP-event
window E bracketing exactly that dispatch, separately for main and helper;
test B/E = (B/G)(G/C)(C/E). Check counter availability and simultaneous
collection, nonzero counts, B ≤ G, dimensions, launch identity, short-window
overhead and C/E against a duration ladder and a clock reference first.
Do not interpret G/C as actual frequency unless scope and clock domain
validate; if unavailable, keep the edge unpriced. The installed ROCm SDK
counter definitions (`counter_defs.yaml:GRBM_COUNT,GRBM_GUI_ACTIVE`) and
the CPU graph alone provide no such readings. No hardware rate inferred
from board snapshots or timing labels; no evaluation-set fit.

## S1. CPU registration, no GPU labels

Run from `polymorphic-tensile/` with `PYTHONPATH=tools` and `python3 -B`.
`tools/split8/screen.py:inventory,exact_keys` crosswalk the two D3 releases
(`tools/detaxis/build.sh:devices`, D3 image hashes) and the two additional
BF16 GridBased families (`tools/split8/devices.sh NEW_DIRECTORY GENERATOR_BUILD`)
to source at `4f37c8e01cc`. Recompute with `python3 -B -m split8.screen`;
`--write` creates, never replaces. This reads the actual shipped-logic
YAML, the serialized table and UID inverse and the main ELF function
bytes and ABI (`tools/usotail/registry.py:object_table`). Identity is
release scoped. A top-1 miss will not be repaired by forcing a kernel.

**Disjointness.** `screen.py:exclusions,block_panel,source_uids,admit`
and `tools/detaxis/registry.py:expand`: ledger 7 revision 2 (both tiers,
including registered but never timed), F1 source and run keys, D3 and
column, then all 1,568 wave-1 shapes. Exclude both the nominal source
UID and typed macro, and the actual device pick, including skips. Join
the latter by (device release, index) and check UID and typed macro. The
wave has **842** distinct picks, not just the 803 with a valid gate
(review-9 S0); even the 58 without a pick exclude their shapes. Close
the UID/symbol/body alias sets on all three releases. Phase 7's channel
reader was not a GEMM panel (`notes/codex-chanphase.md:P0,P13`). Hashes
and counts: `graph/split8/plan.json:history`. The steer-7 `admit` result
is zero hard/soft hits or warnings. Sixteen informational untyped tiles
are not typed-macro matches (`tools/steer7/exposure_ledger.py:check`).

**Frame.** `screen.py:compatible,candidate,select` finds 7,930 source
keys on 226 eligible bodies. Greedily balance dtype/layout, then relative
grid fill, natural split, size class and typed macro, with stable hash
tie-break; cap at 64 per dtype/layout and three per macro. Keep unique
UID, symbol, main text, problem and even numeric index within this panel.
The last restriction avoids a cross-release index collision; it is not
a claim that a number identifies a kernel across builds. The result
(`plan.json:rows,kernels`) is **177** candidates / **94** typed macros:

| dtype | NT | TT | total |
|---|---:|---:|---:|
| BF16 | 60 | 49 | 109 |
| FP16 | 38 | 30 | 68 |

There are 28/8/7 medium and 50/40/44 large (long/mid/short K, cut at
512 and 4096, like `orchestration/libsample/sample_logic.py:size_class`).
No NN/TN or small-class inference. All use auto GSU, GSUC=1 and RR=1.
`natural` is the analytical setting from `ContractionSolution.cpp:calculateAutoGSU`
on this batch-one GA2 frame, not a measured dispatch. In 94 cases B adds
g=2 to an unsplit reference. In 35/48 cases B restores natural g=2/4
relative to the forced-unsplit A. One Equality and 176 GridBased cases;
the latter use the same zero bias in both arms, not a new epilogue choice.
The graph prices a warm fixed launch, not bias or host overhead separately.
Same per-case USO1, FP32 compute, alpha 1, beta 0. No assembly edit or
pattern database; add an existing helper and repack the same main text.

## S2. CPU dispatch proof (not a GPU result)

**Verified.** `graph/split8/cpu.json` (b3da4861) binds 38 release files,
the HIP runtime, the packer, the splitx probe and their sources. Both
executables reproduced byte for byte in a second build on the primary
machine (ROCm 7.2.0). `tools/split8/pack.patch` adapts `tools/detaxis/pack.cpp`
to force each value on the same solution, without executing it. The
runtime library is D3 `5ecc792883c`, both arms. All **531/531** packet
images matched the independent `tools/split8/protocol.py:packet,table`,
including the automatic GSU before intervention and padded workspace
(`4 × tiles × MT0 × MT1 × g` bytes, not just `4 × M × N × g`). Table
SHA-256 42a10db6. Verified five distinct PostGSU symbol/release pairs
in the device ELF notes (`tools/split8/cpu.py:receipt`). This is not
evidence of which index the live heuristic will pick.

Addresses are tags A=1, B=2, D=C=3, workspace=4, bias=5. GSU word
`0xc000 | g` retains both layout bits and zeroes stagger; grid changes
from `tiles` to `tiles × g`; D and C move to workspace for the split
main only. The g-way helper reads partials and writes real D, four
elements per thread (`projects/hipblaslt/tensilelite/src/ContractionSolution.cpp`
`kernelArgs`, `outputConversionCallArgs`, `generateOutputConversionCall`,
`outputConversionKernelName`; `tools/detaxis/packet.py:controls`).
`tools/split8/probe.patch` adapts `tools/splitx/probe.cpp:Arm,Problem,Packet`
for the two layouts, both dtypes and optional bias. It requires both
OFF and USO1 top-1 identity in each arm, checks every normalized byte
against CPU **before** forwarding each first launch and every raw byte
on reuse, and runs the bitwise gate in the same process before timing.
Exact pattern: the dot of row i and column j must be
`(1+i%7)(1+j%5) × 2^floor(log2 K) / 512` in either dtype. An integral
number of sign flips reduces K to that power of two. No assertion that
arbitrary split and unsplit products agree bitwise with each other.

Reproduce (same environment as S1; scratch on primary, `inputs/` has
one subdirectory per release; `D3_HOST` is the D3 host build root):

```sh
tools/split8/build.sh prepare STAGE
python3 -B -m split8.protocol > STAGE/panel.in
# In the staged directory on the pool (no device visible):
ptpool.sh nogpu ./build.sh build "$D3_HOST" > manifest
sha256sum packed.tsv >> manifest
(cd inputs && sha256sum */*) >> manifest
# Back on the workstation, using the copied transcript and manifest:
python3 -B -m split8.cpu PACKED_TSV MANIFEST
```

Review-9 S0, steer-8 S1 acknowledged. The existing `ptq` here writes
absolute freeze keys. Use review-9's relative-path guard at `84a484854ac`
(`orchestration/bin/ptq:prediction,locked`, `orchestration/ptpool.sh:run`)
in a private staging area. No shared pool files or peer branch edits.

## S3. Pre-timing amendment: exclude wave two, no replacements

**Decision before any split8 GPU launch.** Review-9 PRE-DECODE and
steer-8 S2 acknowledged. A1 (`774d43dae49:orchestration/libsample/wave2/amendment-A1-split8-overlap.json`)
identifies 25 overlapping UIDs. These are only *untimed* exposures.
Nevertheless, hold the split study to the stricter disjointness rule.
Do not infer independence from different UIDs alone. We will **not run**
any of the overlapping kernels. Reserve even the shared typed macros
and shapes. Do not start timing while wave two is running.

**Verified from prediction files and binaries only.** `PYTHONPATH=tools
python3 -B -m split8.wave2` reads `5ec8ac6967c:orchestration/libsample/wave2/{freeze,sample}.json`
and verifies 12+28 files against its release manifests. It joins all
1,445 frozen picks to release indices, actual symbols, and function text
extracted with `tools/codex_review_library.py:unbundle`. Direct overlaps
among the original 177: **25 UID, 44 symbol, 44 main text, 118 typed
macro, 3 shapes**, not additive. Close the UID/symbol/text aliases; drop
the union (120), with no replacement. `graph/split8/wave2.json` a1cd680e
records every exclusion and the ordered 57 survivors. These strata
are the final prospective sample, conditional on runtime identity and
gates. Check actual wave-2 dispatches separately once published.

| dtype | NT | TT | total |
|---|---:|---:|---:|
| BF16 | 18 | 17 | 35 |
| FP16 | 14 | 8 | 22 |

33 typed macros, 32 under / 17 near / 8 full. 12 medium (11 long, 1 mid)
and 45 large (17 long, 13 mid, 15 short). Unsplit incumbent for 30;
14 natural g=2 and 13 natural g=4. No evidence on the 120 removed.

## S4. Freeze before labels

**Predictions, not measurements.** SHA-256 of `graph/split8/freeze.json`:
`b4b95464b2388591006064433b0421655f2df3489b111c9814b996ad28ead9fb`.
`tools/split8/freeze.py:document,price,endpoint` binds S3, the graph,
both builds, switches, per-arm cycle counts, observables, three packet
digests per row, drivers, ordered GPU shards, gate and scoring contract.
Graph path: clamp stagger under USO1, add SummationSplit on the same
UID, propagate parts to grid, resident workers, traffic and parallel
partial fixup, then subtract the two native latency estimates. No rate
has been inferred. Estimate with warm buffers; no host-cost correction.

* Stock `e10dc962140` projects every pair to a tie; it misses the split
  grid on 57/57 and WGM also differs in 27 split-arm projections. Score
  it as that projection, not as a price for the physical split. Zero is
  a separate explicit null. No direction or defined rank for either.
* Primary **ext** is the fixed `371a329f7b6` native `all` switch. Predict
  27 faster, 30 slower; range −72.74% to +153.50%, median +4.74%. Its
  **direction always matches a vote for automatic GSU** (30 unsplit,
  14 split by two, 13 by four). The panel can test sign accuracy but not
  the incremental value of this sign over that simple vote. `fixup` is
  diagnostic only; its price equals `ext` exactly in 49/57.
* Primary S0 interval: paired body resampling with replacement, order of
  `wave2.json:eligible`, NumPy default generator seed 81057, 10,000 draws,
  linear 2.5/97.5 percentiles. All valid rows, no sign or noise filtering
  for the primary. Direction hit requires the same strict sign. Report
  constant baselines as abstaining, including a zero hit count if ties
  count as misses. Also report size and signed errors within one floor.

Reproduce with `tools/graph_origami/build.sh` on the pinned stock and
ext revisions (`freeze.json:stock,native` include binding digests). The
workstation retains the verified `codex-splitx/{stock,ext}` builds. In
`polymorphic-tensile/`:

```sh
export PYTHONPATH=tools HIP_VISIBLE_DEVICES=-1 OMP_NUM_THREADS=1
PYTHONPATH=tools:$HOME/pt-data/codex-splitx/ext/py python3 -B -m split8.freeze
# Original publication only: --write above, then python3 -B -m split8.stage register
# After committing and pushing the freeze and ptq registry:
python3 -B -m split8.stage stage NEW_STAGE
```

`tools/split8/stage.py:stage` exports the actual published detached
commit and only the needed tree/blob objects, not a branch or a synthetic
commit. Run from its `polymorphic-tensile/` directory on the pool with
`PYTHONPATH=tools python3 -B -m split8.worker JOB_DIR run` (S2 directory
contains `probe`, `probe.cpp`, `inputs/`). `tools/split8/worker.py:run,locked,check`
requires whole-pool idle at admission, calls review-9 `ptq timed FILE pool
GPU -- CMD` per shard, rechecks the published bytes and actual dynamic
links, GPU identity and images under lock, and ledgers each result. The
probe only opens events after its own gates pass. `tools/split8/trace.py:verify`
recomputes exact output hashes, checks byte layouts, count and order. No
measurement data has been used to prepare this freeze.

## S5. Raw pool capture, before scoring

**Verified exposure.** `tools/split8/peer.py:audit` cross-checked all
1,445 actual picks in `7f5a3304f92:orchestration/ledger/libsample_mi300x_wave2.jsonl`
against the S3 images. The observed `kernel` is the serialized solution
`name`, not its ELF `kernelName` (`5ec8ac6967c:tools/steer8/wave2_worker.py:parse`).
Check the name, UID and release-scoped index, then resolve symbol and
text. Three picks differed from the peer freeze, none causing overlap:
0 actual UID, symbol, body, typed macro or problem matches against S4
(`graph/split8/peer.json`). No wave-2 outcomes inform the prices.

**Measured.** Steer-8 S3 acknowledged. Wave two had ended, all eight GPUs
were idle, unowned and unlocked (`ptpool.sh status`). Ran S4 command
once, detached, at published `a281a3b5082` (18:36:11 UTC workstation).
The pool clock lagged the workstation: 18:38:25 UTC bracketed by
18:39:14–18:39:18 UTC on the workstation at launch. Do not mix clocks.
Even unadjusted, all eight `ptq` under-lock timestamps are later than
the commit. Full raw `ptq` ledger: `orchestration/ledger/split8-gfx942.jsonl`
SHA-256 `272e2039a8ca3f2b3129c32ce6d74b028b4ce009a7019e5df661212731831df3`;
same digest at source and after transfer. Includes all 8 starts and exits,
per-shard metadata, utilization samples and all 43 raw case transcripts.
`graph/split8/pool.json` has the two additional boundary snapshots,
failure messages and driver digest (`tools/split8/archive.py:archive`).

| Stage | GPU status |
|---|---|
| Before release to workers | 0–7 free; all 0%, no KFD owners |
| Under lock | 0 and 6 refused before the probe; 1,2,3,4,5,7 admitted |
| Per-shard postflight | 1,2,5 at 0%; **3 at 3%, 4 at 5%, 7 at 1%**; no KFD owners on those six; no shard postflight on 0,6 |
| Pool postflight | 0–7 all 0%, no KFD owners or held locks |

The driver exited **1**, not success. `tools/split8/worker.py:locked`
reports a combined **load or bus mapping** admission guard; its two
causes are not separately recoverable. `split8-pool-end.samples` shows
1% on all eight at 18:38:32.260793 UTC, near the two refusals, but this
is not the guard reading. No claim of external interference or that
the reading belongs to our kernels. SMI also warned of a low-power state.
No probe run on 0 (6 cases) or 6 (8 cases). Never retry or replace
these 14. The 43 observed pairs are the complete supported subset, **not
a 57-pair result**. Per-shard postflight records load, not an exclusion
in S4; additionally report a strict zero-post-load sensitivity.

AMD MI300X gfx942, 304 CUs per device, ROCm 7.2.0, HIP runtime and driver
70226015, all power caps 750 W, SKU M3000100. Clocks sampled, not pinned.
Both arms use D3 `5ecc792883c`, configuration only; pattern check skipped
(no database). The same-machine locked interval was 18:38:29.777502 to
18:39:25.035354 UTC on the pool clock. 43 gate passes, no failed product,
axis or replay among probes, 8 alternating ABBA/BAAB blocks each, 32 slots
per case; events include PostGSU. No counter replay. The trace verifier
requires an empty probe stderr, exact warm/hot counts, and a stable
normalized packet digest; no selection using timing.

## S6. Held-out verdict (December 17, 2026)

**Primary: ext beats zero on the 43 completed bodies.** Median absolute
log error, ext minus zero: **0.33955 − 0.61701 = −0.27746**, paired 95%
body-bootstrap interval **[−0.40435, −0.15811]**. The upper endpoint
clears the frozen threshold of zero. This is the fixed native extension,
not a newly fitted edge, phase 6's cost term or the hypothetical busy rate.
The result covers the observed 43/57, **not** the 14 never launched, the
whole library, or a new architecture. It does not supersede the different
transfer tests in S0.

**What was scored.** `graph/split8/scores.json:primary,overall,rows`
and `tools/split8/score.py:document,score,contrast`. One B/A per distinct
main body in S3 order, A = forced USO1 g=1 and B = forced USO1 g=2 or 4
including PostGSU. Negative latency change is faster. The estimand is
the **difference of medians**, not the median of paired differences.
Resample the same 43 indices for both losses on each of the 10,000 draws
(S4); no floor, outlier or GPU cuts on this line. The interval describes
body resampling conditional on this run, not machine or clock variation.

| Frozen price | Median absolute log error | Spearman ρ | Correct direction | Signed / absolute size within one mirror floor |
|---|---:|---:|---:|---:|
| Native ext, primary | .33955 | .96206 | 43/43 | 0/43 / 0/43 |
| Zero | .61701 | undefined | 43 abstentions | 0/43 / 0/43 |
| Projected stock | .61701 | undefined | 43 abstentions | 0/43 / 0/43 |
| Fixup only, diagnostic | .33955 | .96206 | 43/43 | 0/43 / 0/43 |

Zero and stock have zero hits if abstentions count as misses. Fixup and
ext agree exactly on 37/43 prices and have the same median loss and rank;
this result does not establish the value of adding the other switches.
**All 43 ext forecasts lie below the measured signed change by more than
one mirror floor.** They exaggerate 22 benefits and understate 21 costs.
The median signed shortfall is 23.93 percentage points (pp). A lower
median loss than zero is not a calibrated price.

**Resolution and sensitivity.** From `tools/splitx/score.py:paired` and
`tools/split8/score.py:resolution`, the median mirror floor is 1.83 pp
(range 0.59–8.96); median block-ratio sample SD 5.39 pp (0.51–57.12).
43/43 (100%) clear one mirror floor for sign **and** two for size.
Using max(SD, mirror) leaves 43/43 directions, 40/43 (93.0%) sizes,
and 0/40 ext sizes within that larger floor. The three not clearing two
SDs are `s8-0b814832018fd29f`, `s8-82c6cbb599255551` and `s8-64fcbdd1550360b8`.
All 43 exceed one SD (human review per `projects/hipblaslt/harness/PROFILING.md`,
not a release gate). Max host/event .2371, no slot ≥1; host enqueue is
not a clock check (`tools/splitx/probe.cpp:timed`).

**Descriptive cuts, not additional tests.** `scores.json:descriptive.strata.natural`
splits by the automatic g checked in S2. All cases where automatic g=1
lose with g=2. All where it is 2 or 4 win against *forced* g=1. Thus
**none is evidence of a gain over automatic GSU**. The perfect sign is
indistinguishable from that vote; strong pooled rank conceals weak
within-group rank on the natural split arms.

| Automatic g → comparison A:B | Frozen → timed | Median ext Δ | Median measured Δ | ρ | Ext error | Zero error |
|---|---:|---:|---:|---:|---:|---:|
| 1 → 1:2 | 30 → 21 | +66.45% | +137.29% | .917 | .30710 | .86413 |
| 2 → 1:2 | 14 → 12 | −47.33% | −25.32% | .154 | .34236 | .29200 |
| 4 → 1:4 | 13 → 10 | −72.24% | −49.86% | .200 | .54285 | .69076 |

From `scores.json:rows` (same S0 losses), ext beats zero individually
on 31/43: **21/21** natural unsplit, **2/12** natural g=2 and **8/10**
natural g=4. Pooling just the 22 natural splits gives .37805 vs .35385;
the overall win depends on including the large costs of splitting already
unsplit incumbents. These are different bodies and shapes, not a g=2 vs
g=4 experiment. Do not use the aggregate as a recovery rule.

**Coverage.** `scores.json:descriptive.strata` records each macro, GPU,
size class, layout/dtype and relative fill, with refusals counted in the
frozen denominator. Gates passed on all 43 attempted; 27/33 typed macros,
25 BF16 GridBased, 17 FP16 GridBased and one FP16 Equality. No NN or TN.

| Stratum | Frozen → timed | B faster | Ext error | Zero error |
|---|---:|---:|---:|---:|
| BF16 NT | 18 → 12 | 8 | .33068 | .61484 |
| BF16 TT | 17 → 13 | 6 | .31815 | .75219 |
| FP16 NT | 14 → 13 | 5 | .33955 | .60798 |
| FP16 TT | 8 → 5 | 3 | .43568 | .57107 |
| Under | 32 → 26 | 19 | .35294 | .61484 |
| Near | 17 → 12 | 3 | .32012 | .61066 |
| Full | 8 → 5 | 0 | .22008 | .66894 |

**Steer-8 S3 postflight check.** Retain the 43 as promised. Restricting
descriptively to the 22 on GPUs 1,2,5 with zero shard post-load still
gives .34434 vs .64268, gap **−.29834 [−.44397, −.07131]**, 22/22
signs, ρ .96273 (`scores.json:descriptive.zero_post_load`). Not a rerun
or a test for interference. `graph/split8/pool.json:snapshots` and
`scores.json:run` show SKU M3000100 at 750 W on all eight; before **and**
after the pool, sclk/mclk MHz 132/900 on 0–6, 131/900 on 7. Per-shard
postflight: 132/900 on 1,2,4; 143/900 on 3; 245/1100 on 5; 145/900 on 7;
no shard postflight for 0,6 (S5). These are snapshots, not in-dispatch
clocks. The 55.26 s driver window gives ~2,801 completed bodies/hour,
including admission and gates. 351/616 GPU samples (57.0%) read 0%
utilization, including the two empty shards; not time-weighted idleness.

**Graph decision.** `graph/edits/codex-split8-measured.json` records
the concrete edits, graph paths, per-body prices, allocation, observed
delta, floor, SD and raw line, or null observations and the refusal.
`tools/split8/score.py:graph_record` uses the coalesced edit (GSUC=1),
**not** `graph/graph-v2.json:sub:SummationSplit~StaggerU` (GSUC=0).
The experiment supports a relative price against zero in this regime,
not a correction factor, a spread mechanism or an enablement threshold.
Leave the rate edge unpriced pending S0's independent dispatch readout.
No tuning, substitution, product patch or library change.

**CPU replay** from `polymorphic-tensile/`, no original binaries needed
to re-score. `tools/split8/replay.py:audit,check_prediction,replay` checks
the pinned inputs, full ledger, locks, placement and gate receipts. `score`
compares both outputs byte for byte (SHA-256 prefixes `0d6ea8ed`, `6ec4a145`):

```sh
export PYTHONPATH=tools OPENBLAS_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1
python3 -B -m split8.replay
python3 -B -m split8.score
```

## S7. Reproduction and tests (CPU only)

Replayed S1 (`split8.screen`), S2 (`split8.protocol` with the original
531 packets), S3 (`split8.wave2`), both native builds' S4 forecasts
(`split8.freeze`), actual exposure and raw archive (`split8.peer`,
`split8.archive`) and S6 (`split8.score`). All reproduced byte for byte.
The prediction and acquisition commits remain `a281a3b5082` and
`776601a9376`; the score and edit were published at `8f2dc320ed3`.

`tools/split8/test_replay.py:test_independent_slot_and_cycle_reduction`
recomputes the ratios, mirrors, SDs, signs, rank and paired bootstrap
directly from 1,376 event slots and endpoint cycle pairs. It does not
call the scorer to derive the reference. The initial cross-check assumed
all prices were distinct; `s8-ed216374c9fc5329` and `s8-4655dda1cc2fbd60`
tie at +79.0850648845%. Correcting that assumption and assigning average
ranks reproduced ρ .962056859, also checked with SciPy. No change to the
frozen rule, primary result or score bytes. The other checks include
missing and repeated launches, work on a refused shard, changed clocks or
cap, bad rehashed packet/gate/slot transcripts and post-hoc price edits.

```sh
# Same exports as S6. 44 passed: 19 split8, 25 splitx.
python3 -B -m pytest -q -p no:cacheprovider tools/split8/test_replay.py tools/splitx/test_splitx_score.py
ruff check --no-cache tools/split8/{replay,score,test_replay}.py
```

The separate legacy `tools/graph_origami/test_score.py` run in the
current checkout had 12 passes and **one failed historical prerequisite**:
`test_loco_is_invariant_without_other_study` calls `tools/graph_origami/freeze.py:inputs`
which requires the `e10dc962140` graph, blob `8ba8fdb9`. The current graph
is `d9aa2102`, unchanged from `origin/polymorphic-tensile` at `cc9208a86bb`.
That same test passed unmodified in a private export with its pinned graph
and stock binding. No check disabled or shared graph edited. Ruff and
`git diff --check` passed; `pre-commit` is not installed.
