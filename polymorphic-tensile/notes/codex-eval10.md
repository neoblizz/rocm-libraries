# Phase 10: independent incumbent evaluation

Paths below are relative to `polymorphic-tensile/` unless they start with `projects/` or `shared/`.

**Verdict, December 17, 2026. Keep the incumbent split.** E and F
failed their prespecified magnitude tests (E12, E14). G confirmed a
different weight, pressure clock with native reduction (Fp), on 500
fresh GA3 incumbents: median absolute log error fell from .19578 to
.13440 (E18). On 1,000 further incumbents L confirmed the magnitude
gain, .18555 → .14911, but only 8/37 predicted wins resolved as wins.
L2 replicated this distinction on another 2,000: .23463 → .21210, just
5/28 wins. **No method qualified in any cell.** Across E/F/G/L/L2 we
tested 4,394 distinct incumbents from 26 logic files. See E19–E22 for
the earlier decisions, E23–E31 for L and E33–E38 for L2. The association
between added time and added workspace on L2 is descriptive, not an
independent prediction of speedup.

**Reading the five tests.** Each row below is a separate prespecified
contrast against F0, in median absolute log-error units, not a speedup.
G excludes its 256 forced-split secondary observations. Signs are hits
among resolved edits; gains are resolved wins among all predicted gains,
including unresolved calls. Sources: `graph/eval10/{e,f,g,l,l2}-score.json:inference,summaries`.

| Panel | n | Arm | Difference [95%] | Signs | Always slower | Gains | Magnitude |
|---|---:|---|---:|---:|---:|---:|---|
| E | 506 | F2+GA3 | +.05185 [+.03273, +.06724] | 491/499 | 495/499 | 1/9 | Fail |
| F | 132 | F2 | +.02512 [+.00892, +.04695] | 110/118 | 117/118 | 0/10 | Fail |
| G | 500 | Fp | −.06138 [−.07274, −.04649] | 477/485 | 475/485 | 5/14 | Pass |
| L | 1000 | Fp | −.03644 [−.04570, −.02673] | 950/983 | 963/983 | 8/37 | Pass |
| L2 | 2000 | Fp | −.02252 [−.02726, −.01649] | 1953/1986 | 1969/1986 | 5/28 | Pass |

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

## E19. Where the refill weight can be tested [S12 supplement]

`tools/eval10/refill.py:support,supplement` reconstructs the support from
the registered geometry and the two frozen prices **before reading labels**.
At split g, H(g) = ceil(tiles × g / (304 × CUOccupancy)). A price changes
exactly when H changes. All 378 E and 21 F removals have automatic GSU,
g × tiles ≤ 304 and H(S) = H(T) = 1. **M not exercised (0 by construction)**
in those cells; a zero difference is not a failed transfer test. No
observations at all for batch removals. `graph/edits/codex-eval10-s12.json`
records the case IDs in plan order, all-row results and restricted tests
with the original seeds. No revision of either released score. Timing of
the amendment matters: prediction-defined before E label **publication**,
after local E scoring, and before any F timing (E13–E14).

Each entry is a difference of median absolute log errors [95% paired
interval]. Negative favors the candidate. Cell tests are secondary.
The first comparison is E's F2+GA3 or F's F2 against F0. The last two
compare adding M to F2, first on the full cell, then only on changed
prices. Sources: `graph/eval10/{e,f}-score.json:cells` and the S12 record
at `measured_delta.{E,F}.by_cell`.

| Panel, edit | n | Candidate − F0 | With M − F2 | Restricted: n, with M − F2 |
|---|---:|---|---|---|
| E 1 → 2 | 128 | +.01596 [−.04522, +.04926] | −.06069 [−.09544, −.01814] | 103, −.07584 [−.11668, −.00329] |
| E 2 → 1 | 128 | −.06409 [−.08337, −.03020] | M not exercised | 0 |
| E 4 → 1 | 128 | −.07594 [−.11848, −.00728] | M not exercised | 0 |
| E 8 → 1 | 122 | +.14906 [+.08992, +.19872] | M not exercised | 0 |
| F batch 1 → 2 | 20 | +.05378 [−.00293, +.12736] | −.03414 [−.05031, +.00317] | 11, −.03424 [−.07420, −.01422] |
| F large 1 → 2 | 91 | +.02968 [+.00666, +.05322] | −.00087 [−.02063, +.01073] | 73, −.00173 [−.02775, +.01154] |
| F large 2 → 1 | 21 | −.04680 [−.18912, −.01210] | M not exercised | 0 |

**Interpretation.** The 11 batch additions do not establish a general
GA2 effect; the 84-row restricted interval crosses zero. On fresh G, the
113 comparable GA3 additions also have an inconclusive F2 refill result
(E18). The forced interventions on G establish that adding the *same*
weight can reduce error on F2 while increasing it on Fp. The observed
improvement is relative to a specific bill, not a speedup of the kernel.

## E20. Decision tables [measured]

`graph/eval10/{e,f,g}-score.json:summaries.{all,primary}.methods` and
`tools/eval10/score.py:audit_method,describe`. Error = median absolute log
error; ρ = Spearman rank correlation. Signs are hits / resolved. Gains are
resolved wins / **all** gain calls; >2 floors restricts that fraction to
calls above the E1 threshold. A dash means no calls or undefined rank.
The original stock and zero forecasts have no variation in the released
comparisons (`{e,f,g}-release.json:rows,methods`). F's 132-row stock
column includes the one conditional continuation after refusal (E10);
stock-only excludes it. The other F methods retain all 132. G here is
the 500-row primary, not the two forced interventions.

| Panel | Arm | Error | ρ | Signs | Gains | >2 floors |
|---|---|---:|---:|---:|---:|---:|
| E | stock | .61007 | — | 0/499 | — | — |
| E | ext | .23209 | .9227 | 495/499 | 2/7 | 2/5 |
| E | F0 | .19911 | .9274 | 495/499 | 2/7 | 2/5 |
| E | Fp | .14107 | .9342 | 495/499 | 2/9 | 2/8 |
| E | F1 | .32437 | .8463 | 491/499 | 1/9 | 1/9 |
| E | F2 | .26289 | .8623 | 491/499 | 1/9 | 1/9 |
| E | F2+GA3 | .25096 | .8875 | 491/499 | 1/9 | 1/9 |
| E | zero | .61007 | — | 0/499 | — | — |
| F | stock-only (131) | .16390 | — | 0/117 | — | — |
| F | stock + conditional | .16402 | — | 0/118 | — | — |
| F | ext | .11607 | .6022 | 112/118 | 0/8 | 0/7 |
| F | F0 | .11478 | .5802 | 111/118 | 0/9 | 0/8 |
| F | Fp | .12650 | .5458 | 110/118 | 0/10 | 0/9 |
| F | F1 | .12189 | .6330 | 112/118 | 0/8 | 0/7 |
| F | F2 | .13990 | .6137 | 110/118 | 0/10 | 0/9 |
| F | F2+M | .13519 | .6969 | 111/118 | 0/9 | 0/9 |
| F | zero | .16402 | — | 0/118 | — | — |
| G | stock | .39695 | — | 0/485 | — | — |
| G | ext | .22373 | .9463 | 473/485 | 2/12 | 2/11 |
| G | F0 | .19578 | .9508 | 473/485 | 2/12 | 2/11 |
| G | Fp | .13440 | .9540 | 477/485 | 5/14 | 3/12 |
| G | F1 | .29807 | .9381 | 474/485 | 1/8 | 1/8 |
| G | F2 | .20718 | .9420 | 475/485 | 2/10 | 2/9 |
| G | F2+GA3 | .20587 | .9482 | 475/485 | 2/10 | 2/9 |
| G | Fp+M | .14092 | .9538 | 477/485 | 5/14 | 3/12 |
| G | zero | .39695 | — | 0/485 | — | — |

**F decomposition.** Fp − F0 +.01171 [+.00141, +.03424]; F2 − Fp
+.01340 [−.00857, +.02851] (`f-score.json:contrasts`). The pressure-only
GA3 result is not a GA2 result. Under `summaries.R17_supported` (82),
F2 vs F0 error is .14316 vs .10171, signs 72/74 and gains 0/2 for F2.
On `native_fallback` (50), .13194 vs .13287, 38/44 and 0/8. Descriptive
only. Likewise on novel typed macros (`summaries.new_macro`): E (63)
.23544 vs .21002, 61/62 and 0/1; F (17) .10339 vs .10752, 13/15 and
0/1; G primary (36) .08913 vs .08913, 35/35 and no gain calls. Compare
each panel's primary candidate against F0, not a hindsight-selected arm.

