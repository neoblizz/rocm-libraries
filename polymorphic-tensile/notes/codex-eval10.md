# Phase 10: independent incumbent evaluation

Paths below are relative to `polymorphic-tensile/` unless they start with `projects/` or `shared/`.

## E1. Contract before launch, December 17, 2026 [decision]

**One edit, one pair per incumbent.** Replayed `tools/perfwave9/panel_e.py:draw`
byte for byte. `2301a8476b9:graph/perfwave9/e-plan.json` SHA-256
`c70dd922bd589a06d4fa94303a17cffb2283715837ce602fe11ebce1cbe15cdc`
has 506 gfx942 GA3 incumbents. At strict USO1 on both sides, change only
the automatic split to the registered `parts` value. Natural → edited:
1 → 2 (128), 2 → 1 (128), 4 → 1 (128), 8 → 1 (122). This is **S → T**, not
the cost relative to USO off or the reverse ratio. Positive means slower.
`tools/eval10/panel.py:strict,jobs` uses `tools/perfwave9/protocol.py:endpoint,bind,validate`
and `schedule.py:command`. Identity comes from the serialized launch, never
from name tokens. No assembly edit: compare CPU packets, then require the live
incumbent, bindings and bitwise gates. No pattern database (`HARNESS_DB` unset).
No substitution or replacement on refusal, no post hoc selection of edits.

**Embargo.** Blind checks return correctness and identity only. No timings,
durations, utilization stream, outcome labels or prices before real-kernel
attribution on exposed bodies and an origin-verified nested peer freeze. Publish
the exact release receipt and ptq freeze before starting any timed worker.
The graph paths and deltas belong to the builder's signed-off forecast, not
the gate. No labels to an open forecaster (review-10 R28).

**Primary.** In registration order, one first-pass strict split observation per
valid body. Compute median absolute error of log latency ratio (natural log)
for F2+GA3 minus the same median for F0. Two-sided percentile interval from
10,000 paired body draws with replacement (`numpy.random.default_rng`, seed
10030 per `eb724354855:sessions/codex-ga3-10/STATUS.md`, replacing the initial
seed proposal before any GPU gate). Difference
of medians within each draw. Pass iff upper 97.5th percentile < 0. Neither
threshold by noise nor pool repeats. Score all arms and report the intermediate
ladder, exact cells and novel typed macros separately as secondary results.

**S9.3.** Take the first `ceil(n/10)` UIDs per exact natural g by ascending
SHA-256 of ASCII `pw10-E-replicate:<UID>` including `0u` (13 per cell).
Repeat on the same devices, fresh process, after an all-primary barrier.
Use eight ABBA/BAAB blocks, four warm + 48 hot per slot. Per run, take
the median of the eight changed/base ratios of two-slot means. Report SD and
the larger arm's median fractional mirror gap (`tools/perfwave9/score.py:measure`,
`tools/splitx/score.py:paired`). Follow the C/D sensitivity rule as *the*
resolution rule (`tools/perfwave9/noise.py:uid_drifts,diagnose`): let d be
the median absolute difference in log ratio across replicated GSU bodies
excluding the current UID. In percentage points, floor = max(mirror,
`(100 + observed_pct) * expm1(d)`). Require strict exceedance. If the primary
effect is below 3% in absolute value require a repeat resolved at its own floor
with the same sign, otherwise unresolved. No confirmation inferred from absence.

**S9.4.** Per model and cell, report sign hits / resolved (a zero call cannot
hit) beside resolved wins / all predicted gains (including misses and unresolved
calls; undefined if none). For a specific incumbent, require predicted latency
saving strictly above twice the between-run floor on the unchanged baseline
(`2 * 100 * expm1(d)` pp, no use of that incumbent's measured ratio), **and**
precision ≥ .8 on ≥ 20 gain calls for this exact cell. Also show precision on
the above-threshold subset. A pooled pass cannot override a local failure.
This is a decision audit, not permission to change production dispatch.

## E2. CPU launch proof [verified, no prices or GPU dispatches]

`tools/perfwave9/build.sh prepare DIR`, then under `orchestration/ptpool.sh
nogpu`, `bash build.sh build` on the primary pool. All six build digests
(including packer `4ecbd7f53178…`, probe `3984b5f80d3d…`) match P12. Use the
unchanged scoped release inputs and host `5ecc792883c` for both endpoints.
`graph/eval10/e-jobs.json:build` binds the toolchain and images; source logic
and release identities are in `graph/perfwave9/e-plan.json:releases,kernels`.
All 1,012 normalized 192-byte main packets passed binding. No helper, no
identical pair. `graph/eval10/e-packets.tsv` SHA-256
`6106666b9d78a84b1258364dc90de291ac64bbf63898ea134996f98cd6ac8bf9`.
The TSV is in plan order, S then T; field 9 is the symbol digest, field 10
is the normalized image. Command replay from `polymorphic-tensile/`:

```sh
export PYTHONPATH=tools HIP_VISIBLE_DEVICES=-1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B -m perfwave9.panel_e       # requires P12 archived release indices
python3 -B -m eval10.panel inputs > "$HOME/pt-data/codex-eval10/e.in"
# Pool build directory: ptpool.sh nogpu bash build.sh pack < e.in > e-packets.tsv
# Compare output byte-for-byte to graph/eval10/e-packets.tsv; rebuild the manifest:
python3 -B -m eval10.panel jobs
```

**Builder interface, prior to gates.** Use the TSV at `aebd1dfc6a5`,
`tools/perfwave9/protocol.py:bind` with `resolve=eval10.panel.strict`. The
TSV columns (`protocol.py:packets`) are case, arm, natural, gsu, post,
workspace bytes, groups, width, symbol digest, image hex. Request
`graph/ga3-10/held-e.json` like `graph/busyrate9/held-d.json` but strict only:
`methods=[stock,ext,F0,F1,F2,F2+GA3,zero]`, bind plan and packet-stream
digests, 506 `rows[id]` with UID/body, natural/parts, endpoint cycles for
S and T and `delta_pct.gsu_strict.edit` in that order. Include primary,
derivation and graph provenance. Retain `ptq freeze` on the builder branch.
`tools/eval10/gate.py:run,locked` only calls the P12 `probe gate` path;
no telemetry stream or phase timestamps. `transcripts` requires a complete
match to the planned calls (`tools/perfwave9/trace.py:validate`) and no
extra output. `tools/perfwave9/worker.py:runtime,batch` and `stage.py:snapshot`
factor out the shared execution and staging checks, not new model code.

**Preflight correction.** At 66b328c6b04 the link/image check stopped before GPU
acquisition. The plan includes Equality and GridBF as historical exclusions,
not dispatch inputs. Limit the build image manifest to the actual releases
in the 506 rows (`tools/eval10/panel.py:jobs`). New jobs SHA-256
a54e0dedbfa9f60ebf6b8c978f6d027315e6c13bea77180b70909c42a6ece885. After dropping those two unused image
entries from the old manifest, the objects compare equal. No packet change.

**Incomplete attempt, discarded.** At `d41367a66ca` two locked idle checks
failed before launch. Six shards had already started: 381 complete cases,
3,048 gate checks, no timed slots. No conclusion about the cause. Private
`blind/run.json` SHA-256 `9410731de5e807fc5ff21cf5caaf95c018e916de2ea2d3ea1b87fecb6cfe10bb`.
Stopped, no partial admission. Require an all-device barrier before the first
case (`tools/eval10/gate.py:barrier`); recheck availability and start fresh
without weakening any idle check. The job and packet digests are unchanged.

## E3. Blind admission [observed, correctness only]

**506/506**, 1,012/1,012 arms, 4,048/4,048 pattern checks. No exclusions or
replacements. Zero timed slots. `graph/eval10/e-gate.json` SHA-256
`f7e67f00e5b0f8056808d45412de1d173c26657113980c9c47828a64006dace8`,
snapshot `76482539b31`. All eight locked MI300X gfx942 devices: 304 CUs,
SKU M3000100, 750 W, HIP runtime/driver 70226015, clocks under
`run.before,after`. No timestamps, samples, event or host durations. Four
patterns per arm (exact, identical rows, identical columns, general), two
poison initializations, replay and protected-axis checks (`tools/perfwave9/probe.patch:Arm::gate`,
`tools/perfwave9/trace.py:validate_gate,validate`). This is **not** a claim of
general numerical equivalence across two different reduction orders.

From the E2 CPU environment, `python3 -B -m eval10.gate stage NEW_DIR`,
copy the resulting committed snapshot to the primary pool, from its
project subdirectory `PYTHONPATH=tools python3 -B -m eval10.gate run RUN_DIR`.
Eight `orchestration/ptpool.sh run` children; all exited 0. CPU replay only:
`python3 -B -m eval10.gate audit "$HOME/pt-data/codex-eval10/blind2"`.
The exact 506 primaries and 52 replicas still need an independent published
forecast and a release receipt **and** all gates again at measurement.

## E4. Round 3 registration: Panel F [CPU only, no prices or labels]

**132 exact GA2 incumbents**, not 200. `graph/eval10/f-plan.json` SHA-256
`4d77ad449ad4261c356f0c9d05ceec95fb43efda1676af2f53f10810edb2a33c`.
No replacement on refusal. Same S → T edit. `tools/eval10/strata.py:history`
replays the C draw and the D and E exclusions, verifies P20 is contained in
A/B/C and closes aliases again (`tools/detaxis/registry.py:expand`). From
11,677 UIDs / 6,342 problems through C to **13,275 UIDs / 7,888 symbols /
7,106 main texts / 7,034 problems** through E. Match excludes on all four;
the exposure proof and source hashes are in `f-plan.json:history,releases`.
All 20,505 scoped records screened: 10,921 exposed, 75 non-static, 14
unsupported, 9,111 non-GA2, 384 eligible before shape restrictions.

| Disjoint stratum | Eligible exact keys | Bodies | Problems | Registered | New macro rows |
|---|---:|---:|---:|---:|---:|
| Batch > 1, 1 → 2 | 105 | 27 | 40 | 20 | 4 |
| Batch > 1, g > 1 → 1 | 0 | 0 | 0 | 0 | 0 |
| Batch 1, max dim > 65,536, 1 → 2 | 4,994 | 139 | 2,190 | 91 | 9 |
| Batch 1, max dim > 65,536, 2 → 1 | 402 | 27 | 187 | 21 | 4 |
| Unique, combined | 5,501 | 156 | 2,417 | 132 | 17 |

`strata.py:candidate,match,draw`: batch takes priority over dimension.
The first CPU screen using C's small allocation and alignment caps gave
only 43, all g=1. Before any launch, use all exact keys within actual
probe constraints: ≤128 MiB **logical** split workspace, ≤256 MiB padded
preference, ≤2³²−256 elements per input (including batch and headroom for
the fill grid), even K ≤65,536 and ≥2 DU, splits ≤8. See
`projects/hipblaslt/tensilelite/include/Tensile/ContractionTaskPredicates.hpp:WorkspaceCheck::operator()`
and `tools/steer8/regime.py:auto_gsu`. The 36 singleton M or N problems
have a vacuous identical-axis test on that side only. There are five new
typed macros, not 132. No change to E's population or estimand.

**Exhaustion certificate.** Each eligible UID and symbol maps to one body.
Maximize cardinality of a body × problem matching, then count of split
removals, then batch count, then sum of seeded 16-bit hashes. Each priority
outweighs all possible lower terms. `scipy.optimize.linear_sum_assignment`
on the full matrix, zero weight on missing edges. No substitution: an
edge here is one exact shipped problem paired with its own tuned kernel,
not a choice among kernels at dispatch. Reproduce as in E2, with
`python3 -B -m eval10.strata` under the S2 private device mask. No GPU.

**Decision, prior to F gates.** Follow steering `2b858d0005d:notes/claude-steer-10.md:S1.1`:
E must be settled by 20:30 PST but its outcome does not choose F. Require
steering and peer freeze before E labels; no gfx950 work. Request
`graph/ga3-10/held-f.json`, E2 format with methods stock/ext/F0/Fp/F1/F2/zero.
Primary F2 minus F0, E1 procedure with seed **10031**. Fp minus F0 and
F2 minus Fp secondary. Replicas by E1 with salt `pw10-F-replicate:` per
stratum × split direction. Report both split cells and all nonempty strata;
empty cells have no evidence and cannot pass. No repetition pooling.

## E5. Panel F packet proof [CPU, no forecasts or dispatches]

`tools/eval10/build.sh DIR` prepares the P12 harness with the F-only
`strided.patch`. `Problem::GEMM_Strides`, hipBLASLt batch count and
offsets, fill, exact reference, axis comparison within each instance,
and replay now cover the **actual** strided batch. Input seeds vary by
instance. `tools/perfwave9/protocol.py:inputs,validate` and
`schedule.py:command` check the count in the main and helper images and
refuse a batch > 1 on the single-instance wire format. No device-library
change. Pool CPU build and pack as in E2 (F build in `f-src`, capture six
digest lines from `bash build.sh build` in `~/pt-data/codex-eval10/f-build.log`;
use `--panel F` for both `eval10.panel` commands). `graph/eval10/f-jobs.json:build`
binds packer `5a68587bf31b…`, probe `2a3feae35b1f…` and the same host/runtime.
264 mains and 132 PostGSU helpers, **396** packets. SHA-256 of
`graph/eval10/f-packets.tsv` is `62df7d7405d817612b1cb5a022e8941ed6363b319d5bed6ac83c9d779126bf99`.
Replicas: 2 batch g=1, 10 large g=1, 3 large g>1. E jobs and admission
still replay byte-for-byte. Focused CPU tests (eval10 + perfwave9): 64
passed, Ruff clean. No F timing or labels.

**Builder interface update.** Accept the additional Fp arm for E per
`3dbf6bfcbbd:sessions/codex-ga3-10/STATUS.md`: stock/ext/F0/Fp/F1/F2/F2+GA3/zero.
F omits F2+GA3. E1 and E4 primaries unchanged. For F use the strided
version of `protocol.py:bind` in this commit, `resolve=eval10.panel.strict`.

## E6. Panel F admission [observed, untimed]

`71433c1df17`, E3 commands adding `--panel F` at each step, audit from
`~/pt-data/codex-eval10/f-blind1`. Two locked primary MI300X devices (6–7),
750 W, M3000100, gfx942 / 304 CUs, HIP 70226015 runtime and driver; clocks
in `graph/eval10/f-gate.json:run.before,after`. Both workers exited 0.
All **132/132** identities including 20 strided batches, 264 arms,
**1,056/1,056** pattern checks passed. No refusal or replacement, zero timed
slots. Admission SHA-256 `eef5bd48ea04eeba3a9a85303c321d4598e73f9d883eb8349ed7b22a6cab9462`.
This is a correctness screen under the E3 limitations, not a release.

## E7. S9.3/S9.4 scored on exposed C [CPU replay, not new evidence]

S4 accepted. F has passed blind admission. **Untimed only** until the
simultaneous peer publication. Exercise the worker on the existing C
transcripts, not a fresh timed GPU job unless steering explicitly allows it.

`tools/eval10/score.py:calibration,observations,resolve,audit_method,paired`
uses C's original 512 first passes, 52 hash repeats and strict projection
(`747badb1544:graph/perfwave9/c-C.json,c-jobs.json`,
`02e0037825b:graph/perfwave9/c-strict-projection.json`). C has 360 ST pairs
and 152 physical AG aliases registered as strict. E and F allow **only** ST.
`python3 -B -m eval10.score C` replays `graph/eval10/c-calibration.json`.
Original seed 9315, F2 minus F0 **−.026655 [−.070780, +.006166]**: no
change to C's failed primary. Median strict-pair drift .656%, p90 3.072%.
512 clear the mirror and leave-one-out floors; the two-run rule removes
all four below 3%. F2 signs **498/508** next to gain precision **0/9**
(eight losses, one unresolved). C is exposed and cannot qualify an edit.
11 focused tests and Ruff passed, including strict thresholds, sign and
precision denominators, empty-cell refusal, and the C paired interval.

## E8. Worker rehearsal and final arm list [CPU only]

`PYTHONPATH=tools python3 -B -m eval10.rehearse` under S2. Revalidated the
exposed C2 archive against `747badb1544:graph/perfwave9/c-C.json` (SHA-256
`390730ef997e85dce9da5bc5ab9f5e633fe8935ae19ea6d72d610b33204f1728`).
Replayed the timed dispatch path on eight CPU threads, substituting the
archived stdout at the subprocess boundary. All **49** batch manifests
match except rehearsal timestamps: 512 primaries, 52 repeats, none before
all eight primary markers. This exercises `tools/perfwave9/worker.py:dispatch,batch`
and `tools/perfwave9/trace.py:collect`, not a new pool run, hardware lock
test, or latency claim. Focused pytest on eval10 + perfwave9: 68 passed;
Ruff clean. No E/F timing, pricing, or labels.

**Pre-freeze amendment.** Per `6328c08d8d0:notes/claude-steer-10.md:S5`
and `bc029cffa86:notes/codex-ga3-10.md:§5`, take the extra **F2+M** arm
on F as secondary. This is the same proposed grid-refill term as E's
F2+GA3. F primary remains F2 minus F0, seed 10031, all 132, **including**
the 50 outside R17 service support (native fallback, no drops). E primary
unchanged. `tools/eval10/score.py:METHODS,PRIMARY,paired`.

**S7, decided before forecasting** (`915cca16569:notes/claude-steer-10.md:S7`).
Key secondary, reported next to each primary: isolate the new weight by
comparing F2+GA3 against F2 on E, F2+M against F2 on F. Same difference
of medians, same 10,000 paired draws and panel seed. Also repeat the test
within each exact cell in plan order, resetting to the panel seed. Negative
upper bound required. No test on an empty cell. These are secondary,
unadjusted, and do not change either primary or bypass S9.4.

## E9. Release controls [implemented pre-freeze, no timings]

`tools/eval10/release.py:publication,joint` requires a live fetch, matching
origin tip, ancestor proof, and the shared reflog's actual **update by push**.
Rejected the negative control `1d85937ff19` (calibration only, no joint
forecast). Require the exact signed-off arm order, endpoints, IDs, primary,
plan, packets, both ptq digests and pinned refill weight. Independently check
the arithmetic at both endpoints, including incremental cohort count using
the registered `recipe.size.CUOccupancy` (`tools/eval10/release.py:check_cycles`).
No fitting, suffix parsing, or choosing from predicted alternatives.
`tools/eval10/timed.py:stage,check,run` uses the P12 snapshot and worker:
recheck committed inputs, peer blobs and freezes after staging, before
the controller, and within `ptq timed` under each `ptpool.sh` device lock.
Only the E release is actionable first; require the same peer publication
and a published E score by 20:30 PST to release F. `tools/eval10/audit.py`
checks both barriers, process brackets, telemetry and ordering even at
the earliest possible launch in the pool-clock bracket. Each new session
must have its own empty stage ledger and directory.

Focused pytest: 74 passed; Ruff clean. `unshare -rm` hides the HIP device
but directs Git's SSH child to the wrong identity. For CPU work involving
Git transport, use `unshare -mc --keep-caps sh -c 'mount --bind /dev/null
/dev/dxg && exec "$@"' sh ...` instead: same private device mask, maps
current user to self. Verified the mask by device ID before the origin
control. Plain S2 invocation for smoke.

**Fallback verification.** `tools/eval10/release.py:native_fallback` checks
all 132 serialized helpers against `117f0c31d76:graph/busyrate9/post-rates.json:slots`.
Require matching symbol digest, grid `ceil(elements/1024)`, width 256,
length inside calibration and batch 1. Independently obtain 82 supported,
50 outside including all 20 multi-batch. On those 50 require F1=F0 and
F2=Fp at both endpoints. Their descriptive cut cannot qualify S9.4.
Smoke on the E9 worker: 31 suites, 768 tests passed in 123 s. Follow-up
fallback tests: 17/17 focused tests, Ruff and transfer shell syntax clean.
`tools/eval10/transfer.sh` stages the attested commit in a new directory,
brackets the pool clock, detaches the controller and retrieves finished
logs separately. No GPU needed to stage or score.

**R15 (17:07 PST), prior to release.** Retain every case but quarantine
the whole panel before scoring if any arm's four pattern records change
from blind to primary or repeat. Check raw records even if the audit
summary claims zero changes. `tools/eval10/report.py:check_gates`, tested
by `tools/eval10/test_eval10.py:test_reproducible_fingerprint_drift_quarantines_entire_panel`
with matching within-run checksum trials but a changed fingerprint across
runs. No S-vs-T comparison required. Cross-run fingerprints sample every
256th element (`tools/perfwave9/probe.patch:compare`), not a full-output
hash, distinct from the within-run bitwise replay. 18 focused tests passed.

**Builder contract before launch.** `c69c937604a:tools/ga3_10/forecast.py:primary,document`
requests the primary contrast per cell too. Report both contrasts per
cell with the panel seed reset; only the full-panel primary decides the
confirmatory test. `tools/eval10/score.py:held_test`. Check all six adapter
digests against that pre-price code, the inherited reference engines and
profiles against `1d39f7aea2a:graph/busyrate9/held-c.json`, and both
component streams against the corresponding forecast. Verify by construction
that the packet digests, unchanged-clock originals, substituted-service
totals, refill addend and final signed deltas agree. `tools/eval10/release.py:components,check_bill,check_cycles,project`.
19 focused tests including missing launch, changed service and failed
primary alongside a passed secondary; Ruff clean.

## E10. One F ranking refusal [pre-release, no labels]

**S9/D8** (`f7352aa5d95:notes/claude-steer-10.md:S9`) accepts the
builder's proposed handling (`bcdc65495f4:notes/codex-ga3-10.md:§8`).
The builder reports F's stock subprocess refused before returning any
forecast; no E price attempted. Independently checked both registrations
with `tools/eval10/release.py:stock_refusals` and `tools/graph_origami/backend.py:cache_hint`:
only `pw10-8098acbaa57f1c63` carries a nonzero A/B hint (`nonTemporalB=4`).
Both K=256 and tile K=32 divide into whole 128-byte lines at 32 bits,
but neither 128/64 nor 64/128 exceeds 5. `e10dc9621408:shared/origami/src/origami/gemm.cpp:725–741,3430–3433`
therefore refuses **both** endpoints before pricing. This is not a
kernel failure. No recoding the hint, subtracting sentinels, inferring
a zero change or dropping this batch.

**Decision before timing.** Retain all 132 in both F contrasts. Require
explicit conditional cost after that filter for this incumbent only,
with native post at both clocks and no incremental resident cohort
(304→608 groups, capacity 608). Distinguish the full ladder from stock
alone on the other **131**; `tools/eval10/report.py:inputs` flags the
case, `tools/eval10/score.py:describe` reports `stock_only` separately
including coverage in each cell. No E exception. Recheck the builder's
actual adapter changes and both manifests before authorizing release.
Smoke before this amendment (`9d250672a1d`): 31 suites, 770 passed in
123 s. With the stock coverage guard: 20 focused tests, Ruff clean.

## E11. Joint publication verified; release E only [before timing]

**17:25:06 PST, December 17, 2026.** Live fetch and `ls-remote` agreed on
`c7a432d1b9e7c1120aebcb9a1be180858bd02698`, committed 17:24:07, shared
tracking reflog `update by push` **17:24:12 PST**. Both forecasts newly
added, both ptq seals match, builder closed both forecasts (§9). Digests:

| File | SHA-256 |
|---|---|
| `graph/ga3-10/held-e.json` at peer | `fc36e58af93fede2b73b8591dcad06e1275f7bf752769162d97530fc8c960d49` |
| `graph/ga3-10/held-f.json` at peer | `bdd9ae3ff1827d43412f96bfb82a16b69b23302b5021fd15c6c15add08e1dc1e` |
| `graph/eval10/e-release.json` | `e61538851a345ef47d18a2e9946b982b7f1c5e37c59a5441159a747744298b4e` |

`tools/eval10/release.py:joint,reference_files,components,project,check_bill,check_refusals`
verified both projections: 638 bodies, 1,276 endpoints. Compared actual
Git blobs for 15 inherited sources, four profiles, graph and constants,
eight adapter digests against `948a98dee79`, and the identical refill
weight at `1d85937ff19`. Both clocks carry the same replacement service;
only inline credit can vary with the clock. No replacement on an unsplit
arm or on the 50 F fallbacks. Checked F's one exception against the two
stock `DBL_MAX` flags, conditional source, library hashes and matching
binary digests on S and T (`948a98dee79:tools/ga3_10/conditional.py:costs`).
All E stock arms admitted. 23 focused tests passed; Ruff clean.

E2 environment under the E9 Git-capable device mask, then ptq outside it:
`python3 -B -m eval10.release E --issue c7a432d1b9e` and
`orchestration/bin/ptq freeze graph/eval10/e-release.json`. Commit and push
before `tools/eval10/transfer.sh launch E 1`. F remains locked until E is
scored and published. No measurements in this receipt.

## E12. Panel E [measured, December 17; primary failed]

**S11/D9 acknowledged.** `ccb1fd67415` reached origin 17:26:02 PST,
before the earliest batch (17:26:58.179–58.413 PST). 506 strict GA3
primaries and 52 separate repeats. `graph/eval10/e-trace.json`:
eight zero exits, 4,464 pattern checks, no fingerprint drift, no drops.
The first repeat followed all primary markers by 101 ms. All eight
M3000100 gfx942 devices, 750 W, HIP 70226015 runtime/driver; clocks
in `start.before,end.after,ledger`. Dispatch to end 60.007 s, 17.17%
idle by direct 100 ms sampling. Coarser ptq 61.49 s / 10.43% idle,
12 missed pool samples; use direct telemetry for utilization.

`graph/eval10/e-score.json:inference,key_secondary,cells` (10,000
paired draws, seed 10030): F2+GA3 minus F0 **+.051852 [+.032726,
+.067245]**, failed. Refill vs F2 **−.011928 [−.025466, −.006604]**,
passed, secondary. F2+GA3 signs **491/499**, gain precision **1/9**,
versus always slower **495/499**. No S9.4 cell. No dispatch change.
Raw slots, first-pass and repeat labels, and graph paths are linked by
`graph/edits/codex-eval10-e.json`. Release F independently of this result.

## E13. F release and S12 [before F timing]

**S11/D9.** E labels and score `ecc2b513b9b` on origin **17:29:41 PST**.
Rechecked the same peer commit, ancestry, both unchanged forecast files,
ptq digests and both component streams. E11 commands with F in place of E.
`graph/eval10/f-release.json` SHA-256
`2ec4a453e5d05f61cbc4c62ca8e65fbe46308e11d11ccb5a6c7b041b34dcff48`.
132 GA2, including the conditional batch; 15 fresh-process repeats after
all primaries. F2 vs F0 primary, F2+M vs F2 key secondary, seed 10031.

**S12 accepted.** Add the restricted refill comparison only where the
two frozen forecasts differ. Rechecked directly from both release files
without loading labels: all 103 E and 84 F (11 batch, 73 large) are 1 → 2.
Removals: M not exercised, zero by construction. This withdraws the
transfer expectation from forced splits, not the original comparison.
The subset was defined from predictions by the builder and steering
before E labels were published (steering 17:29:22, after the evaluator's
local 17:28:10 score); not a new primary. Preserve the original all-row
and cell scores. E-release smoke: 31 suites, 774 passed in 125 s.

## E14. Panel F [measured; primary failed]

`96010590473` on origin 17:30:50 PST before the first batch bracket
17:31:02.597–02.825 PST. `graph/eval10/f-trace.json`: all eight locked
M3000100 gfx942, 750 W, HIP runtime/driver 70226015, clocks at
`start.before,end.after,ledger`. 132 primaries, 15 repeats starting 107 ms
after all primary markers. 1,176 pattern checks, no exclusions, zero
fingerprint changes. Dispatch to end 28.998 s / 18.46% idle, ptq 30.61 s
/ 15.35% idle (six missed pool samples). All locks released.

`graph/eval10/f-score.json:inference,key_secondary,cells` (10,000 paired
draws, seed 10031): **F2 minus F0 +.025116 [+.008922, +.046953]**,
failed. F2+M minus F2 **−.004706 [−.017244, +.010028]**, inconclusive.
F2 signs **110/118**, gain precision **0/10**, always slower **117/118**.
No S9.4 cell. D's magnitude result did not transfer to these new strata.
`graph/edits/codex-eval10-f.json` links both endpoint costs and labels.

**S12 restricted, defined from predictions before labels reached steering.**
`tools/eval10/score.py:held_test`, same seeds and 10,000 paired draws on
the E13 support: E 103, **−.075838 [−.116684, −.003289]**; F 84,
**−.007360 [−.026028, +.010851]**. These test additions only. The builder
published the support proof `3fc0d815d7b` at 17:28:42, before E labels
reached origin but after local E scoring.

## E15. S13/D11: one fresh confirmation [decision before drawing G]

E's **post hoc** pressure-only contrast Fp minus F0 was −.05804
[−.06845, −.04546] (`e-score.json:contrasts`). Keep the failed primary.
One new GA3 test: run the same E-like strict edits on fresh bodies,
**Fp minus F0** primary, seed 10032, 10,000 paired draws, E1 decision rule.
Up to 128 per exact cell, exhausting honest supply through F. Separate
secondary cells: force 1 → 4 and 1 → 8 on other eligible natural-one
bodies, not in the primary. Refill contrasts on price movers only, same
seed, by intervention. No G price or label used for selection. Plan to
keep the E packet and job schema, one ST pair per body, under
`graph/eval10/g-{plan.json,packets.tsv,jobs.json,gate.json}`.

**Registration G, CPU only.** `tools/eval10/confirmation.py:history,pools,draw`:
13,482 UIDs, 8,020 symbols, 7,238 bodies, 7,166 problems excluded after
closing F aliases. 20,505 scoped records, 9,111 GA3 schedules before shape
filters. Revisit exact shipped keys individually under C's shape, memory
and synchronization caps (`tools/perfwave9/panel.py:candidates`), not C's
bucket-thinned stream, which exhausted g8 on E. No nonzero A/B hints,
only 128/256 threads and supported matrix instructions (15 keys outside
the model across the requested splits). No new choice of kernel per key.

* **500 primary**, plan order GA3/g1, g2, g4, g8: 128, 128, 128, **116**.
  All 519 remaining g8 keys, 128 bodies, 397 problems. Maximum body ×
  problem matching gives 116 (`strata.py:match`), before any other cell.
  Then take minimum seeded ID per UID, size class, multi-start bit and
  exact intervention. Use `panel_d.py:continue_draw`, scarce cells first
  with earlier panel counts. Seed 9421018, not the inference seed.
* **256 secondary**, two distinct cells `GA3/forced4`, `GA3/forced8`, 128
  each after primary exclusion. `confirmation.py:intervention` requires
  **extra resident cohorts**, logical workspace ≤128 MiB, padded ≤256 MiB,
  K ≥ 32 × parts and ceil(K/DU) ≥ parts. Checked serialized split predicate
  for all 756 via `tools/perfwave9/inline.py:validate_limits`. One ST pair
  per body across the entire panel, never reuse one body for two cells.

`graph/eval10/g-plan.json` SHA-256
`0d18144c327e14ece19a30585dc3e2d54aa8bfe58b648c4cb1e60e84cb6bbcb2`.
`graph/eval10/g-packets.tsv` SHA-256
`327f920f1057bec8bdeefbeebb2ca169bc72c5a3fec7d81533839745a224a73d`.
E2 CPU environment, `python3 -B -m eval10.confirmation`; same E2 packer
under `ptpool.sh nogpu`. `panel.py:pack_input,strict,bind` verified 1,512
main packets. `stratum=primary` marks the only primary population;
`forced4,forced8` are never pooled into it. Three CPU tests passed.

**Before admission.** `6f3734fd332`, E2 jobs command with `--panel G`:
`graph/eval10/g-jobs.json` SHA-256
`93371e3ccaa2920a74ff1900240d78e4ac15f53845fabe4b98576d49904ab89a`.
E1 protocol with salt `pw10-G-replicate:`, 13/13/13/12 repeats for the
primary cells, 13/13 forced. The 77 repeats measure one G-session drift
floor, leaving out the current UID. S9.4 uses each exact cell. Accept
the pure Fp+M composition per `f398abdc99b:notes/codex-ga3-10.md:§12`:
stock/ext/F0/Fp/F1/F2/F2+GA3/Fp+M/zero. Key secondaries on price movers
in the primary population and each forced cell separately. Verify both
addends against the same occupancy, group count and frozen weight.
E/F jobs reproduced; original E/F releases verify against their measured
commits and cannot be restaged by `tools/eval10/timed.py:stage`. 28 CPU
tests passed, Ruff clean. No G pricing or timing.

## E16. G blind admission [observed, untimed]

**756/756**, 1,512 arms, 6,048 pattern checks, no refusals or replacements.
`0018b948a8e`, E3 commands with `--panel G` at each step. Same host,
probe and images as E for the releases used. `graph/eval10/g-gate.json`
SHA-256 `52362dbc38caa116c08d501bd18d7f31a10fffd76b32db06cbb1f55204b9faa7`.
All eight locked MI300X gfx942, M3000100, 750 W, 304 CUs, runtime/driver
70226015, clocks in `run.before,after`, all exit codes zero. No durations
or timed slots. This admission does not release G.

## E17. G release [verified before timing]

`31ce5fd73170eb2ec21ff6cf49c31b7e9010411b` committed 17:47:36,
on origin **17:47:41 PST**, live fetch, tip, ancestry and shared push
event verified 17:48:11. `graph/ga3-10/held-g.json` SHA-256
`edb5d0781151b9bc6965523bcb6106be5f191e1f76151d54e713e4288efbf02a`.
The peer ptq registry matches. `tools/eval10/release.py:confirmation,project,check_cycles`
binds `7e93a8b066e` to `fd1a4fa51f3:graph/ga3-10/g-admission.json`,
unchanged E adapter and profiles, and the separately pinned wrapper
`c17c3c60cfd:tools/ga3_10/confirm.py:compose`. All 1,512 endpoint
increments recomputed exactly from the same cohort count, occupancy
and 3.7158 µs weight (rounded here only) on both Fp and F2. **113/500**
primary rows move, 128/128 in each forced cell. Registered arms as in
E15. `score.py:confirmation_population,restricted,evaluate` forbids
forced rows in the primary, resets seed 10032 on each contrast and
reports zero support separately from a failed test.

The builder discloses seeing the qualitative F verdict in a status
line while preparing G (`c17c3c60cfd:notes/codex-ga3-10.md:§12`), not
G labels. F was already frozen, measured and released. G is blind to
its own outcomes, not to prior panels. No change to E's pricing code.

E11 release commands with `G --issue 31ce5fd7317` and
`graph/eval10/g-release.json` SHA-256
`6dd5ca220b78d6ff6d64ed5463a9ae6b984debbb9a2f8a608c59f98049c439d5`.
Push before stage and first launch. 89 tests (eval10 and perfwave9),
Ruff, shell syntax, C calibration, E/F public score and seal replay passed.

## E18. Panel G [measured; pressure-only confirmation passed]

`36450bb0f45` on origin **17:49:28 PST**, first timed batch bracket
17:50:18.013–18.220 PST. `graph/eval10/g-trace.json`: 756 first passes,
77 separate same-device repeats starting 100 ms after the last primary
marker, 6,664 clean checks, zero fingerprint changes, no exclusions.
Eight locked MI300X gfx942, 750 W, M3000100, 304 CUs, HIP 70226015
runtime/driver; clocks under `start.before,end.after,ledger`. 93.508 s
dispatch to end / 14.28% idle; coarser ptq 95.14 s / 6.59% idle with
20 missed pool samples. All eight locks free after G.

**Primary, E-like 500 only: Fp .13440 vs F0 .19578, difference
−.061385 [−.072743, −.046488], passed.** The pressure clock on the
native bill improves magnitude, not enough to authorize a split edit.
Fp signs **477/485**, gain precision **5/14** (three losses and six
unresolved), always slower **475/485**. **No S9.4 pass** in any cell.
`graph/eval10/g-score.json:inference,summaries.primary,cells`, seed 10032.

| G, paired median absolute log error difference | n | Fp − F0 (cell secondary) | F2+GA3 − F2 on movers | Fp+M − Fp on movers |
|---|---:|---|---|---|
| 1 → 2 | 128 (113 move) | −.01700 [−.03537, −.00647] | −.00453 [−.00750, +.00106] | +.00914 [+.00302, +.01962] |
| 2 → 1 | 128 | −.05471 [−.09038, −.02471] | M not exercised | M not exercised |
| 4 → 1 | 128 | −.22626 [−.25803, −.19291] | M not exercised | M not exercised |
| 8 → 1 | 116 | −.14970 [−.19001, −.09516] | M not exercised | M not exercised |
| Forced 1 → 4 | 128 | −.04255 [−.05445, −.00043] | −.22597 [−.25577, −.15574] | +.05279 [+.01712, +.08461] |
| Forced 1 → 8 | 128 | −.03778 [−.09237, −.01077] | −.25149 [−.33234, −.17278] | +.06131 [+.04135, +.08427] |

**Interpretation.** Same frozen charge, opposite effects on the error of
the two underlying models in the forced cells. This is evidence against
treating the charge as a universal additive fix. It does not establish
which physical cost is already covered by Fp. These are separate cells
on distinct incumbents, not a within-body 4 → 8 comparison. Per-body
forecasts, measurements and costs: `graph/edits/codex-eval10-g.json`.
S2 smoke at the release: 31 suites, 783 passed in 114 s.