**S9.4 by exact cell.** `graph/eval10/{e,f,g}-score.json:cells.*`.
Δ is the measured median latency change in percent (positive = slower),
not prediction error. Show E's F2+GA3, F's F2 and G's Fp, including the
forced cells separately. Max calls is the largest gain count of **any**
arm in the cell. Not one reaches 20. Full per-arm precision, strong calls
and `s94` decisions are in `cells.*.methods`; the separate F stock-only
denominator is in `cells.*.stock_only`. No precision pooling across cells.

| Cell | Δ % | Signs | Gains | Always slower signs | Max calls | S9.4 |
|---|---:|---:|---:|---:|---:|---|
| E 1 → 2 | +42.05 | 119/124 | 1/9 | 123/124 | 9 | No |
| E 2 → 1 | +35.49 | 123/125 | — | 123/125 | 4 | No |
| E 4 → 1 | +100.30 | 127/128 | — | 127/128 | 1 | No |
| E 8 → 1 | +306.13 | 122/122 | — | 122/122 | 0 | No |
| F batch 1 → 2 | +70.99 | 20/20 | — | 20/20 | 0 | No |
| F batch g > 1 → 1 | — | — | — | — | 0 | No data |
| F large 1 → 2 | +16.45 | 80/87 | 0/10 | 87/87 | 10 | No |
| F large 2 → 1 | +2.84 | 10/11 | — | 10/11 | 0 | No |
| G 1 → 2 | +10.29 | 121/121 | 2/6 | 119/121 | 10 | No |
| G 2 → 1 | +34.18 | 114/121 | 3/6 | 113/121 | 6 | No |
| G 4 → 1 | +102.02 | 127/127 | 0/1 | 127/127 | 1 | No |
| G 8 → 1 | +298.66 | 115/116 | 0/1 | 116/116 | 1 | No |
| G forced 1 → 4 | +162.33 | 123/128 | 0/4 | 127/128 | 8 | No |
| G forced 1 → 8 | +191.71 | 128/128 | — | 128/128 | 13 | No |

**Graph conclusion.** For this gfx942 GA3 regime, G supports using the
pressure clock on the native bill to predict magnitude. Its path is
`g-release.json:graph_paths.Fp` (L2 miss bytes per padded MFMA FLOP →
clock → compute → overlap → time). This is a performance weight, not a
new structural edge. `graph/edits/codex-eval10-{e,f,g,s12}.json` refers
to existing `graph/graph-v2.json:nodes,edges`; the pressure input is in
the backend path, not a `L2_MISS_BYTES` node in that graph. Leave the
split edit off. High sign accuracy on mostly slower edits would give a
misleading impression of the ability to identify wins. These panels
establish neither a portable refill correction nor cross-architecture
transfer. No product code, kernel selection or tuning change.

## E21. Noise and suite cost [measured]

`graph/eval10/{e,f,g}-score.json:noise,cells` and E1. Drift is the
absolute log-ratio difference mapped back to percent. Counts show
resolution using only the mirror gap, then adding the leave-one-out
drift floor, then imposing the two-run rule. The G noise audit uses
**all** 756 rows in its session; 485 of the 500 primary rows resolve.
The first pass of every body still enters its magnitude test.

| Panel | Repeats | Median / p90 drift | Mirror → floor → final | Below 3% confirmed / seen |
|---|---:|---:|---:|---:|
| E | 52 | .944% / 2.700% | 505 → 503 → 499 | 0/7 |
| F | 15 | .843% / 2.227% | 126 → 126 → 118 | 0/14 |
| G | 77 | .707% / 2.536% | 747 → 747 → 741 | 0/13 |

`tools/perfwave9/worker.py:pool`, `tools/perfwave9/trace.py:windows` and
`graph/eval10/{e,f,g}-trace.json:start,end,batches,windows,ledger`.
All eight direct preflight and post-run busy readings were zero for each
session. Idle below counts zero-busy device readings in the dispatch to
end interval, not 100% minus average busy. The raw `use.jsonl` streams
are bound by `windows.use_sha256`. Wall times do not include blind gates,
builds, publication, transfers or time between sessions.

| Panel | Batches | Pairs + repeats | Suite / incl. acquisition, s | Zero / sampled | Idle |
|---|---:|---:|---:|---:|---:|
| E | 52 | 506 + 52 | 60.007 / 63.433 | 805/4,688 | 17.17% |
| F | 24 | 132 + 15 | 28.998 / 32.073 | 418/2,264 | 18.46% |
| G | 70 | 756 + 77 | 93.508 / 96.956 | 1,043/7,304 | 14.28% |
| Resources only | 146 | 1,394 + 144 | 182.513 / 192.462 | 2,266/14,256 | 15.90% |

1,394 distinct first-pass UIDs, bodies and problems across the three
`*-labels.jsonl` files. 12,304 clean timed-suite pattern checks. No pooled
prediction score. For process context, `notes/codex-perfwave9.md:P18`
reported 17.18% and 615.19 s over eight different suites; workload and
pair counts differ, so this is not a throughput comparison.

The coarser `ptq` brackets showed all eight available at both ends of
each run. Of the periodic probes, 12/6/20 respectively failed with
`unknown KFD ownership` (`orchestration/ptpool.sh:probe`, private
`{e,f,g}-run1.log`, counts match `end.missed_pool_samples`). Cause not
inferred. No failed locked preflight in these timed sessions. All
direct samples have eight readings. Use the direct idle figures; do
not interpolate the failed probes or combine the two sampling methods.

## E22. Replay [CPU only]

From `polymorphic-tensile/` with this branch's Git history, use the
workstation S2 mask. `tools/eval10/report.py:inputs,publish` regenerates
labels, scores and edits from the published traces and receipts. All
three and the S12 supplement replayed byte-for-byte without `--write`.
`tools/eval10/timed.py:ARCHIVED,stage` pins all measurement snapshots
and rejects restaging. Do **not** relaunch these panels.

```sh
export PYTHONPATH=tools HIP_VISIBLE_DEVICES=-1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
masked() { unshare -rm sh -c 'mount --bind /dev/null /dev/dxg && exec "$@"' sh "$@"; }
for panel in E F G; do
    orchestration/bin/ptq check-frozen "graph/eval10/${panel,,}-release.json"
    masked python3 -B -m eval10.report "$panel"
done
masked python3 -B -m eval10.refill
masked python3 -B -m pytest -q -p no:cacheprovider tools/eval10 tools/perfwave9
masked orchestration/bin/ptgate smoke
```

For the independent transcript replay use the private data directory,
the E5 build digest log and the frozen peer objects reachable from
`origin/pt/codex-ga3-10`. `tools/eval10/audit.py:collect` rechecks the
receipts via `tools/eval10/release.py:validate`, then the pool ledger,
transcripts, metadata, ordering and clock brackets. The three blind
admissions and the three timed traces also replayed byte-for-byte.

```sh
data="$HOME/pt-data/codex-eval10"
masked python3 -B -m eval10.gate audit "$data/blind2" --panel E
masked python3 -B -m eval10.gate audit "$data/f-blind1" --panel F
masked python3 -B -m eval10.gate audit "$data/g-blind1" --panel G
for panel in E F G; do
    masked python3 -B -m eval10.audit "$panel" "$data/${panel,,}-run1"
done
```

92 focused tests passed and Ruff was clean. Masked smoke: 31 suites,
786 passed in 127 s. No changes to the forecast, registration or labels.

## E23. S17/D12 library coverage [decision before drawing L]

`68779f1ae36:notes/claude-steer-10.md:S17` extends this evaluation to
Panel L. Keep E1 strict S → T, one pair on the same incumbent: automatic
g → 1, or 1 → 2 at g = 1. No tuning. Exclude through G. Census the
gfx942 logic population, including CU variants but not measuring those.
Stratify the 304-CU scope by dtype × layout × macro-tile class × size
class; prioritize a first incumbent per file and stratum over repeats,
cap about 1,000 timed rows. Publish gaps with reasons even if untimed.

**Primary:** on all priced L incumbents, Fp minus F0, E1 procedure with
seed **10034**. Same nine frozen arms as G, no new weights. Secondaries
by GA mode × direction, dtype, layout and size class; repeat E1 floors
and decision audit. Publish registration, serialized packets and blind
gates before verifying the peer forecast and issuing a separate release.
No L timing unless the forecast is on origin by **19:50 PST**; all timing
must finish before **20:30 PST**, December 17. The builder's exposed-G
clock check is separate from this evaluation.

## E24. L source coverage and interface [CPU, no prices or GPU calls]

`graph/eval10/l-census.json`, SHA-256
`eae17b5b0b29272c542c3b98432d4c41208170c4fe94975b41b595d2287bbd55`.
`tools/eval10/census.py:census,inspect,reason,source_cells` checked each
Git blob against the pinned aquavanjaram tree. Of 859 files, **180 CU
variants** (20/38/64/80/152/228 CU: 32/21/20/70/7/30) are listed only.
Of 679 in `gfx942`, separate 195 FreeSize, 100 StreamK and 16 Experimental
files from 296 GridBased and 72 Equality files. The latter contain
**35,595,928** ExactLogic entries across 4,235 file × stratum cells.
No traffic weighting. `first_exact` gives a source witness, not an
incumbent launch or a claim of disjointness. Four exact entries in one
unsupported mixed-type Equality file have ambiguous solution indices;
the census records no UID or tile for those entries.

Classify by A/B/D types and transpose fields from `ProblemType`, never
kernel names (`projects/hipblaslt/tensilelite/rocisa/rocisa/include/enum.hpp:DataType`).
Macro class is area MT0 × MT1 ≤4,096 / ≤16,384 / larger. Use the nine
`tools/steer8/wave2_sample.py:size_class` bins for max(M,N) and K. First
unsupported reason among the 368: 8 not strided dense, 20 sparse or
swizzled, 226 operand/output type, 12 converted MFMA, 23 not XFloat32
math, 36 scale/auxiliary/amax/gradient ABI, 13 other epilogue ABI.
**30** reach serialized screening (629 source strata). This is not a
claim of 30 timed files, nor that other types are impossible to model.

E22 mask: `masked python3 -B -m eval10.census` and
`masked tools/eval10/equality.sh "$data/eqbias" "$HOME/pt-data/codex-splitcost/build-gfx942" 4`
on a new output directory. Reuse P1's 20 GridBased tables and add the
ten compatible Equality tables as **EqBias**. The first CPU build of nine
omitted the BF16 TN `BiasSB` file; its problem type matches, so rebuild
all ten before sampling. 95.39 s, 854 generated kernels, 20 helper objects;
1,096 serialized solutions, 2,095 keys. `tools/perfwave9/inventory.py:index_table,dense_equality`
verifies the release against source indices, UID inverse and ELF bodies.
The two XFloat32 TT keys have explicit leading dimensions in source;
verify all four dense strides before matching the four-field runtime keys.

**Builder interface fixed before L.** Same paths as G with `l-` prefix,
same strict ST. Use **F's strided wire format for every row** (also for
batch 1), and `protocol.bind(..., resolve=panel.strict)`. Use
`Equality` instead of `GridBased` for the source crosswalk **only** on
`release=EqBias`; the basename alone does not identify a logic file
(`tools/busyrate9/cohort.py:verify_logic` assumes GridBased). GA2 split 2
only, GA3 batch 1 and splits 2/4/8, no nonzero A/B hints. Require the same
MFMA and reducer support as the frozen adapter. One row per body; salt
`pw10-L-replicate:` per GA × direction (`GA2/g1`, `GA2/g>1`, `GA3/g1`,
`GA3/g>1`). No intervention substitutions or post-gate replacements.

## E25. Panel L registration [before admission or forecast]

**1,000 distinct incumbents, 26 logic files.** `tools/eval10/library.py:history`
continues E15 through G: 15,180 UIDs / 8,776 symbols / 7,994 bodies /
7,922 problems. Closing aliases with the additional ten Equality images
gives **15,522 / 8,776 / 7,996 / 7,922**. No overlap on these four axes,
within L or with prior exposure. `l-plan.json:history,releases,kernels`
binds each source, serialized table, image, UID, symbol and main text.

`library.py:schedule,candidate,screen,choose` cross-checks all 629 source
cells and all **6,130,048** exact keys in the compatible files. For every
file and stratum, `l-screen.json:files` records the count and a witness
for each first reason, including exposures. The E4 probe bounds and
640 MiB C allocation bound apply. E24 limits include zero A/B hints,
the registered matrix and workgroup sizes, MBSK method 0 and the split
predicates. These are pre-sampling support limits, not observed adapter
refusals. In particular an A/B hint is not proof of a stock refusal.

**394,452** eligible keys. Use all Equality options and a minimum seeded
hash per UID × stratum × direction in GridBased. Cover scarce files first,
then one per file × stratum, then round-robin, favoring the least represented
GA × direction. Seed 9421019, not the inference seed. **367/369** eligible
cells reached; both remaining singleton keys conflict with selected
problems. All **26/26 files with eligible keys** are represented (905
rows in 20 GridBased, 95 in six Equality). Four Equality files have no
eligible key. 402 typed macro geometries; only 40 rows are novel. Five
input/output pairs, all four layouts, all three macro classes, eight of
nine size classes (no small/longK). All selected rows are batch 1.

**Registered:** GA2 1 → 2: 57; GA3 1 → 2: 650, 2/4/8 → 1: 214/64/15.
No GA2 removal in L; do not report a transfer test there. E24 replica
counts 6/0/65/30, total **101**. Score E23 in plan order. For each
secondary grouping, use seed 10034 and the same paired procedure; no
multiple-comparison claim. Score S9.4 on GA × direction, and show the
input/output, layout, macro and size strata separately. A pooled result
never authorizes a narrower edit. No price, measurement or label in the
draw. A failed admission must be reported, never replaced by another key.

Rebuild E24, then `masked python3 -B -m eval10.library --index` to
regenerate the private EqBias index and replay the draw. F packer on
the pool under `ptpool.sh nogpu bash build.sh pack`, using E2 release
directories plus the hash-matched EqBias build. 2,000 normalized mains,
57 PostGSU helpers checked by `tools/perfwave9/protocol.py:bind,validate`.
Four library tests and Ruff passed. SHA-256 under `graph/eval10/`:

| Artifact | SHA-256 |
|---|---|
| `l-screen.json` | `9f2379c82552476178dcd56789e2c0c20f306bf163e698ae59b65a92eb55d421` |
| `l-plan.json` | `235a70a8a4e8c5b1511a22d079b28b75eecc1b91519cb2291d486eb82223733d` |
| `l-packets.tsv` | `0267fe4dd396521a3abd5cc80543ef077b07949979c5bdbd9af7b0ffb7cf4b1c` |

**Before gates.** `bc6bb46321d` contains the registration and packets.
`masked python3 -B -m eval10.panel jobs --panel L` verifies
`graph/eval10/l-jobs.json` SHA-256
`d5e8747f960bcdba2658ea93ac66d71b11b1f4f2d43db02f994ff69a2badb813`.
`tools/eval10/panel.py:strided_build,jobs` and `tools/perfwave9/schedule.py:helpers`
bind the F binaries, four exact releases and helper symbols. For L,
`tools/perfwave9/worker.py:runtime,batch` resolves the verified releases
in `l-src/inputs` next to the probe; no write to prior release directories.
CPU replay reproduced the L draw, screening counts, packer input and
each E/F/G job digest; 96 tests passed, Ruff clean.

## E26. L blind admission [correctness only]

`509a341a3b5`, E3 procedure with `--panel L`, private `l-blind1`.
All eight locked MI300X gfx942, M3000100, 304 CUs, cap 750 W, HIP
runtime/driver 70226015; clocks `graph/eval10/l-gate.json:run.before,after`.
**1,000/1,000** live incumbent identities, 2,000 strict arms, 8,000
successful pattern checks, all workers exited 0. No replacements, refusals,
timed slots or labels. E3 numerical limitations apply. Admission SHA-256
`05bd71e2dbfa25a1b43c63ba86f8a9a3b0f70e07f540a258254046652b56cc0b`.
This is not a release. Require the builder's separate origin freeze.

## E27. L PostGSU cross-check [verified before prices]

**Four of 57 GA2 helpers cover 512 elements per group**, not 256 or
1,024. `5ecc792883c:projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:generateOutputConversionCall`
uses 256 threads. For these strided types, with D = M × N × batch, the
vector width is 1 at D ≤ 2,048, else gcd(M,4). Require ceil(D/(256 × width))
groups in the serialized helper and check the actual batch and parts
words. The four width-2 cases in `graph/eval10/l-packets.tsv` are
`pw10-4957816912212ed2`, `pw10-0da5ab64b0ff51de`, `pw10-54e5233e8047951d`,
`pw10-95e474a1663eb37f`. Do not infer width from the symbol. The non-R17
256-element assumption in `948a98dee79:tools/ga3_10/roster.py:fallback`
held on F but would reject these four; the L wrapper needs the actual
geometry check. This changes no service model or price.

`tools/eval10/release.py:fallback_reasons` compares helper identity and
size to `graph/busyrate9/post-rates.json:slots`: 45 in range, eight
different helpers (four each at vector widths 1 and 2), four outside
the size range. Expect **12 native fallbacks**, not 12 drops (E9).
No nonzero A/B hints. E22 masked pytest on `test_library.py` plus the
F strided packet test: six passed, including a negative geometry test.

## E28. L score and timing controls [verified before L forecast]

`tools/eval10/score.py:evaluate,library_strata,restricted` implements E23
and E25. Include every first pass, even for unchanged or fallback prices.
GA × direction cells only for S9.4. Report Fp vs F0 marginally by input
type, input/output pair, layout, size and tile area class; the marginal
tables overlap, are unadjusted and cannot authorize a dispatch. Explicit
empty GA2 removal and small/longK rows have zero draws and no verdict.
Show GridBased/Equality and GA2 service scope descriptively. For G's two
refill compositions also report the prediction-only mover restriction:
from `graph/eval10/l-plan.json:rows,kernels` and E19's cohort formula,
**37 GA2 + 437 GA3 additions** change H, no removals
(`tools/eval10/test_library.py:test_l_full_plan_fixes_all_cells_and_refill_opportunities_before_costs`).
Not a new primary or a new weight.

`tools/eval10/panel.py:price_coverage` requires one explicit disposition
per ID, including file and full stratum, and separates native fallbacks
from unpriced rows. `tools/eval10/timed.py:forecast_cutoff,launch_window,clock_bounds,completion`
requires an on-origin L push by 19:50 PST, over 15 minutes left to start,
and a clock offset bounded inside ±120 s. `tools/eval10/transfer.sh` checks
the bracket before dispatch; `tools/perfwave9/worker.py:batch` caps the L
probe timeout at the remaining allowance less 120 s on the pool clock.
`tools/eval10/audit.py:collect` and `report.py:inputs` require even the
upper bound on completion before 20:30 PST. Prior releases and reports
replayed identically. E22 focused tests: 102 passed; Ruff and diff clean.

## E29. L independent release [verified before any L timing]

`f2f2d1aa58be24794de81e72d964e412ce9e2f55` committed 18:41:30 PST,
on origin **18:41:35**, first live verification 18:41:53, again at
18:43:49 at issue. `tools/eval10/release.py:publication,joint,project`
checked live tip, unique shared push event, ancestry, addition in one
commit and peer ptq freeze `graph/ga3-10/held-l.json` SHA-256
`b5dca6bdab45d14a108027b746854a87c8e91a9b780b857a8b8f15048558d273`.
`release.py:library,check_library_admission,components,check_cycles,check_bill`
checks `19e155a56da:graph/ga3-10/l-admission.json` against E25–27 and
pins that commit's `tools/ga3_10/library.py,library.sh`, the identical
G composition wrapper and E adapters. All 2,000 endpoints rechecked
against actual packet hashes, the service ladder and incremental
cohorts, including G's same increment on both F2 and Fp. Component
stream `graph/ga3-10/l-components.jsonl` SHA-256
`97b4641b325e3f5f8a9d3d792ceb2fcd66c72ee25c57e8da7027eb104c5d8013`.

**Coverage:** all **1,000 priced**, zero stock or other refusals, all
26 sampled files retained. `graph/eval10/l-coverage.json:rows` accounts
for each ID, file, stratum, GA × direction and disposition. E27's 12
native fallbacks match exactly; neither extrapolate the R17 service nor
remove them. SHA-256 `385bb4aee38f634abc4cb84d5969ee0a471287e038db0179714cfef51dde28eb`.
This is the sampled denominator after `l-census.json` and `l-screen.json`,
not complete support for the library.

In addition to E28's mover cut, `tools/eval10/score.py:library_refills`
retains both **all-row** refill contrasts and each cell version per
`19e155a56da:tools/ga3_10/library.py:secondaries`. E28 masked smoke: 31
suites, 796 passed in 129 s. Release build: 103 focused tests, Ruff,
shell syntax and diff checks passed. E11 commands with `L --issue
f2f2d1aa58b`; `ptq freeze graph/eval10/l-release.json` SHA-256
`8596b7d5539268db4d08d02b3ababf085f034d77d418bf2f54cd48e977cba81e`.
Require published receipt and all eight GPUs free before dispatch.

**Dispatch.** `fbc9545d2b8f33ecca1101dac8c70e192ee83a0c` on origin
**18:44:36 PST**, `ptq check-frozen` matched, `ptpool.sh gpus` returned
0–7. Builder's separate G clock run already ended (`8c1892d16f4:notes/codex-ga3-10.md:§16`).
`tools/eval10/transfer.sh launch L 1` checked the published snapshot;
eight locked ready markers in private `l-run1`. While active, compared
`l-coverage.json:rows` and `l-release.json:rows` against
`f2f2d1aa58b:graph/edits/codex-ga3-10-l-forecast.json:coverage`.
All 417 file × stratum × GA/direction counts agree, including packets,
endpoints and fallback reasons. Fp differs from F0 for 11/57 GA2 adds,
213/650 GA3 adds and 179/293 GA3 removals. F2 differs from Fp on the 45
in-profile GA2 and all 943 GA3; M changes 37/437/0 prices respectively.
Stock and zero both predict zero throughout. These are forecast facts,
not labels (`tools/eval10/test_library.py:test_public_l_coverage_binds_all_quotes_and_native_service_reasons`).

## E30. Panel L [measured; primary passed, no enablement]

`tools/eval10/transfer.sh fetch L 1`, then E22 masked `python3 -B -m
eval10.audit L "$data/l-run1" --write` and `python3 -B -m eval10.report L
--write`. Both replayed identically without `--write`. All eight MI300X
gfx942, M3000100, 304 CUs, 750 W; HIP runtime/driver 70226015;
`graph/eval10/l-trace.json:start.before,end.after,ledger` for clocks,
SKU and power readings. First batch **18:45:10.900–11.108 PST**, after
the E29 receipt. Finished **18:46:32.585–32.793**, well before 20:30.
Pool offset +53.300 ± .104 s to workstation. 87 batches, **1,000**
incumbents plus **101** same-device repeats after the primary barrier,
8,808 successful pattern checks, zero changed fingerprints, all codes
zero, all locks released. No dropped bodies or fallback exclusions.

**Fp minus F0** median absolute log error, E1 seed 10034: **.149111 vs
.185553**, difference **−.036442 [−.045701, −.026725]** on all 1,000.
`graph/eval10/l-score.json:inference,cells,summaries.all`. GA2 additions
tie at the median, 0 [−.006990, 0], no GA2 removal supply. GA3 additions
−.015053 [−.027702, −.004184]; GA3 removals −.058134 [−.077691, −.043480].
Fp sign hits **950/983** vs always-slower 963/983. Predicted gains **8/37**
(21 losses and eight unresolved), **7/29** above twice the drift floor.
All eight hits on removals. **No arm qualifies in any S9.4 cell.**
Keep the original split. An error reduction is not a kernel speedup.

**Secondary:** adding M to F2 helps, −.027094 [−.037302, −.018215],
while adding the same cost to Fp hurts, +.021282 [+.010399, +.029343].
On 474 changed prices only: −.120963 [−.147363, −.084538] and +.038284
[+.023272, +.056641] respectively. Automatic removals do not exercise
the term. `l-score.json:key_secondary,composition_secondary,restricted`.

**Noise and cost.** `l-score.json:noise,timing`, `l-trace.json:windows`.
Median / p90 repeat drift 1.101% / 3.599%; median within-run SD 3.194 pp.
987 mirror-resolved → 984 over the drift floor → 983 final. None of 15
under 3% resolved. Direct busy readings zero before and after. **81.794 s**,
**901/6,392 zero (14.10% idle)**; 85.380 s / 17.00% including acquisition.
The coarser ptq bracket (83.61 s / 7.73% idle) missed 22 probes with the
E21 ownership diagnostic; use the direct stream. E/F/G/L total resource
use **264.307 s**, 3,167/20,648 zero (**15.34% idle**); no pooling labels.

| Artifact | SHA-256 |
|---|---|
| `graph/eval10/l-trace.json` | `dae820d071936be5989a773e88c7cf675d3a5021dca18a32474aff8f7c65fbc4` |
| `graph/eval10/l-labels.jsonl` | `abb2c235c5f2603e7880e91722199dba3edf755b3bb2a3bc6b2046cf9f88858e` |
| `graph/eval10/l-score.json` | `ee7b151ec39f98d2ad9521801db3dbe903b58c690818df22a1596789f5472009` |
| `graph/edits/codex-eval10-l.json` | `e58b0575208d150d68a3955eec37f547624a3fb2103d5cb9587b376887c4493a` |

## E31. L decision tables and scope [measured unless noted]

`ed5c4b14b41:graph/eval10/l-score.json:summaries.all.methods`, same
definitions as E20. Strict stock is present on every row. The best
rank correlation does not identify the best magnitude forecast.

| Arm | Error | ρ | Signs | Gains | >2 floors |
|---|---:|---:|---:|---:|---:|
| stock | .44855 | — | 0/983 | — | — |
| ext | .20673 | .7736 | 951/983 | 7/34 | 6/25 |
| F0 | .18555 | .7866 | 952/983 | 7/33 | 6/26 |
| Fp | .14911 | .8088 | 950/983 | 8/37 | 7/29 |
| F1 | .28401 | .4971 | 920/983 | 1/53 | 0/42 |
| F2 | .26273 | .5366 | 921/983 | 1/52 | 0/42 |
| F2+GA3 | .23563 | .6476 | 921/983 | 1/52 | 0/42 |
| Fp+M | .17039 | .8196 | 950/983 | 8/37 | 7/29 |
| zero | .44855 | — | 0/983 | — | — |

**Decision cells** (`l-score.json:cells.*`). The only arm/cell pairs
reaching 20 predicted gains were F1, F2 and F2+GA3 on GA3 additions.
They achieved 0/48, 0/47 and 0/47 respectively. No threshold crossing
even on the most promising Fp cell (GA3 removals, 8/19, 7/16 strong).

| Cell | n | Median measured Δ % | Fp signs | Fp gains | Always slower signs | Max calls | S9.4 |
|---|---:|---:|---:|---:|---:|---:|---|
| GA2 1 → 2 | 57 | +67.36 | 51/57 | 0/6 | 57/57 | 6 | No |
| GA2 g → 1 | 0 | — | — | — | — | 0 | No data |
| GA3 1 → 2 | 650 | +69.05 | 637/642 | 0/12 | 642/642 | 48 | No |
| GA3 g → 1 | 293 | +39.20 | 262/284 | 8/19 | 264/284 | 19 | No |

**Refill caveat.** The overall Fp+M loss hides an opposite secondary on
the 57 GA2 additions (native service). Adding M to Fp there changes
median error by −.06997 [−.12320, −.00236]; on the 37 movers, −.05326
[−.14266, −.00342]. On GA3 additions those numbers are +.03826
[+.02597, +.04925] and +.05278 [+.03420, +.06678] (437 movers).
Adding M to F2 on all GA2 additions gives −.01729 [−.04464, +.01666];
on all GA3 additions −.06621 [−.08230, −.05093]. These unadjusted
secondaries are not a rule to swap methods by label. In particular,
the 57 GA2 edits are **all resolved slowdowns**. See
`l-score.json:cells.*.{key_secondary,composition_secondary,restricted}`.

**Marginals.** `l-score.json:strata.*`, Fp minus F0 median absolute log
error with the E28 paired interval. Δ is measured latency change (%),
not the difference in error. Each axis partitions the same 1,000 rows.
Inputs and input/output pairs are both shown. Never combine these rows
or qualify a decision by picking a favorable slice. For f32, Fp = F0 by
construction (E9, `l-release.json:rows`); a zero median contrast in
another slice need not mean all prices were identical.

| Axis | Stratum | n | Δ % | Fp − F0 [95%] | Fp signs | Fp gains |
|---|---|---:|---:|---:|---:|---:|
| Input | bf16 | 410 | +57.78 | −.05108 [−.06964, −.03177] | 387/403 | 5/19 |
| Input | f16 | 337 | +66.88 | −.04448 [−.05979, −.02119] | 319/330 | 3/13 |
| Input | f32 | 253 | +46.63 | 0 [0, 0] | 244/250 | 0/5 |
| Input/output | bf16/bf16 | 217 | +52.63 | −.04827 [−.07457, −.01903] | 203/215 | 4/13 |
| Input/output | bf16/f32 | 193 | +60.18 | −.05091 [−.07646, −.02558] | 184/188 | 1/6 |
| Input/output | f16/f16 | 155 | +68.15 | −.03485 [−.06340, −.00518] | 149/152 | 0/3 |
| Input/output | f16/f32 | 182 | +64.95 | −.04409 [−.06923, −.02084] | 170/178 | 3/10 |
| Input/output | f32/f32 | 253 | +46.63 | 0 [0, 0] | 244/250 | 0/5 |
| Layout | NN | 256 | +55.26 | −.04626 [−.07543, −.02089] | 237/246 | 2/10 |
| Layout | NT | 181 | +44.19 | −.01757 [−.02603, +.00621] | 171/180 | 4/9 |
| Layout | TN | 342 | +61.85 | −.04660 [−.06187, −.02910] | 331/339 | 2/10 |
| Layout | TT | 221 | +66.39 | −.03119 [−.04872, −.01165] | 211/218 | 0/8 |
| Tile | large | 308 | +53.54 | −.05109 [−.07975, −.03646] | 308/308 | — |
| Tile | medium | 310 | +58.09 | −.02707 [−.04034, −.00705] | 286/302 | 3/22 |
| Tile | small | 382 | +56.83 | +.00195 [−.00334, +.00383] | 356/373 | 5/15 |
| Size | large/longK | 145 | +31.04 | −.06315 [−.09887, −.03814] | 134/138 | 0/7 |
| Size | large/midK | 185 | +32.42 | −.01156 [−.02869, +.00134] | 159/176 | 4/15 |
| Size | large/shortK | 188 | +108.82 | 0 [−.01025, +.00725] | 187/188 | 0/1 |
| Size | medium/longK | 103 | +50.47 | −.06277 [−.08420, −.03036] | 103/103 | — |
| Size | medium/midK | 165 | +48.98 | −.01711 [−.04392, 0] | 158/164 | 1/6 |
| Size | medium/shortK | 176 | +112.79 | 0 [0, 0] | 173/176 | 0/3 |
| Size | small/longK | 0 | — | — | — | — |
| Size | small/midK | 9 | +24.94 | 0 [0, 0] | 9/9 | 3/3 |
| Size | small/shortK | 29 | +56.86 | 0 [0, 0] | 27/29 | 0/2 |

**External validity.** On the new Equality subset (95) Fp vs F0 errors
are .22660 vs .23521, gains 0/7. On GridBased (905), .14375 vs .18179,
8/30. On 40 novel typed macros, .26469 vs .26469, 0/3. Descriptive
only (`l-score.json:summaries`). The **26** files are 26/679 in the
full-device directory, 26/859 including CU variants, not a random or
traffic-weighted sample of production. The gate and the conclusions are
about these serialized incumbent edits at this cap, not other APIs,
architectures, other modes or the untested files in E24.

**Graph interpretation [inference].** As in G, the Fp backend path in
`graph/eval10/l-release.json:graph_paths.Fp` improves aggregate magnitude
on this GA3-heavy sample. This does not validate reproducing clock
*changes*: the separate exposed-G measurement reports a passed level
test but median predicted vs measured clock change −.98% vs +15.80%
(`8c1892d16f4:notes/codex-ga3-10.md:§16`). The actual recovery decision
in `graph/edits/codex-eval10-l.json:recovery.qualified_by_cell` is empty
in every cell. Do not modify any kernel, dispatch policy or weight here.

## E32. L seal and cumulative audit [verified]

E22 commands, now with L (`l-blind1`, `l-run1`), reproduced every
admission, receipt, trace, label file, score, edit, S12 supplement and
the exposed C score. Independently reshaping event slots into 8 × 4,
reversing the roles in odd blocks and taking median inner/outer or
outer/inner ratios reproduced all first-pass and replicate ratios. An
independent paired resample using `abs(log(predicted_ratio / observed_ratio))`
matched each primary difference and both bounds within 1e−12.
`tools/eval10/test_replay.py:test_measured_denominators_have_one_label_per_body_and_no_replica_pooling`
checks the four archives against their plans. E/F/G/L: **2,394 distinct
UIDs, bodies and problems**, 20 GridBased + six Equality logic files,
245 separate repeats, 233 batches, 21,112 timed-session pattern checks.
`tools/eval10/timed.py:ARCHIVED` now seals L too. 105 focused tests;
31 smoke suites, 799 passed in 116 s. Nine arms and 24 marginal rows
in E31 cross-checked against the JSON. Ruff, shell and diff checks clean.

## E33. S24/D14 replication contract [before L2 selection]

`f09093afab2:notes/claude-steer-10.md:S24` adds L2. Same fixed file
census, serialized screening, strict split, nine arms, F strided wire
and E1 procedure as L. Close all aliases and exclude through L. Use
the next disjoint incumbents, prioritizing least-covered GA × direction
and file × stratum across L and the growing draw. Target up to 2,000,
at least 1,000 if supply permits. Publish remaining support and any
shortfall; no replacement using prices or outcomes. Artifacts `l2-*`;
replica salt `pw10-L2-replicate:` per E24. Admission by 19:35 PST.
Require peer origin freeze by **19:55**, pushed evaluator receipt and
completion before **20:30** on December 17, 2026. No other timing.

**Primary** Fp minus F0 on all priced L2 first passes, 10,000 paired
draws, seed **10036**, 97.5th percentile < 0. L's secondaries with the
new seed. **Separate descriptive regularity**: all L2 1 → 2 rows in
plan order, both GA modes, no noise filter. For each, Δµs = T − S from
the two first-pass `median_us` values (`tools/splitx/score.py:paired`);
Δbytes = T − S of the two actual workspace allocations in the serialized
ST launch (`tools/perfwave9/trace.py:decode`). Spearman ρ(Δµs, Δbytes),
and alongside it ρ(Δµs, S µs). Recompute midranks in each of 10,000
paired row draws with replacement, restarting NumPy default_rng at
10036. Confirm only if the workspace correlation's 2.5th percentile
is strictly above .5. No confidence claim for a constant predictor.
This is not a graph-weight test, causal attribution or a tuning rule.

## E34. L2 registration [CPU; no price, timing or gate]

**Wire for the builder and reviewers.** Same strict L strided wire,
`l2-` prefix, **two-part registration** to keep each file under 5 MB.
`plan_sha256` is of `graph/eval10/l2-plan.json` **alone**. Read that
file and `graph/eval10/l2-kernels.json` at the same registration commit.
Check `sha(kernels_raw) == frame['kernels_sha256']`, then set
`frame['kernels'] = parse(kernels_raw)` before normal binding. Do not
hash the expanded frame (`tools/eval10/panel.py:attach_kernels,plan_digest`).
`frame['history']` extends L with `sha256['graph/eval10/l-plan.json']`,
`including_l` and `including_l_sha256`. Other interfaces as E24 and E33.

`tools/eval10/library.py:after_l,screen,next_incumbents,census_delta,draw`:
E22 mask, `python3 -B -m eval10.library --panel L2`. Same 859 files,
35,595,928 source keys, 30 compatible files and 6,130,048 screened keys
as E24–25; **source census delta zero**. After L: 17,462 UIDs / 9,779
symbols / 8,996 bodies / 8,922 problems. `l2-screen.json:delta_from_l`
gives all first-reason changes. Exposure is checked before schedule
and shape, so its increase is larger than the decrease in eligible keys.
211,882 eligible (−182,570), 245 eligible cells (−124), 24 files (−2).
Per cell see `files.*.{by_stratum,selected_l,eligible_delta,selected}`.

Keep L's candidate hash salt and first-screen rules. At each step,
prioritize the smallest cumulative L + current L2 count in GA × direction,
then file × stratum, then shortest remaining queue and ascending ID.
Exclude UID, body, symbol or problem collisions. **2,000 distinct rows**
in all 24 available files, 240/245 cells. 1,987 rows in 20 GridBased
files, 13 in four Equality files. All batch 1; 750 typed macros, 298
novel rows. GA2 additions 13, no GA2 removals; GA3 additions 1,561,
2/4/8 → 1: 321/88/17. Replicas **202** (2/157/43). E33 regularity sample
1,574 additions. Plan-only incremental cohorts on 3 GA2 and 1,308 GA3
additions. No inference from L outcomes.

E25 packer in `l-src` under `ptpool.sh nogpu bash build.sh pack`:
4,013 packets, 2,000 bound ST pairs. E27 helper check: 11 in range,
two outside profile, no stock hints. No substitution. Masked library
and replication tests: 15 passed, Ruff clean. SHA-256 under `graph/eval10/`:

| Artifact | SHA-256 |
|---|---|
| `l2-screen.json` | `f21fa1ffd986e87fed6eecbf88d7cff49169f795afd2b76c4c0d6b9771c64f36` |
| `l2-plan.json` | `81523268f90701c98f68f8b731122a33fdf1776ddf9636a51d70aa3d2ccec68a` |
| `l2-kernels.json` | `1220f8c61a7171c0112c38507bf6c72f5023ee0e88c78d578b4d7712a8d98231` |
| `l2-packets.tsv` | `f65e164d1100c4dc208d884792125c8b2df074e783733e505997cd514aafb7f1` |

`df5e1a39ac83846969d4a48d9759b4e17f923d6a` registration replayed
byte-for-byte. `tools/eval10/panel.py:plan,jobs` (`inputs` and `jobs`
with `--panel L2`, E22 mask) reproduced the pool packer input and bound
all 2,000 jobs, four L releases and 202 replicas. `graph/eval10/l2-jobs.json`
SHA-256 `2bf1165a7d14a96855792cc8d349840fec8b80bf1bbe25e3d5b0b670a19194ad`.
109 focused tests passed, Ruff clean. Use the identical L probe and
release directory for gates, not new builds or images.

## E35. L2 blind admission [correctness only]

`71679bda6fb9892d9b0760753d9eb928bcc09238`, E3 procedure, `--panel L2`,
private `l2-blind1`. All eight locked MI300X gfx942, M3000100, 304 CUs,
750 W, HIP runtime/driver 70226015, clocks in `graph/eval10/l2-gate.json:run`.
All **2,000/2,000** live identities, 4,000 strict arms and **16,000**
pattern checks passed. No refusals, replacements, timed slots, labels
or prices. E3 limitations apply. No device contention at preflight or
postflight and all locks released. Replay identical, gate SHA-256
`66afdf31680f68698d3176eabc26048e0a33f87dbf315cabe8a2e36c42fc479d`.
Not a release; require origin forecast and pushed receipt as in E33.

## E36. L2 receipt [verified before timing]

E35 on origin at `20c16969370` 19:07:19 PST. `tools/eval10/score.py:correlations,regularity`
implements E33. Synthetic checks include within-resample ties, constant
rank, both GA modes and exclusion of removals and repeats. On **exposed
L only**, 707 additions, the implementation reproduced the motivating
ρ values (.89417 workspace, .68130 base; `39742e0ad3c:notes/codex-ga3-10.md:§19`).
Not an L2 result. L's original release and score still replay exactly.
112 focused tests passed under the E22 mask; Ruff and shell syntax clean.

`8ed5a2d22f0:graph/ga3-10/l2-admission.json` SHA-256
`ef61e8102aea79a45ba55c5c07e748ff35b34f4c2a21f366d759331e8cc9facc`
matches E34–35. `tools/eval10/release.py:check_library_admission,library,project`
rejects a changed kernel directory and verifies all three publication
wrappers, the unchanged G and L adapter path, history through L, the
two-part registration, all nine arms and **4,000** endpoint bills.

Peer `8d626dcf891d90c11c74d9729397c5d671bde838` committed 19:11:54,
**pushed 19:11:59 PST**, live publication verified 19:13:10 and at
issue 19:13:38. `graph/ga3-10/held-l2.json` SHA-256
`f968832a12b828641625e00bbd7d1591240aed975756acd795e07701d0868c70`;
component stream `1712537f27f7f30b78328e8332c9697346795f0655322a131d990468d60c0165`.
All 2,000 priced, zero refusals; all 276 nonempty file × stratum ×
GA/direction counts agree with the peer's `graph/edits/codex-ga3-10-l2-forecast.json:coverage`.
The two out-of-profile helpers retain native service. In GA2 addition,
GA3 addition, GA3 removal order, Fp differs from F0 on 2/664/150; M
changes both F2 and Fp on 3/1,308/0. No price-based filtering.

E11 issue commands with `L2 --issue 8d626dcf891`, E28 timing checks with
the S24 peer deadline. `graph/eval10/l2-coverage.json` SHA-256
`015ec8039f7069801d74e50ea99c4d1c7cbc705e3ced0ecc58d1d376cd60e95f`;
`graph/eval10/l2-release.json` ptq freeze SHA-256
`6276a08c3dbf8a5a05876dfeb2ddcf0f8182d40d24f7489edf787e3daf047521`.
No L2 timing until this receipt is independently verified on origin.

**Dispatch.** `d2cd32de53a9eb75551e4a09670fc9c3a98c1b15` committed
19:14:30, on origin **19:14:34 PST**, verified at stage 19:16:18.
`ptq check-frozen` matched E36; `ptpool.sh gpus` returned 0–7.
`tools/eval10/transfer.sh launch L2 1` checked the published snapshot;
all eight locked ready markers in private `l2-run1` by 19:16:36.

**Input audit, independent of timing.** All 4,000 per-arm workspace
requirements in `l2-jobs.json:jobs.*.command` match the corresponding
main packet's field 6 in `l2-packets.tsv`. The 1,574 additions have
833 distinct positive sizes (376,832–173,408,256 bytes); 964 (six GA2,
958 GA3) exceed 8 × M × N because of tile padding. E33 uses the arm's
required space, not unpadded output size, allocation traffic or the
probe's shared buffer maximum. See `tools/perfwave9/protocol.py:125-127`,
`tools/perfwave9/trace.py:decode` and `tools/eval10/test_replication.py:test_l2_workspace_uses_each_serialized_arm_not_unpadded_output_size`.
Eight replication tests passed with the E22 mask; Ruff clean.

## E37. Panel L2 [measured, December 17; primary passed, no enablement]

**Receipt → run → labels.** E30 commands with `L2` and `l2-run1`.
`graph/eval10/l2-trace.json:start.before,end.after,ledger,windows`:
eight locked MI300X gfx942, M3000100, 304 CUs, 750 W, HIP runtime/driver
70226015; clocks recorded at both ends and per worker. E36 release
preceded first batch **19:16:32.293–32.498 PST**. End **19:19:31.387–31.592**,
well before 20:30 (offset +53.340 ± .103 s to workstation). 129 batches,
2,000 first passes and 202 separate same-device repeats, first repeat
101 ms after the last primary marker. **17,616** pattern checks passed,
no within-arm fingerprint changes, drops or failed workers. All eight
GPUs available again. Both transcript audit and public report replayed
byte-for-byte without `--write`.

**Primary**, `graph/eval10/l2-score.json:inference,summaries.all,cells`.
All 2,000 priced rows, seed 10036, 10,000 paired draws. Median absolute
log error .212102 for Fp vs .234626 for F0, **−.022524 [−.027265,
−.016489]**. GA3 additions −.031887 [−.044820, −.024577]; GA3 removals
−.006822 [−.011731, −.002613]; GA2 additions 0 [0, 0] despite two price
changes. No GA2 removal support. Fp signs **1,953/1,986** vs always
slower **1,969/1,986**. Predicted gains **5/28** (21 losses and two
unresolved); **5/24** above twice the between-run floor. One success
on GA3 additions, four on removals. **No S9.4 pass for any method.**
`graph/edits/codex-eval10-l2.json:recovery.qualified_by_cell` is empty
in every cell. Better aggregate error does not justify changing GSU.

**Refill secondaries**, `l2-score.json:key_secondary,composition_secondary,restricted`.
Adding M to F2 helps: **−.032084 [−.039318, −.026075]**. Adding M to Fp
hurts: **+.017287 [+.012269, +.022748]**. On 1,311 changed prices only,
−.082091 [−.093006, −.067746] and +.028109 [+.021607, +.037700], respectively.
Automatic removals do not exercise M.

**S24 descriptive regularity confirmed**, `l2-score.json:regularity`.
On all 1,574 first-pass additions, ρ(Δµs, Δworkspace bytes) = **.901886
[.891266, .911225]**, lower bound > .5; ρ(Δµs, S µs) = **.600357
[.567943, .632542]**. Every one of 10,000 reranked paired draws defined
for both. Same protocol as E33, not the percentage-ratio statistic.
The rank association does not identify a cost per byte or separate
workspace effects from output size, tiling, reduction and other work.

**S9.3 and process**, `l2-score.json:noise,timing`, `l2-trace.json:windows`.
Median / p90 repeat drift .820% / 2.908%; median within-run SD 3.113 pp.
1,996 above mirror → 1,995 above combined floor → 1,986 resolved. None
of 12 below 3% qualified. Pre/post busy readings zero. Direct dispatch
to end **179.198 s**, **1,860/14,000 zero (13.29% idle)**, 182.897 s /
14.70% including acquisition. Coarser ptq bracket 181.22 s / 6.36% idle
with 38 missed probes matching E21's ownership diagnostic. Across five
timed sessions **443.505 s**, 5,027/34,648 zero (**14.51% idle**);
460.739 s / 17.07% with acquisition. Process totals only, not pooled
prediction or performance results.

| Artifact | SHA-256 |
|---|---|
| `graph/eval10/l2-trace.json` | `a48b7c7fe57027ab31f2b7ab3f3055487fe9ed5b29da504fdcc0eee0cf6b1d2b` |
| `graph/eval10/l2-labels.jsonl` | `7df487faafbd82bd43ee0ad6863c4585bb64a78eaf759a4a6226f2fc2d7de2dd` |
| `graph/eval10/l2-score.json` | `7852ee766f904c6a6a427291042f66a65c1f1eedeca77ce08a2dad64a012134a` |
| `graph/edits/codex-eval10-l2.json` | `e6d27e5145e68d0a4884f883637644607e2b2114e2bb15848b0df29215c35e8a` |

## E38. L2 decision tables and scope [measured unless noted]

`e34b4db03e0:graph/eval10/l2-score.json:summaries.all.methods`, E20
definitions. Fp has the smallest median absolute log error. Fp+M ranks
the deltas slightly better, but its larger error and the same low gain
precision do not support adding the charge to Fp.

| Arm | Error | ρ | Signs | Gains | >2 floors |
|---|---:|---:|---:|---:|---:|
| stock | .45048 | — | 0/1986 | — | — |
| ext | .26709 | .8450 | 1956/1986 | 5/25 | 5/22 |
| F0 | .23463 | .8525 | 1955/1986 | 5/26 | 5/23 |
| Fp | .21210 | .8615 | 1953/1986 | 5/28 | 5/24 |
| F1 | .26874 | .5585 | 1919/1986 | 1/55 | 1/51 |
| F2 | .27054 | .5646 | 1918/1986 | 1/56 | 1/51 |
| F2+GA3 | .23846 | .6609 | 1919/1986 | 1/55 | 1/51 |
| Fp+M | .22939 | .8698 | 1953/1986 | 5/28 | 5/24 |
| zero | .45048 | — | 0/1986 | — | — |

**Decision cells.** `l2-score.json:cells.*.methods`. Only **17** resolved
wins among 1,986 resolved edits: two GA3 additions and 15 GA3 removals.
Fp made fewer than 20 gain calls in every cell. Only F1, F2 and F2+GA3
on GA3 additions reached 20 calls, with **1/55, 1/55, 1/54** respectively.
This is why strong sign accuracy is not enough to turn on an edit.

| Cell | n | Median measured Δ % | Fp signs | Fp gains | Always slower signs | Max calls | S9.4 |
|---|---:|---:|---:|---:|---:|---:|---|
| GA2 1 → 2 | 13 | +95.75 | 13/13 | — | 13/13 | 0 | No |
| GA2 g → 1 | 0 | — | — | — | — | 0 | No data |
| GA3 1 → 2 | 1561 | +71.19 | 1539/1556 | 1/18 | 1554/1556 | 55 | No |
| GA3 g → 1 | 426 | +44.44 | 401/417 | 4/10 | 402/417 | 10 | No |

**Refill.** `l2-score.json:cells.*.{key_secondary,composition_secondary,restricted}`.
On all GA3 additions, M changes F2 error by −.06653 [−.07419, −.05291]
but Fp error by +.02557 [+.02006, +.03428]. On the 1,308 movers, these
are −.08203 [−.09227, −.06750] and +.02810 [+.02144, +.03807]. On all
13 GA2 additions both intervals reach zero: −.02425 [−.11379, 0] and
−.01879 [−.11812, 0]. Just **three** changed prices, with −.09120
[−.19815, −.05614] and −.16225 [−.24333, −.16060] on those three only.
Do not generalize from that subset. Every GA2 edit slowed down.

**Marginals.** `l2-score.json:strata.*`, E28 protocol. Δ is median
measured latency change, not error. Each axis covers the same 2,000
incumbents. Unadjusted secondaries, not additional S9.4 cells. All
five Fp gain hits are bf16/f32 (5/8); neither support nor precision
would suffice even ignoring the post hoc choice of this slice.
`l2-release.json:rows` has 459 changed bf16, 357 changed f16 and no
changed f32 prices for Fp versus F0.

| Axis | Stratum | n | Δ % | Fp − F0 [95%] | Fp signs | Fp gains |
|---|---|---:|---:|---:|---:|---:|
| Input | bf16 | 746 | +64.62 | −.03935 [−.05537, −.02847] | 723/739 | 5/15 |
| Input | f16 | 562 | +75.71 | −.06178 [−.08526, −.03438] | 547/558 | 0/7 |
| Input | f32 | 692 | +47.44 | 0 [0, 0] | 683/689 | 0/6 |
| Input/output | bf16/bf16 | 342 | +60.87 | −.04111 [−.06149, −.02272] | 329/339 | 0/7 |
| Input/output | bf16/f32 | 404 | +67.78 | −.03564 [−.06388, −.02148] | 394/400 | 5/8 |
| Input/output | f16/f16 | 223 | +84.27 | −.08942 [−.11879, −.03305] | 218/222 | 0/3 |
| Input/output | f16/f32 | 339 | +69.43 | −.04376 [−.07617, −.02742] | 329/336 | 0/4 |
| Input/output | f32/f32 | 692 | +47.44 | 0 [0, 0] | 683/689 | 0/6 |
| Layout | NN | 572 | +80.44 | −.07466 [−.09388, −.04055] | 569/572 | 1/4 |
| Layout | NT | 407 | +43.03 | +.00129 [−.00224, +.00457] | 379/400 | 3/14 |
| Layout | TN | 579 | +81.20 | −.04411 [−.06942, −.02824] | 576/577 | 1/2 |
| Layout | TT | 442 | +49.36 | −.01753 [−.02898, −.00790] | 429/437 | 0/8 |
| Tile | large | 1116 | +62.47 | −.04265 [−.07177, −.02912] | 1114/1115 | 0/1 |
| Tile | medium | 439 | +67.04 | −.00922 [−.02256, −.00158] | 426/437 | 2/12 |
| Tile | small | 445 | +46.36 | +.00257 [−.00275, +.00889] | 413/434 | 3/15 |
| Size | large/longK | 285 | +37.25 | −.01558 [−.02829, −.00629] | 279/283 | 1/2 |
| Size | large/midK | 639 | +38.11 | −.04549 [−.05507, −.03213] | 612/633 | 1/16 |
| Size | large/shortK | 558 | +140.09 | −.01835 [−.03763, −.00250] | 557/558 | 0/1 |
| Size | medium/longK | 164 | +49.22 | −.00746 [−.01491, −.00158] | 164/164 | — |
| Size | medium/midK | 147 | +53.26 | −.02662 [−.05097, −.00563] | 134/141 | 3/9 |
| Size | medium/shortK | 206 | +158.17 | 0 [0, 0] | 206/206 | — |
| Size | small/longK | 0 | — | — | — | — |
| Size | small/midK | 0 | — | — | — | — |
| Size | small/shortK | 1 | +60.54 | 0 [0, 0] | 1/1 | — |

**Scope.** `l2-score.json:summaries`, `l2-labels.jsonl:family,cell`.
GridBased (1,987) Fp vs F0 errors .21125 vs .23331, gains 5/28.
Equality (13) .44186 vs .44186 and no gain calls. Equality is not
identical to GA2: 12 of its rows are GA2 and one is GA3; one GridBased
row is GA2. Novel typed macros (298) .23254 vs .23818, gains 0/2.
On the additions in E37 the median added time was **27.61 µs** (IQR
11.35–47.78), median base time 32.04 µs and median added requirement
50 MiB. These medians are separate, not the median percentage change.
L2 adds depth, not new files: across `l-coverage.json:rows` and
`l2-coverage.json:rows`, the union stays **367 file × stratum** but
grows from **417 to 459** if GA × direction is included. E31's limits
on external validity apply; this is neither a library-wide estimate
nor evidence of a portable workspace penalty.

## E39. Seal, cross-checks and handoff [verified]

`e34b4db03e0` published at **19:21:20 PST**, after the entire L2
session. `tools/eval10/timed.py:ARCHIVED,stage` and `release.py:issue`
now pin all five measurement snapshots and refuse to stage or reissue
any of them. Replay E22 with `for panel in E F G L L2` in both loops;
add `l-blind1 --panel L` and `l2-blind1 --panel L2` to the blind audits
using the same private data root. All five ptq receipts, blind admissions,
private transcript audits, public labels, scores and graph edits matched.
`eval10.refill` (S12) and `eval10.score C` (exposed) matched too. Do not
use `--write` or dispatch any of these panels again.

* Independently reduced the 70,464 L2 event slots in
  `graph/eval10/l2-trace.json:{rows,replicates}.*.pairs.ST[0]` using
  E32's alternate calculation. All 2,202 ratios and arm medians matched.
  The first repeat was 103 ms after the last primary **batch**, 101 ms
  after the last **marker** (`tools/perfwave9/worker.py:work`,
  `tools/eval10/audit.py:barriers`). The two clocks are not mixed.
* The paired primary bootstrap from these ratios and the frozen prices
  reproduced the point and both interval limits within 1e−12. For E33,
  independently took bytes from the S/T main packets, formed Δµs from
  the arm medians and reranked via bootstrap multiplicities. For each
  distinct value with count c and cumulative count C in a draw of n,
  its doubled centered rank is `2*C - c - n`. Pearson correlation of
  these ranks weighted by row multiplicity reproduced both ρ values and
  all four interval limits within 1e−12. E38's nine methods, four cells
  and 24 marginal rows checked against the score. Independent replays:
  `36b40ef1204:notes/codex-review-11.md:R35–36`,
  `58057681859:notes/claude-steer-10.md:S25` and
  `e6a6819eca1:notes/codex-ga3-10.md:§22`.
* Recomputed the leave-one-UID-out resolution, sign hits and both gain
  counts across all five panels from `graph/eval10/*-labels.jsonl`.
  Of all exact cell × method tests, only six reach 20 predictions of
  gains: E31 and E38's three each, at most **1/54** precision. No S9.4
  pass. Use Fp for offline magnitude estimates in the tested GA3 regime,
  **not** to enable additions or removals. No structural graph change,
  product patch, selection, retuning or new fitted weight.
* `tools/eval10/test_replay.py:test_measured_denominators_have_one_label_per_body_and_no_replica_pooling`
  verifies 4,394 distinct IDs, UIDs, symbols, bodies and problems from
  20 GridBased and six Equality files. Across the five `*-trace.json`
  files, 447 separate repeats, 362 batches, 38,728 successful timed-suite
  pattern checks. E3 limitations apply. These counts exclude any timing
  by other sessions. E22 mask: **115 focused tests** and **809 smoke tests
  in 31 suites (100 s)** passed. Ruff, shell syntax and diff checks clean.
