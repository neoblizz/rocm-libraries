# Can a graph price an edit on a different kernel?

**Start with R68, verdict and replay guide.** Paths relative to `polymorphic-tensile/` unless prefixed with `projects/`.
[V] = repository evidence, [R] = independent CPU reduction, [D] = inference,
[H] = hypothesis. This review does not change a kernel or collect timings.

## R0 — prior contract, December 16, 2026

Base `9b1cc2fa33a`. Scope: `orchestration/specs/{codex-review-4,graph-mag-2,codex-mech}.md`.
Prior: `notes/codex-review-3.md:Verdict and replay guide` supports prioritizing
guarded checks, not automatic enablement. Keep the old tools. Test the following
on successive immutable snapshots; report inconclusive rather than passing
if evidence is missing. Do not expose either design to the other before both freeze.

1. **Publication.** Follow ancestry, not just dates. Require a fixed graph path,
   regime, cohort, coefficients or ID rule and forecasts before outcomes; compare
   frozen blobs with later inputs. Separate ID, prediction and scoring commits.
   Previously observed labels are a back-test even if a score lands later.
   Inspect amendments, exclusions and cross-reading claims. Git cannot certify
   private access or launch time. Verify source paths and digests at reachable
   revisions, using `d41ad64c59a` or later on the shared base for legacy data.
   Scan project history, including commit messages, for disallowed host markers
   without emitting them. Check declared resource use; no inference of absence
   from missing logs.
2. **Independence.** Rebuild the partition from structural fields before using
   outcomes. Intersect evaluation with *every* ID set, and the two new ID sets
   with each other. Check physical problem, architecture and family, resolved
   UID and index in the correct library, macro geometry and split variants.
   Report uncertain identities, possible aliases and whole-problem spillover
   separately. Require a fixed incumbent, no measured winner selection, no
   search or experimental-catalog substitution. Record every attempted arm,
   exclusion, abstention and fallback, not just successes.
3. **Mechanisms.** Recompute sign, units and control from the graph for skinny
   clamp, split fill, Stream-K S/P and cap. Check fixed-cost/partial-tile limits,
   fixup counts, grid and work conservation, clamp recovery vs split cost and
   incremental vs end-to-end effects. Compare models only on matched arms.
   No new fitting. Check synthetic boundary cases and temporary edge cuts;
   declare any extra quantitative control before execution.
4. **Admission.** Bind each before/after and validation to the same problem,
   UID/index or documented equivalent, path, launch, direction and repeats.
   Recompute paired noise and exclusions from available trials. Inspect nulls,
   order, drift and profiling coverage against `projects/hipblaslt/harness/PROFILING.md`.
   Time alone never proves USO: require exact-axis, exact-launch bit checks.
   Exercise positive controls and single faults on scratch copies: missing,
   duplicated, nonfinite, negative/invalid, stale, wrong path, wrong key,
   failed validation, partial repeats and changed references must not score.
5. **Score.** Reproduce each declared estimand, masks, tie handling, rank and
   bootstrap. Independent check: latency ratio `edited/reference`, positive =
   slower. Use `abs(log(predicted ratio) - log(observed ratio))` vs the same
   loss for ratio one. Compare the two medians, not the median of differences.
   First take each problem's median loss per arm, then the median over problems;
   report row results alongside. Pair resamples by problem with replacement,
   preserving duplicates and all edits. For an independent 95% percentile
   interval use NumPy default_rng(4104), 10,000 draws, linear quantiles, sorted
   keys. Negative model-minus-zero favors the model. Flag few independent units,
   mixed coverage and shared kernels. No win by problem unless upper bound <0;
   also check the graph-mag-2 rank target 0.549 on the declared split.
6. **Graph export.** Check stable unique IDs, confidence, schema versions,
   mechanism reach, partial vs unpriced vs zero, offline viewer and Python
   receipt agreement. A metadata-only rewrite predicts zero price change.
   Check reader behavior, graph records and backward compatibility, not just
   snapshot sizes. Recheck final tips, history and all reported corrections.

The graph edit `graph/edits/codex-review-4-admission.json` is a review rule on
evidence, not a kernel feature. No case-study code or handoff branch is in scope.

## R1 — which kernels are new? Before phase-3 scores

[V] `417ebf5fd88` is the protocol. On the first fetch only setup
(`d6b2cfca2d1:sessions/graph-mag-2/STATUS.md:Done`) was available. At
`76fd1895a6e:notes/codex-mech.md:98` the independent design reserves two
incumbents, with fallbacks only before timing. No new result in that diff.
The gfx1201 pin 10424 is **not** new to earlier identification:
`9b1cc2fa33a:data/graph_mag_id_cells_gfx1201.csv:16,25,35` are retained.
This is not overlap with a scored arm by itself. Distinguish new shapes,
disjointness between current sessions and disjointness from all previous ID.
Do not change a reservation because of an observed outcome.

[R] From `polymorphic-tensile/` run `tools/codex_review_support4.py --examples`.
The script uses `9b1cc2fa33a`, not the current checkout. `roster` checks the
893 eligible IDs against 1,026 attempts. `training` reconstructs each family
fold from the case, source and problem purge and checks both saved fit counts
(`tools/graph_mag_eval.py:fit_pinned,cmd_run`, `tools/graph_core_eval.py:trainable,purge`,
`graph/eval/graph-mag-predictions.json:folds`). This checks exposure, not
whether every shared observation moved a particular coefficient.

`id_sets` uses the dated camping plan and retained probes, all split and
gfx942 Stream-K probes (`data/graph_mag_*_gfx*.csv` in the pinned tree),
and service pin 10613 (`graph/codex-2/gate.txt:10`, scoped 729; `graph/kernels_gfx1201.csv:26`,
`notes/uso-column-mode.md:467`). An attempted but skipped validation counts
as exposure, **not** as a valid label. `keys` counts either an equal
architecture/A-type/MT0/MT1/DU or an equal gfx1201 reference index. These
are exclusion proxies, not proof of physical UID equality. Do not match
small indices across scoped gfx942 builds. Unknown historical indices
stay unknown.

| Remove from prior scoreboard | Left | No index | Also touches own fold's fit | Same index in fit | Neither | Problems in neither |
|---|---:|---:|---:|---:|---:|---:|
| 92 retained camping IDs | 409 | 105 | 61 | 25 | 348 | 183 |
| All above external ID plans | 315 | 87 | 30 | 24 | 285 | 147 |
| Whole problems sharing any external key | 137 | 79 | 0 | 0 | 137 | 112 |

[D] **Before reusing old forecasts:** the 409 in the first row are not a
kernel-disjoint test of the other fitted constants. Example on a priced arm:
`graph/measurements.csv:194` (column mode, test) and `:144` (stagger removal,
train) share gfx1201 9478, 128×64×128, different problems. The 30 second-row
collisions include eight column, ten cap, ten KRing and two substitution
rows. No option-B row survives even the external screen. Freeze a structural
holdout before scoring, purge its keys from every fit or use independent
priors, label the remaining support and report the missing-index and
within-problem sensitivities. Do not silently report a KRing partial sum,
substitution or missing price as a same-kernel prediction. This is a
warning about reusing legacy arms, not a result against a future split.

## R2 — the extra-iteration selector is not just the USO descriptor

[V] Use `T = projects/hipblaslt/tensilelite/` at `9b1cc2fa33a`.
`T/tensilelite/SolutionStructs/Solution.py:_supportStreamKPerTileExtraIters`
derives a capability. `T/src/ContractionSolution.cpp:1093` passes
`T/src/StreamK.cpp:usePerTileSplit` into `Static::calculateKernelArgs`.
Despite the USO-only language in `T/tensilelite/Components/StreamK.py:skAssignIters`,
the capable static tree path can set the packed bit **also when USO is off**:
multiple tiles, integral workers per tile >1, uneven iteration division,
factor at most iterations and the other generator/launch guards in
`T/src/StreamK.cpp:443`. The device selects `skAssignItersPerTile` vs
`skAssignItersGlobal`. Parallel reduction has different packing
(`T/src/StreamK.cpp:computeParallelReductionSplit`).

[R] Frozen in `2560ae95c39`. Run `tools/codex_review_schedule4.py --compare`
from `polymorphic-tensile/`. `synthetic` reproduces the two-tile I=5, G=4
counterexample: global first-extra gives three cuts and 24,576 partial bytes;
per-tile gives two and 16,384. Maximum raw iterations do not change. With
six iterations per tile both assignments agree. `76fd1895a6e:tools/codex_mech.py:static_work`
reports the **global** result for the uneven example. Require the actual
mode or reject ambiguous launches before claiming exact counts; do not
change the frozen formulas on the current cohort. This is a scope issue,
not a measured performance regression or an instruction to enable USO.

[R] Independent tile traversal in `accounting` matches on all 30 old
`data/graph_mag_sk_idset_gfx942.csv` probes: 2,994 cuts, 3,146 transfer pairs
and 667,828,224 modeled bytes summed across one instance of each shape.
Only 17 tree and four parallel validations passed; nine tree skips count
as geometry only. `historical` screens the validated SK3 rows in
`data/feature_enable_p{2,3}_measured_gfx942.csv` (26/34 and 13/13).
No automatic uneven tree candidate in those or the 30 probes. This gate
screen does not prove dispatch identity or admit timing; it tests an
arithmetic condition, not a hardware trace. The reserved W/S shapes
(`76fd1895a6e:tools/codex_mech.py:WHOLE,SKINNY`) use 272 iterations with
one or two workers per tile, so do not distinguish the modes either.

## R3 — same prices, different support

[R] `tools/codex_review_score4.py --legacy` reproduces the two published
points and four interval endpoints in `9b1cc2fa33a:graph/eval/graph-mag-bootstrap.json`
to absolute error ≤1e−14. The independent `row_medians` uses integer
multiplicities (not a set of sampled IDs). `controls` compares all 27
draws on a three-cluster fixture against literal expansion, rejects seven
invalid inputs and leaves constant rank undefined.

[R] R0's independent sampler applied to **unchanged historical**
`graph/eval/graph-mag-predictions.csv:id_anchored_pct` on the R1 masks.
The two loss columns below are differences of medians against zero, with
paired 95% intervals. Rank is Spearman on rows, average ties. The measured
subset uses the *source* `noise_is_floor` and excludes `null_failed`
(`tools/codex_review_score4.py:legacy`), not a fresh hardware validation.

| Screen | Rows/problems | Rank | Row gap [95%] | Problem gap [95%] |
|---|---:|---:|---:|---:|
| Prior camping only | 409/183 | .400 | .000389 [−.001733,.006144] | .000421 [−.001873,.004319] |
| All external plans | 315/147 | .344 | .001577 [−.001069,.004783] | .001397 [−.002023,.004773] |
| External and own fold | 285/147 | .340 | .001351 [−.001223,.005874] | .001102 [−.001889,.004561] |
| Above with measured floor | 162/66 | .468 | .003350 [−.002312,.015265] | .003652 [.000000,.024315] |
| Whole-problem sensitivity | 137/112 | .351 | .000051 [−.004119,.011383] | .000111 [−.002802,.007185] |

[D] No upper bound is below zero. The 285-row problem losses are .0234111
vs .0223093. Filtering legacy results does not by itself demonstrate
generalization. These are related diagnostics, **not** five independent
attempts to pass a gate and not the new models' results.

## R4 — publication and privacy baseline

[V/R] `tools/codex_review_pub4.py --history --base --tips d6b2cfca2d1 9cd45c510fd ecc71ed4b6c`.
`history` scans newly reachable blobs, commit messages and names; the
project boundary is `9adc6cf7502`, parent of `8ea18e105e8`. No matches
for the `orchestration/finalize-history.sh` policy pattern in 2,867
inherited blobs or 1/11/13 session blobs, or message/path hits. Broader
checks **do flag inherited content**: three historical blobs with a
domain-like endpoint and five containing absolute home paths. The current
base still has a bare endpoint in `AGENTS.md:47` and `CLAUDE.md:47` under
this project. These flags are not proof of remote compute. Report to the
orchestrator without reproducing values; changing shared history or
other branches is not authorized. No session-delta hit. A clean result
from the standard checker is narrower than an unrestricted privacy claim.

[V] `data_pin` checks the 185 CSV path/blob pairs at `d41ad64c59a` and
the SHA-256 from `tools/graph_mag_design.py:manifest_sha`. At the setup
tip the manifest is available, the old design literal still needs the
planned repin (`--strict` requires both). `9cd45c510fd:notes/codex-mech.md:CPU admission`
labels R1 exposure. `tools/codex_mech_graph.py:admitted_work` now rejects
the R2 ambiguous arithmetic branch. Check use of the wrapper at scoring,
not only its presence. The prior program remains unchanged.

## R5 — E reproduces; protect the import path before new ID

[V/R] `ba8faffef01` fixes the manifest pin. `tools/codex_review_pub4.py --strict`
passes on `ebf1d9b8718`. `tools/codex_review_holdout4.py ebf1d9b8718 --faults --diagnose`
uses pinned base tables, a separate key-set reduction and scratch copies.
The same command without `--diagnose` is the regression check.

- `holdout` matches all ordered IDs, dimensions, tier, bytes (graph convention),
  bands, classes and keys in `graph/eval/graph-mag2-split.csv` SHA-256
  `12fc3ff3159a65500f0572dd3e1a9e68332bfd1546bb399a47a5361739f45110`.
  893 − 578 prior ID matches − ten disclosed design rows = 305/145 problems.
  140 MALL, 113 DRAM, 27 gfx942, 25 gfx950. 87 lack a solution index.
  Disjoint **by the published proxies**, not 305 verified unique launches.
  Some problems straddle the mask: 168 retained rows have another historical
  edit excluded by kernel overlap. This does not put their labels into ID.
  Legacy LOCO controls touch their own fitted keys on 28 rows (22 by index);
  the no-corpus-fit condition for p3 in `notes/graph-mag-2.md:§1.3` matters.
- `exposure`: **K12 is in E** (`graph/eval/graph-mag2-split.csv:96,139–141`,
  `graph/measurements.csv:432,490–492`). Four rows of the same problem
  use labels `1` and `ws-cell12`. If identified on K12, the peer-disjoint
  ceiling is 301 rows/144 problems, before arm matching. Apply §1.2's
  comparison exclusion and report that sensitivity separately. Do not
  move E or present all of E as disjoint from both sessions. 10424 is out.
- `gate`: `tools/graph_mag2_split.py:e_kernel` just reads the output CSV.
  Empty, header-only and deleting just the four K12 lines all return **False**
  (no collision) for the known-positive key. `main` fills three missing
  `PINS` values only on CLI entry. Imported `build()` accepts a header-only
  split probe (summary changes) or SK set (E changes). The regular camping
  probe refuses. **Fix:** install all input pins on import, and validate E
  before answering any membership query against it, e.g. require its frozen
  digest and exact key schema. Always refuse unreadable, empty or stale data.
  These are synthetic admission defects, not observed corruption.

[R] `9cd45c510fd:tools/codex_mech_graph.py:admitted_work` refuses the R2
5-iteration witness and returns two cuts on the 6-iteration control in an
isolated import (`tools/codex_review_mag_guard.py:reader`). The count check
on an actual scored path remains separate.

## R6 — a repeated hash is not itself a bitwise check

[R] Protocol `a871b0f64df`. `tools/codex_review_local4.py 9cd45c510fd --diagnose`
applies the pinned specialization in a temporary directory. Synthetic
positive fixture: seven complete mirrored blocks. Two of 33 single-field
faults survive `tools/codex_mech_local.py:read` when both trials and the
gate and timing prefixes are changed consistently. `rows-exact-digest`
puts the hash of the **nonuniform** exact reference on the purportedly
row-uniform fill. `cols-zero-digest` puts the hash of all-zero bytes beside a
positive nonzero count. Both contradict the printed summaries. The independent
reference uses `tools/codex_review_service.py:exact_digest`; exact factors
vary with both row and column (`tools/codex_graph2_device/incumbent.cpp:Problem::fill`).
Incorrect identity, mismatches, path, packet counts, missing slot, bad
duration and the other controls are refused. Omit `--diagnose` to require
all refusals; `--published` instead starts from a committed pair.

[D] This is a limit of **offline** receipts. The original C++ `Arm::gate`
compares actual 16-bit outputs after two prefills and the specialization
requires zero differences (`tools/codex_mech_incumbent.patch:293` hunk).
It is not evidence of a bad run. Pin both raw files and their build to
an independent acquisition receipt before scoring; reject contradictory
known hashes. Do not try to infer arbitrary bitwise properties from SHA
syntax, equate exact-fill validation to application correctness or treat
fixture timings as evidence. No GPU or other workspace was accessed.

## R7 — regression checks and identification audit contract

[R] Both R5 and R6 closed on the original tests. From this directory:

```
tools/codex_review_holdout4.py 836572939d5 --faults
tools/codex_review_local4.py 5a9b7b014eb
tools/codex_review_local4.py 4aa82dc0135 --published
```

E is unchanged. `39c99f66afa:tools/graph_mag2_split.py:e_kernel,FILE_PINS`
refuses or neutralizes all six R5 controls. The changed
`5a9b7b014eb:tools/codex_mech_local.py:read` admits intact seven-block
fixtures and rejects 33/33 corruptions on both synthetic and committed
inputs. R5's K12 overlap now applies to the **realized** independent ID
(`4aa82dc0135:graph/codex-mech/sk-measure.jsonl:2`), not just a reservation.

[D] Next controls, before independent reduction of those observations:
check the mirrored slot ordinals, gate vs timing bindings, exact packet
mode, names vs symbols and unit conversions. Compare median of block ratios
with the saved result and bound order and endpoint sensitivity with
separate ABBA and BAAB medians and leave-one-block-out medians. A whole-set
mirroring of both same-arm replicates must leave the mean-based ratios and
absolute null unchanged; a common positive time scaling leaves both relative
statistics unchanged and scales the absolute null by that factor. No edge
from an observation-only rewrite to dispatch. Test stale flags, duplicate
fields, typed/bounds errors and mismatched receipts independently at parser
and publication boundaries. Confirm that fallbacks were declared and are
not selected against transfer scores. No new kernel timings or fitting.

## R8 — acquisition parser vs publication lock

[R] R7 controls (`730edb8b291`). `tools/codex_review_remote4.py 4aa82dc0135 --diagnose`
checks the positive 58-line run and 51 single faults in memory using a
temporary copy of the frozen parser. Both `tools/codex_mech_pins.py:TIMES`
and `tools/codex_mech_id.py:GATES` match the originals. **None** of the
mutations matches its publication pin. No evidence of bad published data.

[V/R] `tools/codex_mech_remote.py:read,check` rejects identity, launch
packet, rc, slot, path, count, summary, validation and rate faults in
this test set but accepts eight other contradictions at acquisition. In
`graph/codex-mech/sk-measure.jsonl:2` separately change reported device
architecture, support 1→0, rotation count 4→1, scaleA/bias_vector/amaxD
0→1, or append a `norm_error` column with `nan` to the timed row. Also
`context.cu` on line 1 compares equal as 304.0. The first seven can
change what the row means; the last is a type mismatch. The exact
`--solution_index`, trace, command and the strict validation gate alone
do not check these (`bench/remote/fe2_run.py:problem_from_args,call_settings,row_problems`).

[D] Keep the acquisition bytes and source pins immutable. Add a separate
pre-score check for exact per-stage client schema, epilogue defaults,
architecture, expected rotation footprint, support count and typed context
**before accepting fresh data**. Use the proposed checker on `faults`
and the intact originals; no need to retime or edit a prior.

## R9 — prospective identification reproduced; not evidence of transfer

[R] `tools/codex_review_remote4.py 4113a15d05a --guard` now **0/51**;
`tools/codex_mech_receipts.py:receipts` invokes that extra reader. R8 fixed
at pre-score admission, not by modifying the frozen acquisition source.
`tools/codex_review_model4.py 4113a15d05a` runs the independent reduction
and work model. R0/R7 protocol, no calls to peer estimators. `timeline`
requires unique introduction, unchanged key blobs and strict ancestry:

| Commit | Artifact under `tools/` or `graph/` |
|---|---|
| `76fd1895a6e` | `codex_mech.py:probes`, reservations and rule in `notes/codex-mech.md:Identification reservations` |
| `9cd45c510fd` | `edits/codex-mech-prior.json:predictions`, `codex-mech/assembly.json:symbol_sha256` |
| `5a9b7b014eb` | `codex-mech/{gate.txt,sk-gate.jsonl}`, `codex_mech_id.py:estimate` |
| `4aa82dc0135` | `codex-mech/{measure.txt,sk-measure.jsonl,id.json}`, `edits/codex-mech-identification.json` |

[V] This is publication order, not proof about the first peer fetch or device
wall clock. Only W/S have distinct binaries to compare here: one assembly
pair differs (`assembly.json:instructions,different`), consistent with the
new static assignment. R binds **one** main symbol for both arms; helper
only on the edit (`gate.txt:13–14`). No substitution in these receipts.

[R] `tools/codex_review_id4.py:rdna,cdna,client,contrast,controls`:
seven complete mirrored blocks per contrast, alternating order; mean of
both slots per arm, then median ratio minus one. Null = larger of the
two arm medians of absolute differences relative to the pair mean.
Mirroring the same-arm pairs and doubling µs passed both R7 controls.
SD is across seven block ratios, not across individual launches.

| ID | Δ latency % | SD pp | Null % | Null µs | ABBA / BAAB % | Leave-one-block range % |
|---|---:|---:|---:|---:|---:|---:|
| R | −39.48049 | 1.44397 | .61244 | .83577 | −39.76271 / −39.38578 | [−39.58507,−39.43314] |
| W | +.19066 | .04350 | .03571 | .04500 | +.17440 / +.19066 | [.17044,.19462] |
| S | −46.24551 | .13636 | .16923 | .11330 | −46.25256 / −46.22604 | [−46.25256,−46.23577] |

[V/R] R (`measure.txt:13–54`) uses HIP event ms × 1000 / 48
(`tools/codex_graph2_device/incumbent.cpp:338`), retains the high first
slot and pays the post kernel. UID 366143595504560442 at 10424. Two
prefills for each exact/row/column check, zero reported errors, same
digest across prefills, exact matches CPU. The two arms' uniform-input
digests differ. This supports only **within-result** equivalence on those
fixtures. The reference is the **clamp**, not stagger-on. W/S
(`sk-measure.jsonl:2–57`) use the wall timer and 544 calls/slot; the
printed GPU and validation CPU rates agree with `2MNK/(1000 µs)`.
Scoped 32/33 UIDs `0uR2vufj0wCw`/`0ubQaPmjDYJQ`; solution and assembly
name hashes checked separately. K12 gate (`sk-gate.jsonl:2–5`) is
tolerance-based, no bitwise claim. The packet observer rejects bit 29
at offset 80 (`tools/codex_mech_trace.cpp:hipExtModuleLaunchKernel`).
These are summaries, not raw device memory or clocks under load. The
null is a repeatability statistic, not a confidence interval.

[R] `tools/codex_review_model4.py:split,stream,anchor,evaluate` reproduces
the three committed priors, graph terms, sign, parameters and in-sample
calculations in the two edit records. Structural ceilings are scenarios
(`graph/graph-v2.json:arch.gfx942`); they are not measured rates. The
negative handoff diagnostic is rejected under the predeclared rule and
the original fallback survives. Keep fitted and incumbent-anchored
contrasts distinct from the prospective prior. These two kernels alone
cannot establish generalization, performance parity or a USO guarantee.

## R10 — index aliases and repeatability in the back-tests

[R] `tools/codex_review_identity4.py 836572939d5 4113a15d05a` uses the
read-only local reference metadata, not a device. `resolve` pins eight
compressed tables including the direct and reverse maps; R's two maps
and TN table also agree with `graph/codex-mech/gate.txt:5,9–10`. Each
of the 56 indices round-trips through the UID map. Only **54 distinct
symbols**: 10425/10653 and 10447/10613 are aliases, both pairs on the
excluded side. No symbol shared between the 17 mapped E and 39 earlier
ID incl. service indices. All 115 `graph_mag_{,split_}probe_gfx1201.csv`
kernel names and macro shapes agree with their own indices. R's integer
UID encodes as `0uR2wNKBRGvK`; all seven split receipts agree with the
reference (`graph/codex-mech/replay.json:split`).

[V/R] Of 253 gfx1201 E rows, 123 say pinned and 43 more have a heuristic
reference index. These are **reference** lookups, not proof of which
binary actually ran in the historical experiments. Type, transposes and
160 macro shapes agree. The other six are 10793 `wvSplitK`: synthetic
1×1×1, stagger absent (`tools/graph_core_ingest.py:src_uso_perf`), not
evidence that a new camping cost is accurate. The other 87 rows lack an
index and are all heuristic. Of these 80 come from `e2_shapes_gfx1201.csv`
with a pooled 4.35% SD, **not** a per-cell noise floor
(`tools/graph_core_ingest.py:264,src_e2`). Do not promote this proxy.

[R] Re-used round 3's readers unchanged, with archived raw logs:

```
tools/codex_review_tierraw.py 2692906ac14 --times
tools/codex_review_sktime3.py 2692906ac14 --published
```

`2692906ac14` is the graph-mag tip merged into `9b1cc2fa33a`; identical
split and SK source blobs (`git diff` on `data/graph_mag_{split,sk}*`).
Use this pre-merge tip, not the merge: `tools/codex_review_pub3.py:introduced`
rejects the extra merge record. Split: 35 probe calls, 329 archived timing
slots read, one truncated repeat quarantined, six complete problems with
288 calls (seven noisy); 6144×128×10752 exceeds 3% null, leaving five
(`data/graph_mag_split_cells_gfx1201.csv:18,22`). Stream: all 720 timing
echoes and 630 saved fields match. Only 21 have pass/pass validation at
probe. Importantly **121 and 130** have edit nulls 6.6928% and 5.8628%,
not their reported floors 4.4271% and 1% (`data/graph_mag_sk_cells_gfx942.csv:22,31`).
The legacy floor uses max(1%, reference null), not both arms
(`tools/codex_review_sktime3.py:reduce_cell`). The source retention rule
does not imply that both arms have ≤5% noise.

[D] Keep each declared scoreboard. Additional R0 diagnostics on fixed
predictions: show E without missing indices, synthetic custom geometry and
non-same-kernel/unpriced edits, then restrict to measured floors. On the
archive compare S+P with **both** trial-arm nulls ≤5%, and compare the
published split ratio against same-repeat ratios directly reconstructed
from slots (median across four repeats). Use the independent paired
interval, plus leave-one-kernel-out point ranges where multiple reference
kernels exist. No re-estimation, new primary endpoint or automatic enable.

## R11 — two real misses, one misleading row win

[V/R] `tools/codex_review_mech4.py 289cdc640bd --raw` (R0 and R10
`e3f2a5fa094`). Requires the earlier raw archive only for the paired
split sensitivity. Git sequence, after R9: `4113a15d05a` archive receipt
→ `a1f964b879e` prices → `289cdc640bd` held-out edit and scores. The
forecast SHA-256 is `313f66d8aa0c3dc4c7bc2edd6ef34d8c1c05ab2514fe9cfca24ec7fd82dca1ee`.
These **are back-tests**, not blind measurements: the earlier raw
and aggregate timings were available, and `tools/codex_mech_panel.py:build`
loads outcomes even at freeze. The mechanism uses incumbent latency only
for the anchored stream price; the structural control uses no such anchor.
The ID was not replaced based on transfer outcomes. No sign of a sweep in
these tracked artifacts. No inference about unlogged activity.

[R] `tools/codex_review_transfer4.py:rebuild` reconstructs 15 same-clamp
split comparisons, 21 validated stream tests, seven P3 and 24 label-only
diagnostics from their cited tables and `graph/codex-mech/replay.json`.
Both ID tiles, physical problems and ID UIDs are outside admitted support.
All prices, prior/structure/ablation controls, edge IDs and additive sums
match. `tools/codex_review_mech4.py:publication` matches the 43 admitted
records only in `graph/edits/codex-mech-heldout.json:edits`, per-problem
errors and **80** paired intervals over ten panels in
`graph/codex-mech/scores.json:panels` (seed 20261216). Option B stays
unbound, outside measured edits, even when its error looks good. P3
receipts are retrospective, not independent replications of the other
stream kernels. The score audit binds them to publication; raw P3
provenance is a separate check.

[R] Independent seed 4104. Natural-log absolute loss, model minus zero,
paired 95% CI by problem. LOKO here means *remove one evaluation kernel*,
unchanged prices; not refitting and not a population interval.

| Panel | Rows/problems | Model / zero per problem | Row gap | Problem gap [95%] | LOKO gap range |
|---|---:|---:|---:|---:|---:|
| Split / clamp | 15/5 | .19978 / .12107 | −.17055 | +.07871 [−.26933,.16496] | −.14610 to .10994 |
| Full only | 12/4 | .20398 / .09404 | −.04563 | +.10994 [−.26933,.16496] | −.09531 to .14117 |
| S+P | 12/12 | .32885 / .16441 | +.16445 | +.16445 [−.15582,.57499] | .11981 to .27397 |
| S+P, both nulls ≤5% | 11/11 | .34999 / .11744 | +.23254 | +.23254 [−.10122,.82350] | .15334 to .46582 |
| P3 only | 7/7 | .08470 / .25712 | −.17242 | −.17242 [−.26834,.33424] | −.13620 to −.00162 |
| Split, direct repeat pairing | 15/5 | .19809 / .11939 | −.14678 | +.07871 [−.26937,.16735] | −.12822 to .11195 |

[D] Even with **three edits per problem**, pooling rows is not the
declared estimand. The split row point favors the model (CI
[−.26249,.13277]), the problem point favors zero. Only 1792×128×12800
is underfilled: its .14175 vs .34588 is one problem. Direct pairing
uses each repeat's two mirrored slot geometric means, then the median
of their ratios (`tools/codex_review_tierscore.py:reduce_calls`),
rather than dividing two separate medians vs on. Absolute labels move
by up to 7.58272 pp but the problem-gap verdict is unchanged. S+P stays
worse at the point estimate after dropping **any** one test kernel.
Positive rank (.914 split, .972 S+P; P3 .000) is not magnitude accuracy.
No primary claims beat zero with a resolving interval. No enablement.

## R12 — compiled P3 provenance and the M1 timing boundary

[V/R] `tools/codex_review_provenance4.py 289cdc640bd` connects two
independent **copies** of the same experiments, not two runs. All 14
hashes in `4113a15d05a:graph/codex-mech/replay.json:transfer.sha256`
match the round-2 archive. `tools/codex_review_real3.py:build,check942v5`
verifies the pinned compiled identity map, frames, raw order, validation
and echoes. Both ID symbol hashes, every SK probe's arm indices and UIDs,
and 168 P3 comparison slots match. Five of the seven P3 tests use kernels
also in the 21-row test, **not** K12. Do not count them as independent
kernel transfer. Recomputed `guard_floor` exceeds the reported reference
floor on four tests. Guard floors exceed 5% on 8/11/19/26 (6.12%, 6.96%,
5.01%, 10.06%; `data/feature_enable_p3_measured_gfx942.csv:8,11,23,30`).
Do not call this a clean seven-kernel win. As a diagnostic only, also
test the three remaining contrasts against zero under the R0 interval.

[V] **Exception to blanket precommit claims:** `git log --name-status
9b1cc2fa33a..805781784a8 -- polymorphic-tensile` shows the separate GPU
memory-stream surrogate, parser and 92-row result first published **together**
in `805781784a8`. No earlier committed forecast for this replay found.
The parent `e5091c57a69` adds a cache-tier hypothesis in
`tools/graph_core.py:regime,log_cost`, not frozen memory-only timings.
The replay is on old ID inputs, not new GEMM timing or E, and the commit
states it was not adopted. Keep it exploratory, report this limitation,
and do not use it to fit or confirm. It is not a retune by itself.
`bench/gfx1201/camp_replay.cpp:222` keeps medians and extremes, not
per-repeat receipts. `tools/graph_mag2_camp.py:parse` assigns by key and
only requires a DONE somewhere, so duplicate/stale/truncated rows can
silently survive. Test duplicate, malformed, wrong-order and short runs
on copies. No need for new GPU measurements.

[V/D] Distinguish `0977b4d0bea` design → `c7fa8405e8d` M1 GEMM freeze.
`data/graph_mag2_m1_probe_gfx1201.csv:4,5` pair at K=7680 uses 10472
vs 10434 with different DU and MT1. Keep all nine pairs but also show
the same-pin subset: a crossing of two different incumbents cannot
isolate cache residency. For the next independent check: hold all other
constants fixed, cut only `MALL_RESIDENCY → MEMORY_BOUNDNESS`. Predict
**0 pp** change for cold calls, warm footprints >64 MiB, or multiplier
one. Warm ≤64 MiB: increasing the multiplier weakens a positive camping
cost at fixed dispersion (strict when the two inflations differ). Test
inclusive threshold, batch byte accounting, invalid cache tags, edit
closure and recomputed prices. Reconstruct source trials; challenge
changed PROV, admission, build, repeats, identities, labels and freeze
records before using a score. See `graph/edits/codex-review-4-tier.json`.

## R13 — M1 prices agree; the interchangeable receipt does not

[R] `tools/codex_review_mall4.py c7fa8405e8d` verifies the manifests,
22 ordered probe/price pairs, primary launch model, seven compiled
reference indices and no E or peer-ID exposure by tile, mapped UID or
symbol. Eight of nine crossing pairs keep their pin. `objective`
reconstructs the reported **training** soft-L1 costs (175.118891 flat,
151.803912 tier) on the earlier 92 ID cells, not by refitting. `I0` at
the upper bound in both arms is not a measured physical constant.

[R] R12 `02cf61060d9` edge cut, `estimate,threshold`: at **fixed tier
coefficients**, changing only the multiplier reproduces the R12 sign on
all nine warm eligible footprints (median −3.03793 pp, range −14.58329
to −.71500). All 13 nonresident, every cold and every unit-multiplier
control agree with the no-edge formula. Inclusive 64 MiB threshold and
three invalid cache tags checked. This is a change in **forecasts**,
not measured speedup. The two advertised arms also change coefficients;
their difference is not just the effect of this edge. `load(archive())`
is the unchanged comparator. Runtime cache residency remains a hypothesis.

[R] `tools/codex_review_mall_guard4.py c7fa8405e8d --camp --diagnose`
copies the frozen programs and exercises a **synthetic** complete ledger.
`tools/graph_mag2_id.py:m1_rows,cmd_score` accepts **16/16** ledger
faults (missing/duplicate, altered shape or index, `nan`, negative
floor, wrong provenance, incomplete repeat, failed validation, etc.) and
**4/4** changed freezes (price, pin, duplicate prediction, false source
hash). `cmd_check` compares only the set and probe hashes in that same
freeze. **Fix before use:** pin original freeze SHA-256 `439a55c26ed2c13020baddbffbbe5001d92966235dc389615efbc2d2edbb6e50`;
pin the reviewed cells separately after checking raw completeness; put the
guard on `m1_rows` too so downstream fits cannot bypass it. Replay with
`--published` after timing; no `--diagnose` should be needed. No evidence
of a particular corrupted run. The independent exploratory replay parser
`tools/graph_mag2_camp.py:parse` accepts 4/5 separate grammar faults
(duplicate, after DONE, short and nonfinite; endpoint missing refused).

## R14 — frozen SK geometry is a proxy; require actual validation

[R] R13 repeated on the actual ledger: `tools/codex_review_mall_guard4.py
43c45396436 --published --diagnose` still admits all 20 damaged copies.
This tests the reader, not evidence of actual damage.

[R] `tools/codex_review_skplan4.py 3ad736bf4c1` checks the M3 freeze,
input digests, design, archive identities and compiled SK dispatch fields
(`stage,compiled`); no E collisions. `accounting_pair,audit` apply R2 to
`data/graph_mag2_sk_idset_gfx942.csv:2` onward. `tools/graph_core.py:streamk_structure`
counts interior cuts at multiples of **ceil**(TI/G), not the actual
first-extra prefix. For 201/202/206: proxy 35/160/213, global 37/183/235,
per-tile 20/144/200. Under the applicable per-tile rule (R2, conditional on
the launch and capability; not a captured packet), peak segments are 1 not
2; 207–210 peak at 2 not 3 under either scheme. Parallel(DP) 204/205 have
176/91 internal cuts but **192/104** transfers including owners. Thus 5/10
transfer and 7/10 segment differences. No change to frozen prices.

[V] Do not interpret `tools/graph_mag2_sk.py:split_depth` as a decoded
binary tree. The archived generated `_SKFTR0_` owner path consumes f−1
peer partials serially (`projects/hipblaslt/tensilelite/tensilelite/Components/StreamK.py:1475,1708-1806`);
parallel(DP) converts separately. `ceil(log2 f)` can be a hypothesis for
exposed cost, **not** the exact instruction dependency depth. `cmd_probe`
accepts `skipped(size)`; `phase2_rows,new_rows` lack a pass/pass gate. Cell
210 skipped both arms, as did nine of 30 old cells (R2). Preserve the
protocol replay as diagnostic. Require pass/pass for admissible fit,
model choice, transfer and scores; disclose both-arm floor sensitivity.

[D] Predeclare a frozen-parameter **forecast-only** check: in `delta2`
replace just `segs` with peak and independently `traffic_sk` with traffic
adjusted by 8 MT0 MT1 bytes per transfer discrepancy. Change in pp =
100 × (tile price × segment difference + change of the max envelope of
work and floors) / t_base. No decrease from added bytes, no effect from a
nonbinding floor. Hold `fix`, split-depth proxy, regime and all coefficients
fixed. No refitting or claims that launch bits were measured.

## R15 — M1 trials reproduce; rank is not magnitude

[R] `tools/codex_review_mall_trials4.py 43c45396436 --raw` (omit
`--raw` for Git-only results). `trials` verifies the archive manifest,
deployment fingerprints and launch bindings, then reuses
`tools/codex_review_mag_raw.py:decode,reduce_pair`: 44 processes, 176
companion packets, 5,280 timing blocks, including exclusions. Header
starts 16:33:16–16:36:38 between freeze 16:33:07 and result 16:37:36
on December 16, 2026 UTC−08. Evidence of order, not authenticated clocks.
Reports and the two-process rule reproduce, with NUL or POL rejections at
`43c45396436:data/graph_mag2_m1_cells_gfx1201.csv:6,12,15`. Median floor
0.474%; launch checks use a reference index plus symbol and compiled
metadata, sampled error against reference, **not** direct runtime UID
attestation or a bitwise axis test. No USO/pass claim follows.

[R] `audit,crossings` reproduce `graph/eval/graph-mag2-m1-score.json:arms,pairs`.
19 retained rows = 19 distinct problems; **18** share an earlier retained
ID pin and zero share MNK (`data/graph_mag_id_cells_gfx1201.csv:2` onward).
R0 paired differences in median absolute log time error (95% CI):

| arm | median | rho | minus zero (.090731) | minus flat |
|---|---:|---:|---:|---:|
| tier | .082011 | .598246 | −.008720 [−.129566,−.000040] | +.024135 [−.032353,+.036556] |
| flat | .057876 | .270294 | −.032855 [−.106088,−.017600] | — |

Both match signs on all 16 resolved cases. Only 3/5 same-index pairs
clear `DRAM−MALL > max(floors)`; two reverse sign (−1.0533, −1.6577 pp).
4/6 if including the index change. This descriptive floor is not a CI for
the contrast. Both beat zero on these problems under R0 (tier just barely);
neither identifies a tier-specific magnitude improvement. Not the E test,
not a rank gate on new kernels, not a controlled cache-only intervention.

## R16 — M3 acquisition matches; both fit arms include skips

[R] `tools/codex_review_sktrials4.py f2a9605eb73 --raw` (Git-only without
`--raw`). Strict introduction order `3ad736bf4c1` ID predictions →
`cadbe20211f` cells and coefficients → `f2a9605eb73` E predictions.
`trials` verifies 27 hashes against `data/graph_mag2_sk_raw_manifest.txt:1`,
compiled-name/UID/index and problem joins, 240 mirrored slot echoes,
ratios, both nulls, and every field of `data/graph_mag2_sk_cells_gfx942.csv:2`
onward. These are aggregate timing echoes, not per-slot full client logs.
Discovery, summary and validation already emit durations (14/20/18 rows)
at probe, before freeze. Zero dedicated probe timing rows. Restrict claims
to **dedicated** timing; no proof of blind acquisition or of remote start
time from commit order. `notes/graph-mag2-sk.md:137` reports that ordering.
`tools/graph_mag2_sk.py:cmd_search,expect_ok2` scans **problem sizes** for
the first structural match on fixed incumbents; no time-based competition of
kernel choices there. `cmd_fit` does select a **model** by pooled ID LOPO,
as declared, not a runtime kernel. LOPO is not a held-out estimate of the
selected model or an unseen-kernel test.

[V/R] Both variants in `graph/graph-mag2-sk-constants.json:variants` use
all 40 cells including **105,108–110,114–115,118–120,210** unvalidated:
4/10 W, 6/14 P. 121 and 130 also exceed 5% edit null (R10). Even the
clean S observations do not have clean **training**, since all strata
share coefficients (`tools/graph_mag2_sk.py:lopo_fit,cmd_fit`). 30
pass/pass or 28 both-clean, not 40 admissible. `gate_priced=1` is not
validation. Preserve the original E freeze and mark it diagnostic. An
admissible sensitivity must remove skips **before** every fit and gate;
dropping only scored rows does not fix training.

[R] `provenance`: `inputs.this_tool.sha256` 910d36077fa3… in the constants
file is neither the named `model_commit` 3ac7df0ecfa's blob (SHA-256
c395e3625080…) nor the published result's (3b496b892e8c…). Reset **only**
`CONST2_SHA = None` at `cadbe20211f:tools/graph_mag2_sk.py:86` to obtain
910d36077fa3…. Reconstructible self-pin, not evidence that the estimator
changed. Document the transform separately; the old commit by itself is
not the executed source.

[D] Next verify fixed fold predictions/costs, gates, all E prices and R14
cuts. Compare both design variants and the peer's independent projection
on the six common validated new cells (203–205,207–209), separately
structural and at identical measured baseline. No post-outcome choice,
no new fit; R0 uncertainty. Check zero ws increment and denominator.

## R17 — arithmetic matches; an enabled gate need not move a price

[R] `tools/codex_review_skprice4.py bf363edd51e` uses the frozen graph
for structure and an independent `estimate` for time. Reproduces 30
design structure prices and 180 anchor controls, including the old arm
(`3ad736bf4c1:graph/edits/graph-mag2-sk-frozen.json:cells`), both full
soft-L1 objectives and all 80 reported leave-one-problem-out fold price
calculations from the supplied coefficients. Costs A/B = 203.4693/120.1086;
LOPO .022191/.051695, so selection **A** follows the frozen rule, not
training cost. No optimization run, no claim of unique coefficients or
independent proof of which rows a solver saw. R16 still applies.

[R] `transfer` verifies anchor, edit composition and 5 price fields × 52
rows of `f2a9605eb73:graph/eval/graph-mag2-sk-e-predictions.csv:2` onward.
35 abstentions (20 G, 15 W); **17 priced, 14 nonzero** (7 C, 5 S, 2 P).
Two degraded C and one composed P are priced zero. The latter uses A
(`anchor_A_us` in `graph/measurements.csv:tags`) not the measured Q time,
and reports S/Q = (S/A)/(Q/A), not a subtraction of percentages. With
`ws_probe_us=0` this is one, not evidence for free stealing. Do not
collapse the three priced zeros into abstentions.

[R] R14 `e7432f412e4` counterfactual, `controls`: changing the transfer
floor alone moves 204/205 by +.023808/+.048816 pp (A), no others, none
for B. Adding the segment correction gives changes up to +3.287573 pp
(A) or +5.800502 pp (B), both on 201. Negative **design** tile prices
make fewer segments predict *longer* time. This sign is not proof that
bookkeeping itself accelerates a kernel. Conditional CPU controls only;
complete arrays in `graph/edits/codex-review-4-schedule.json:m3_control`.

## R18 — six matched M3 projections, three positive S controls

[R] `tools/codex_review_cross4.py bf363edd51e ec2f98f29d4` verifies the
independent SK schedule, affine parameters and 54 paired differences
and intervals in `graph/edits/codex-mech-cross-score.json:panels,structure_panels`.
`receipt` checks separate branch orders plus commit clocks: prior prices
`a1f964b879e`, M3 design `3ad736bf4c1` (16:38:01), explicit peer projection
`2398682d911` (16:39:46), publication of M3 timing `cadbe20211f` (16:42:34),
score `ec2f98f29d4`. The projection predates **publication**; it need not
predate acquisition. Treat as external ID replay, not another prospective
measurement. No retuning. Three ambiguous plus one unvalidated exclusion
agree (R14). All six pass both nulls ≤5%.

[R] Separate R0 paired CI, median absolute log errors. Fixed = peer
`codex-mech`; A and B = `graph-mag-2` **design**, not refits. Their
training limitations (R16) persist. Structure uses each model's own
clock; anchored uses the same observed incumbent.

| mode / rows | fixed | A | B | zero | fixed−zero CI |
|---|---:|---:|---:|---:|---:|
| anchored 203–205 | .16905 | .91182 | .51355 | 1.09179 | [−1.24044,−.43535] |
| anchored 207–209 | .08892 | .10236 | .12451 | .02641 | [−.03397,+.13101] |
| anchored all six | .13897 | .37866 | .30440 | .35070 | [−1.08159,+.11969] |
| structure 203–205 | .27124 | 2.02097 | 1.28873 | 1.09179 | [−1.20867,−.45093] |
| structure 207–209 | .07888 | .08998 | .12653 | .02641 | [−.04401,+.12316] |
| structure all six | .12725 | .69505 | .50721 | .35070 | [−1.01461,+.11184] |

The favorable S result is three distinct problems on **two** kernels
(K11 twice and K14 once). No general win, no switch or USO evidence.

[D] For `2f05030be2e` expect zero change in the price, conserved terms
and counts when replacing interval enumeration by the stated closed form
on its domain. Challenge uneven extras, wrong reduction/packing, scope,
missing/non-integer bindings, invalid workspace and anchor; distinguish
what a standalone arithmetic helper needs from evidence admission. Check
fixed-parameter S grouping by kernel as a sensitivity (same R0 bootstrap,
blocks renamed to kernel; not a replacement for per-problem scores).

## R19 — static fan-in is a useful count rule, not a timing gate

[R] `tools/codex_review_fanin4.py 2f05030be2e --faults` checks
`graph/edits/codex-mech-static-fanin.json:edits` and reproduces the
proposal through the scoped overlay. `fragments` matches counts, three
time terms and forecasts on 14/14 rows by interval traversal, independent
of `tools/codex_mech_fanin.py:counts,price`. Two positive controls and 51
invalid helper arguments (including uneven tree extras) behave as expected.
The input records are fixed upstream; these helper rejections do not attest
dispatch or prove a workspace allocation from geometry alone.

[R] Fixed anchored median absolute log errors and paired difference CI:

| support | problems | per problem fixed / zero | kernels | per kernel fixed / zero | kernel CI |
|---|---:|---:|---:|---:|---:|
| phase-2 S | 7 | .61122 / .42971 | 2 | .67212 / .43650 | [−.30177,+.77301] |
| P3 S | 4 | .41727 / .29873 | 4 | .41727 / .29873 | [−1.72437,+.58069] |
| M3 S | 3 | .16905 / 1.09179 | 2 | .18018 / 1.06050 | [−.92274,−.83789] |

Two kernels produce very few distinct bootstrap outcomes. M3 positives
do not transfer even at the point on the older panels. `noise_pct` in the
proposal is not uniform: e.g. 130 and P3 11/19 retain historical floors,
not the both-arm margin (R10/R12). The counts generalize within scope;
latency is still hypothetical. No independent measurement in this check.

[D] Next check `729b8a9d9a1:tools/codex_mech_bounds.py:ratio_interval,path_lines`
by endpoint/intersection math, not fitted exposure. For the bridge, cutting
IDLE_SERVICE must remove exactly its signed term and leave other paths
intact. Cutting priced partial service with unpriced replacement must yield
**no price**, never a zero contribution, wherever transfers are positive.

## R20 — feasibility within the service family, not a physical bound

[R] `tools/codex_review_limits4.py 2f05030be2e` checks all 43 records in
`729b8a9d9a1:graph/codex-mech/bounds.json:cases` plus six M3 intervals
(`ec2f98f29d4:graph/edits/codex-mech-cross-score.json:edits`). `inverse`
uses baseline-weighted interpolation of the endpoint percentages;
`envelope` propagates a set of symbolic (panel iterations, partial ops)
paths through the serial joins. No parameter fit. Intersect the measured
value ± the supplied margin, **not** a CI. Some fraction in [0,1] works
on 3/15 split, 16/21 historical SK and 5/7 P3, not necessarily a common
fraction. Removing all nonnegative SK charges except the common dispatch
still cannot explain 104 (no transfers) or 116/117 (unit exchange). At
least one endpoint must clear the relaxed upper time, which requires
partial/panel exchange ≤.455524 and ≤.415861 respectively (`caps`).
These are conditional necessary limits, not fitted coefficients or proof
that bytes were the cause. The 104 counterexample cannot be repaired by
a transfer-only coefficient.

[R] R12 sensitivity: P3 14/15/22 only (`audit` checks fractional source
nulls ×100, not a second percent conversion). Fixed .035339 vs .257120
zero, paired difference −.221781 [−.268337,+.334240]; no resolved win.

[D] Bridge faults: beyond R19 cuts, substitute an unpriced magnitude,
wrong sign, wrong endpoint or missing mandatory edge under an existing
ID and a missing UID on scratch objects. Distinguish replay of pinned
inputs from safety as a reusable graph interface. For `048df86e664` check
fit, selection and gates on exactly 30 pass/pass entries; preserve both
versions, recompute the 52 prices, count gate changes and remaining null
violations. No target-driven choice between versions.

## R21 — M1 guard fixed; M3 corrections verified; check M2 separately

[R] `tools/codex_review_mall_guard4.py 048df86e664 --published` now
refuses 16/16 cells and 4/4 freeze mutations (R13 closed on M1).
`tools/codex_review_skpass4.py 048df86e664` checks both the original
diagnostic and new pass/pass constants and prices. New source SHA-256
efa79bd87d6f… reconstructs at this revision with `CONST_PP_SHA = None`,
not directly at `model_commit` (`graph/graph-mag2-sk-constants-passpass.json:inputs`).
Same self-pin convention as R16. `tools/graph_mag2_sk.py:PROXIES` now
addresses R14. No early freeze or measurement was overwritten.

[R] `folds,verify_gates,summary,transfer` reproduce both 30-row objectives,
60 fold prices, gates and nine pass/pass new outcomes vs all ten. No skip
in either primary variant's recorded support. Primary selects A (LOPO
.03920 vs B .06218), P/C/S open. Filtering out 121/130 as well selects
**B**, P closes. 28-row sensitivity still weights by legacy reference
floor. Rechecked its full-model in-sample values, membership and gate
logic from the saved aggregates; unlike primary, `sensitivity_twoarm`
omits per-fold coefficients and predictions. Publish those separately
for LOPO audit without a refit. `graph/eval/graph-mag2-sk-e-predictions-passpass.csv:2`
onward: original → primary changes 47/52 ungated and 14/52 gated anchored
prices, **no** gate flips. Primary → sensitivity also changes 47/14,
with 3 P gate flips. Do not choose between these versions on E. The
pre-refit design A/B scores on nine new cells still use the original
30-row training containing skips; diagnostic only.

[V/D] `ad8d825786c:tools/graph_mag2_fill.py:400,439-444` guards the M2
freeze against working-tree drift, not the cells table. Apply R13's
audited freeze/ledger pins to **all** M2 consumers. Repeat corruption
tests with the proper Git context. Reconstruct GRID_FILL prices, UID,
geometry, peer support, 11 × 4 coverage, timestamps and paired floors.
Predeclare a fixed-coefficient cut `fill_bw_frac=0`: GRIDs with both
memory and compute fractions one must be unchanged; independently
compare multiplicative time ratios for base and edit, not a percentage
subtraction. Score same-denominator matched contrasts with R0 and
separate underfilled vs full; no search or post-hoc choice of arm.

## R22 — bridge works for frozen inputs; IDs alone do not price an edge

[R] `tools/codex_review_bridge4.py ad8d825786c 5e8aad9d9e8 --diagnose`.
`support` traces all seven `b279c6bc647:graph/codex-mech/bridge.json:p3_mid`
directly to the measurement ledger; none belongs to E, hence none to
E without K12. No exact P3 head-to-head. The 43 original prices and
closures reproduce; cutting idle service changes the three predicted
underfill comparisons and no others. Replacing unit exchange by an
unpriced service with new edge IDs makes all 17 transfer-bearing cases
unpriced. These are graph arithmetic checks, no timing.

[R] **Reusable boundary problem, not a claim of corrupt published data.**
`faults` on `stream/111/sk3/inc` against `tools/codex_mech_bridge.py:price`
gets an unchanged numeric price for 5/7 mutations. Keeping the UNIT ID
but changing `magnitude.form` to `unpriced`, reversing the sign, changing
the target to TIME, deleting `inc_uid` or deleting `sk3_index` all score.
Deleting the UNIT or workspace edge refuses. `check` uses pinned inputs;
the helper itself checks for missing IDs, then calls `forecast`, not an
evaluation of the supplied edge payload. For reuse validate required
normalized edge definitions (including endpoints, magnitude and regime)
and the exact trial binding, or limit the public entry to verified pinned
objects. A present-but-unpriced edge with actual transfers must not silently
recover its old coefficient. Recheck without `--diagnose`.

[V/D] `ad8d825786c:graph/edits/graph-mag2-m2-frozen.json:claims` C2 is
**f_c ≤ .25, faster than base by more than floor**. The emitted
`tools/graph_mag2_fill.py:cmd_score` claim instead tests base grid <64 and
minimum measured split vs `uso1` without its floor. This oracle is neither
C2 nor a predictive selection policy. Evaluate the declared C1/C2/C3 on
their actual support (including zero eligible cells if applicable) and
keep any oracle explicitly descriptive. Never pick a split from outcomes.

## R23 — GRID_FILL forecasts reproduce; the two clocks matter

[R] R22 bridge fixed at `e69ecd72dce`: rerun
`tools/codex_review_bridge4.py d6954fb6253 e69ecd72dce`. 0/7 corruptions
priced, original 43, cut 3 and guard 17 unchanged. Correct for the
enumerated sealed graph views, not a general graph compiler.

[R] `tools/codex_review_fill4.py ad8d825786c 3829472704d` verifies 8 →
16 unchanged-prefix M2 design (`a203ffda77e,d49194d85d3`), probe and
coefficient receipts `368b0573440`, then freeze `ad8d825786c`. Five
probes overlap E and were excluded; eleven admitted on nine compiled
indices. `bindings` checks names, index, UID, shape metadata and WG
geometry; `training` recomputes **objectives** on 20 legacy observations
from five problems (not optimization or unique coefficients). `estimate`
reproduces 44 × 3 prices and the primary graph paths, including 640,000
bytes/µs and 8gMN reduction bytes. C2 and C3 each have **three**
eligible problems. R21 `5f3e386c3a1` fixed-WGP-coefficient cut changes 18
of 44 prices, on [−124.510874,0] **percentage points**. A >100 pp
change is a difference of forecasts, not >100% latency savings.

[R] `comparison` verifies the peer's 33 split-vs-clamp prices, not vs
shipped: divide latency ratios before comparing. Six opposite signs
(`graph/codex-mech/peer-split-design.json:contrasts`): 10445 s4/s8,
10553 s8, 10638 s4/s8, 10603 s2. Even where fill credit is close
(10638 s8, −24.1962 pp WGP vs −26.4200 pp peer) the total can disagree.
Negative isolated fill cannot by itself establish a split win. The peer's
underfilled vs full distinction (18/15 contrasts) is not WGP compute fill.

[V/R] **Publication vs acquisition.** December 16 UTC−08 commit clock:
`ad8d825786c` 16:54:52; first M2 timing header 16:55:03; peer explicit
projection `5e8aad9d9e8` **16:56:09**. `rg --no-filename '^# cell='`
on the M2 raw `time_*.txt` headers already shows six earlier starts.
The peer rule itself (`a1f964b879e`) is older. Label M2 peer results
external replay of a prior rule, **not** a price file committed before
all measurements. No inference the peer saw the outcomes.

[D] Pin and replay complete raw manifest, isolate clocks, failed probes,
incomplete repeats and denominator choices. Verify total, group and
matched support; report direct within-repeat split/clamp sensitivity if
raw slots permit it. Reject failed validations even if an earlier stage
accepted them. Test R21/R22 faults first on a verified ledger.

## R24 — verification of the independent geometry correction

[R] `tools/codex_review_skpass4.py 741559b4631 --geometry` checks the
declaration `d6954fb6253` predates `graph/eval/graph-mag2-sk-r14-forecast.json`.
`geometry_check` independently matches all 600 changes: ten cells × two
partition hypotheses × five frozen parameter sets × two clocks × three
cuts. Maximum absolute joint changes (pp) 3.287573/5.800502 for designs
A/B, .369471 original replay, 3.392985 pass/pass A and 11.108153 stricter B.
These are the maximum changes on that fixed set, not guarantees or
performance measurements. Changing coefficients can even change the sign.

[R] `tools/codex_review_pub4.py --history --strict --tips d6954fb6253
e69ecd72dce 20384a43ac5` validates the archived data pin and finds no
new policy flags (53/95/96 distinct content blobs respectively). R4's
inherited-history caveat remains. No external execution by this review.

## R25 — M2 scoring still bypasses the ledger guard

[R] `tools/codex_review_fill_guard4.py 2438c7a8eb6 --diagnose` builds a
temporary, detached Git snapshot with the original receipts and positive
controls before and after faults. **15/16 damaged copies produce scores**:
missing, duplicate, reordered, wrong M/G/arm, invalid flag, failure reason,
partial repeats, impossible times, NaN, negative floor or foreign build;
only empty fails. `tools/graph_mag2_fill.py:m2_cells` does verify hashes,
but `cmd_score:512` opens `CELLS_CSV` separately. Call `m2_cells()` first
and use its returned rows, validate immutable freeze and input hashes,
retest without `--diagnose`. This is not an actual trial corruption.

[R] `tools/codex_review_fill_trials4.py 2438c7a8eb6 e69ecd72dce --raw`
checks the archive independently: `c3dcf2c46d1` 60 hashes, 16 probes,
44 complete timing processes, 528 adaptive slots (520 converged, four
stable, four noisy, nine CV >.20), same solution identity and pinned
launch path, **norm checks only**. First six process starts predate the
explicit peer projection. `767e3ab34dc:data/graph_mag2_m2_cells_gfx1201.csv:2,26,34`
start the three rejected quartets (>3% median |null|). **8/11** retained
(32 rows, median floor 1.0731%), not 7/11 as in the commit subject.

[R] `verify,panels` reproduce all nine published summaries and
`2438c7a8eb6:graph/eval/graph-mag2-m2-score.json:394` (R22 comparator
fixed). C1 row .163486 vs .186305 zero and .434439 nofill. Per problem
.183468 vs .186305 and .334701, paired differences' CIs [−.951679,+.140425]
and [−1.274783,+.002787]: **point only**. C2 true on three quarters
even against max split floor, not a prospective choice of which arm. C3
fails .280078 vs .153635 on the **one** retained separating problem.

[R] On 24 matched splits vs USO1, first compose the ratios (R23).
Per problem peer .185132 vs WGP .201060 vs zero .193377. Peer−WGP CI
[−.081964,+.155133]. Direct within-repeat pairing shifts labels up to
1.76168 pp and yields .191821 vs .206487 vs .199135. Neither beats zero
on all matched problems by interval. Underfilled subset alone yields peer
.147017 vs .941312 [−.979070,−.001771] but just four problems; check
kernel reuse, pairing and the new peer score before extrapolating.

[D] Next check both peers' M2 follow-ups and outcome dependence by kernel,
within-repeat ratios and omission of any individual problem (fixed prices,
no choosing favorite subset). For M4 demand frozen E forecasts **before**
timing including the GSU chain, as in A2; verify any bit checks bind
precisely the priced arm. For D0 verify no-pricing-drift and graph schema
from source, including partial/unpriced terms and constants.

## R26 — matched split checks close on the final mechanism branch

[R] `tools/codex_review_fill_cross4.py 8bf40fa2e9a ac875819498` joins
24 exact keys to R23 forecasts and R25 repeat ledgers. All **240** paired
intervals (5 panels × 2 endpoints × 4 controls × 6 alternatives) agree
with `1937bc5e0ca:graph/codex-mech/peer-split-score.json:panels,directly_paired`.
The 32–63 group is one problem, not a resolved contrast. On all eight,
omitting a single problem changes the sign in either direction (peer
minus zero range −.036732 to +.020242; direct −.049527 to +.034897).
`059a56b7b5e` adds only `post_hoc_dependence` to that score: verified
equal-kernel gap **+.037931** [−.459088,+.222696] over six pins. Three
of four underfilled problems use 10591; removing it leaves a peer
advantage of .001771 (.005116 direct) on **one** problem. No selection.

[R/D] `tools/codex_review_fill_cross4.py:witness`,
`1937bc5e0ca:graph/edits/codex-mech-cross-fill.json:order_witness`:
on 10591 g2 the common post service is 4,194,304 logical bytes and
the main term cancels; short minus long K is +.984820 to +3.939281 pp
for every shared exposure in [0,1]. Observed −18.413736 pp against
USO1 (−16.688936 after adding both floor proxies, not a CI). The graph
needs more than a shared idle coefficient; the residual does not identify
which physics to add. No peer M2 correction remains.

[D] Next: independently recover the E price and gate per MID from
`8bf40fa2e9a` before using its summary. Separate actual zero prices,
partial and fully abstained edits. R0 plus the declared 2,000-draw
protocol; also show **fixed** p3 on E without cap, without K12, without
either, with numeric non-placeholder index, with measured per-cell floor,
and without legacy exposure (row mask and whole-problem exclusion).
No thresholds selected on losses. Challenge the scorer with damaged
freeze/ledger/gate copies, identical-price controls, and check that E
labels cannot change the frozen price. Next M4/D0 as R25.

## R27 — E freeze reproduced; split form selection is conditional

[R] `tools/codex_review_efreeze4.py 3bf087d08f2`: immutable constants
`9f2e85cbc98` then `8bf40fa2e9a:graph/eval/graph-mag2-p3-e-predictions.json:inputs`
and forecasts then score `5fa30ac79d8`. 305 ordered E keys × both modes ×
two gate states **1,220/1,220** exact at six decimals. The non-stream
replay uses only edit/geometry and optional incumbent anchor, omits
measurement, note and tag fields, computes term differences with the
pinned core. Stream contrasts join the separately checked R24 freeze.
102 admitted, 203 abstentions. **44 admitted structure zeros** (37 SU,
4 column, 3 Stream-K) are not refusals. Only CHANNEL_CAMPING exceeds
1e−6 absolute log change in any non-stream row (166). E is not a
split-recovery test. `3bf087d08f2:notes/graph-mag-2.md:236` says fill
moves two substitution rows: check the *isolated* term, not a refit.

[V/R] `8bf40fa2e9a:tools/graph_mag2_p3.py:camp_rows,cmd_forms,lopo_fill`
chooses camping using per-problem LOPO, prices the memory band by a
**row** LOPO check, and fits camping on 124 rows / 99 problems. This
includes `uso1` for **all 13/13** split problems (5 legacy + 8 M2).
`lopo_fill` removes the held-out cell only from the second fit and passes
the **full-set** camping constants through `k0`;
`tools/graph_mag2_fill.py:fit,pred` → `tools/graph_core.py:log_cost`
uses those constants including `rho0` in GRID_FILL. Therefore .096294
vs .158019 (`graph/graph-mag2-p3-constants.json:290`) is conditional
split LOPO, not full-pipeline LOPO. Label it accordingly; for an actual
pipeline test omit the problem from both stages, including upstream
form choice. This does **not** put those kernels into E. No refit here.

[D] Next check R26 scoring and the M2 attribution by cutting only
`GRID_FILL → TIME` (set `fill_bw_frac=0`, no change to any fitted
coefficient). Graph prediction: identical active workgroups and service
fractions on both sides imply exactly 0 pp effect; expect 0 pp after
gating on all E. Also report scores on the 58 admitted nonzero structure
rows as a **descriptive**, price-conditioned sensitivity only; keep the
102 as primary. Check whether the ID scores and the E summary can be
regenerated from the reported pins without shifting semantics.

## R28 — held-out magnitude falls short; E cannot validate GRID_FILL

[R] `tools/codex_review_escore4.py 3bf087d08f2 --sensitivity` verifies
**396** panels and all **180** intervals in
`5fa30ac79d8:graph/eval/graph-mag2-e-score.json:E,sensitivities,by_*`.
Control prices from the archived `graph/eval/{predictions,graph-mag-predictions,graph-mag-sk-predictions}.csv`
by MID. Spearman with midranks. Multiplicity-weighted row medians
and duplicated problem votes, same problem order for all subsets as
the filtered first-seen E roster. Main 2,000-draw results (model / zero,
intervals on **problem differences**):

| arm | rows / problems | row | problem | 95% | rank |
|---|---:|---:|---:|---:|---:|
| anchored | 305/145 | .024231/.024693 | .022309/.022309 | [−.003960,+.002807] | .386680 |
| structure | 305/145 | .024641/.024693 | .022604/.022309 | [−.003890,+.003217] | .273621 |
| gated anchored | 305/145 | .023033/.024693 | .021432/.022309 | [−.004523,+.001068] | .415965 |
| gated structure | 305/145 | .023095/.024693 | .021571/.022309 | [−.004018,+.001363] | .255456 |
| priced anchored | 102/68 | .042683/.054914 | .030431/.042786 | [−.020612,+.008387] | .686697 |
| priced structure | 102/68 | .043256/.054914 | .030431/.042786 | [−.019353,+.011580] | .381156 |

[D] **Both criteria fail.** Neither ungated rank meets .549; priced
intervals include zero. No using the subset's .687 as the overall rank.

[R] R0 seed, anchored: E [−.003485,+.002879]; priced
[−.020397,+.007007]. Remove cap and peer K12: 253/141 overall,
rank .405255, .022197 vs .021571 [−.003298,+.002786]; 98/67 priced,
.029305 vs .042647 [−.019793,+.013263]. Strip all legacy-exposed
**problems**: 216/139, .022197 vs .021571 [−.003597,+.002971].
Nonzero priced only: 58/39, .069271 vs .065606 [−.047579,+.040259].
Summaries use the identical frozen prices, never new coefficients.

[R] Of 305 labels, `graph/measurements.csv:noise_kind` indicates 158
measured, 10 N/A qualification SD, 80 pooled, 41 fixed threshold and
10 treatment SD. Numeric indices: 166 gfx1201, 25 gfx950, 18 gfx942;
87 absent and nine nonnumeric (not interchangeable). The **secondary**
`R10_indexed_noncustom_floor` priced slice of 40/20 really does beat zero
with anchor: .043915/.161250 [−.249301,−.006804], but structure
.099951/.161250 [−.095454,+.024600] does not. Interrogate that result
without promoting the mask. R0 directly measured floors alone, priced
56/26: anchored .022178 vs .068764 [−.195128,0].

[R] R27 cut: `tools/codex_review_efreeze4.py 3bf087d08f2 --cut` changes
**0/1,220** forecast cells, including *ungated* substitution records
`m8ae8c3390f`, `m8f4044ccfa`. Both have **zero** GRID_FILL delta
(prices +.249206, +.459868% before and after). Correct
`3bf087d08f2:notes/graph-mag-2.md:236`; two nonzero forecasts are not
two GRID_FILL effects. R4 session-delta history clean through
`3bf087d08f2`, `ac875819498`, `d88fe8bb1ff`.

[D] Next check whether R10's anchored gain survives R0, removing peer K12,
removing zero forecasts, and separating by arch; report every mask.
Hold predictions fixed; separate any groups too small to resolve. Compare
admitted versus abstained supports; never select a new gate. R26 faults
and D0 audit follow. No new timings.

## R29 — one bounded positive, conditional on an incumbent anchor

[R] `tools/codex_review_escore4.py 3bf087d08f2 --reliability` uses
the **same** INDICES/NONCUSTOM/FLOOR rule as
`5fa30ac79d8:tools/graph_mag2_p3.py:cmd_score` (`R10_indexed_noncustom_floor`),
then the R0 problem bootstrap. All 40 admitted labels have *measured*
noise; 11 have a genuine zero price. Problem medians, with 95% paired
gap intervals:

| R10 | rows/prob | anchored / zero | interval | structure / zero | interval |
|---|---:|---:|---:|---:|---:|
| priced | 40/20 | .043915/.161250 | [−.244718,−.010445] | .099951/.161250 | [−.091203,+.024600] |
| without peer K12 | 39/19 | .031557/.092818 | [−.187985,−.005520] | .031557/.092818 | [−.067529,+.024600] |
| nonzero | 29/18 | .192479/.304871 | [−.314345,−.005523] | .314411/.304871 | [−.159334,+.082335] |
| gfx1201 | 26/10 | .257083/.262606 | [−.191015,0] | same | same |
| gfx942 | 5/5 | .056274/.229682 | [−.496242,0] | .168344/.229682 | [−.061338,+.103587] |
| gfx950 | 9/5 | .020193/.078935 | [−.087457,0] | .024163/.078935 | [−.067529,+.117592] |
| gate closed, test ungated | 106/39 | .012165/.010849 | [−.000839,+.011485] | .010983/.010849 | [−.002971,+.020914] |

[D] Real conditional evidence for prioritizing **checks**, but no
architecture alone resolves, no structure-only gain by interval, and
multiple secondary cuts. Not the registered 102/68 test. This says
nothing about per-kernel parity or bitwise guarantees.

[D] Next challenge the E score and repeat-freeze paths on disposable
copies. Distinguish altered **consumed data** (must fail) from damaged
metadata (provenance risk even if numeric inputs stay fixed). Good
control: exact regeneration under a new output path. Test overwritten
digest sidecars, damaged split, label/base/floor, immutable SK/legacy
prices, constants and graph version; no changes to published pins.

## R30 — D0 direct viewer renders a stale graph; rebuild fails

[R] In an isolated checkout at `3bf087d08f2` run
`tools/codex_review_d0build4.py 3bf087d08f2 --diagnose --browser`.
Direct `tools/graph_viz/generate.py` succeeds, but
`tools/graph_viz/rebuild.sh` exits **2** in step 3 before tests:
`stale graph references: edits/graph-core-retro-option-b.json`. The
tracked `graph/graph-v2.json` 3590d876688957f1, 81 nodes/210 edges
becomes 5f9f15ab4e2d55ee, **83/216**, adding `GRID_FILL`,
`archCaps.FillSlots`, four derivations and two performance edges.
Architecture, priors and counts also differ. The P3 metadata-only
verifier (`tools/graph_viz/p3_record.py:check`) passes step 2.

[V/D] `tools/graph_core_records.py:touched` lists edges sourced at
the action's nodes. `tools/graph_core.py:667` adds
`perf:SummationSplit->GRID_FILL` after the retro option-B actions were
recorded. `tools/graph_viz/replay.py:129` checks those historical lists
against **today's** overlay. Commit the rebuilt graph. Keep the historical
receipts immutable, verify against their own topology, and separately
validate today's additional edges. Do not weaken unrelated drift checks
or regenerate historical evidence pins. Rerun the full script in a clean
copy and require no tracked drift, including after viewer tests.

[R] `tools/codex_review_eguard4.py 3bf087d08f2 --diagnose`:
positive controls pass twice including exact regenerated E CSV.
All **20** damaged consumed data cases rejected by score or repeat
freeze. Three other mutations pass: changing just the sidecar filename
or emptying the JSON receipt still scores identically; changing the
generator (zeroing the CHANNEL_CAMPING term) writes a **different**
alternate forecast despite the recorded graph digest. This does not
bypass the original frozen CSV pin. Check graph digest against the
form record before repeat-freeze and check provenance separately from
numeric identity; the freeze is not a self-verifying provenance chain.

[D] Next audit schema migration and viewer receipts, stable ID/rating
construction, P3 byte equivalence, structured mechanism paths and D0
zero-price-drift controls. Recheck tips, M2 scoring, M4 and history.

## R31 — schema migration positive controls

[R] `tools/codex_review_schema4.py 3bf087d08f2` reconstructs the exact
bytes of `graph/param-graph.json` from the 456 nodes and 4,023 edges
at shared `9b1cc2fa33a` (identical to `c477dc8dae1`), using the rule
in `graph/schema-v2.md:29` independently of the builder. All IDs unique,
endpoints and evidence unchanged, all confidences and bases match:
658 high, 829 medium, 2,428 low, 108 unrated. These are support ratings,
not performance priors. All 208 historical overlay edge objects still
identical; two new MALL edges in the checked-in artifact (R30).

[R] `graph/edits/graph-core-p3-frozen.json` at `3a01f1bedde` equals
the `880050e8a71` bytes plus a single schema line. Checked all merge
blobs too. `graph/eval/p3_heldout.json:trusted_snapshot.rule` is the
only changed value in that score; no forecast, trial or metric change.

[D] Next test `graph/edits/codex-review-4-metadata.json` on historical
contrasts and following synthetic edits in memory. Same core, coefficients
and topology, switch only base IDs and confidence; expect 0 pp movement.
Requiring an unpriced KRing overhead in one direction means its inverse
must abstain too, including as part of a composite. For stealing added or
removed on Stream-K, require queue provenance whenever the queue toggles.
Match exactly the fired closures, sum log terms and verify all IDs in
the active overlay. Check direct and rebuilt instances separately, using
the M2 split as a witness even if no frozen viewer case activates fill.

## R32 — stale live graph reverses a split forecast; transition receipts lose edges

[R] `tools/codex_review_structure4.py 3bf087d08f2 --diagnose`:
all **1,026** historical cases have byte-equivalent Python result
objects (dictionary equality) under the base metadata change and the
same numeric prices with rebuilt overlay at viewer constants. All
returned log sums and edge references resolve. That control misses the
new fill path: `tools/graph_core.py:time_terms,predict` cuts an absent
edge into TIME. With `graph/graph-mag2-p3-constants.json:p3_constants`
on `m2-f16-2048x128x11008`, `USO=1; g=2` versus shipped, the
**checked-in** graph predicts **+4.421074%**, `cut_terms=['GRID_FILL']`;
**rebuilt** and compiled predict **−47.789463%**. Forecast difference
only, not a new timing or an E edit. The fix for R30 must commit the
actual rebuilt overlay and exercise a nonzero fill term.

[V/R] `tools/graph_core.py:predict` first-entry Stream-K branch names
QUEUE when WQS is on; the `_sk_transition` branch emits STREAMK alone.
Of 54 historical WQS toggles **27 omit queue edges** (4 `ws_SQ`, 23
`p3_SQ`). Removing stealing after `mbc1f81d0d0` also omits them despite
a −.555958% price. Emit the QUEUE edge IDs on transitions involving
stealing without double-counting the log total. `_structured` notices
only off→on KRing; reversing `m18d5e5c734` alone or with USO removal
returns 0%, **partial=false, unpriced=false**. Test both directions of
the unpriced feature, including mixed edits, and distinguish a pure
unknown from a numerical zero. Rerun without `--diagnose`.

[D] Next: verify D0 through original vs generated viewer including
rendered receipts, browser offline checks and strict historical-vs-live
edge topology controls; rerun R25/R30/R32 on follow-up commits. For
M4, examine the prediction ledger and guard it separately from M1–3.

## R33 — M2 fix verified; cap prices below the minimum floor

[R] `tools/codex_review_fill_guard4.py b2da5746e1c`: **0/16** damaged
M2 ledgers now score, with clean controls before and after. R25 closed.

[R] `tools/codex_review_cap4.py b2da5746e1c`: E `8bf40fa2e9a` → E
score `5fa30ac79d8` → M4 probe `608cbe8c748` → M4 freeze `c74d64f235c`
(17:23:01 PST). All 12 packets on one 10555 kernel, compiled reference
UID **366143595390346780**, f16 TN. Replayed the 13 source MIDs with
the P3 constants. The C/A, F/A, F/C latency percentages, in
`graph/edits/graph-mag2-m4-frozen.json:predictions` order:

| M,N,K | C/A | F/A | F/C |
|---|---:|---:|---:|
| 14336,512,4096 | −.246638 | 0 | +.247248 |
| 8192,512,8192 | −.187925 | 0 | +.188279 |
| 28672,512,8192 | −.160433 | 0 | +.160691 |

[D] C is uncapped column USO; F caps StaggerU at two on the same pin.
The only nonzero term is CHANNEL_CAMPING; unchanged S=2 and D_g=2
does not prove no reuse cost. All absolute forecasts lie **inside**
the minimum .5 pp floor, all gates closed. C1's resolved positive
requires a *larger* response than predicted. C4 (F/A ≤ +floor) is a
one-sided descriptive no-slowdown check, **not** a symmetric equivalence
interval. This is a test only, not fresh E; earlier cap labels were known.

[V/D] Prior to trusting C5: `b2da5746e1c:tools/graph_mag2_cap.py:parse_gate`
does not demand three ALGO / NONFINITE pairs; a missing nonfinite line
can default to zero. `bench/gfx1201/uso_col_parity_ab.sh:129` requests
three; `bench/gfx1201/uso_r2_gate_harness.cpp:609,641,653` compares
per-column hashes and increments `ran` only for repeat zero. Require
three complete pairs **and** ran=1, exact header, dtype/layout, M/K/N,
alpha, fill, arm, 512 columns, name and index. Distinguish equality of
hashes of bytes from collision-free byte comparison. `parse_ab` requires
a consistent UID only within a cell, not the expected UID for the pin.

[D] Next challenge both readers with dropped/foreign repeats, bad
geometry, failed/missing validations, status/CV, swapped path, index,
UID, kernel and full-cell/ledger substitutions. Check full original
96-slot, 27-trial coverage, manifest, available acquisition order,
ratios, medians, nulls and C1–C5. Use R0 intervals also on the six
direct contrasts grouped by three problems; one pin, no generalization.

## R34 — synthetic M4 gate and timing counterexamples

[R] `tools/codex_review_cap_guard4.py b2da5746e1c --diagnose` exercises
the target's parsers on synthetic controls in a private directory.
No run, no claim that original logs are corrupted. Healthy controls
before and after: all nine gate files pass, all 96 timing slots complete.

- **14/21** damaged gate copies still pass all nine. One or four pairs,
  missing ALGO or NONFINITE, wrong header index prefix, header USO,
  path, axis count, M, dtype, layout, fill, alpha, or ran=uniform=3.
  Full-match header and summary (not substring/`.*`), require three
  ordered NONFINITE/ALGO pairs for 10555, 512 columns, one algorithm,
  exact geometry and arm. `tools/graph_mag2_cap.py:load_reduced,score`
  also needs to pin or regenerate the committed gate table; membership
  alone cannot authenticate `passes`.
- **6/18** damaged timing pairs accepted as four complete repeats:
  min > mean, NaN CV, failed status, one or all cells with consistent
  foreign UID, or extra position `00` aliasing `0`. Validate canonical
  positions, adaptive fields, exact UID per index and complete slot set.
  Two more accept **three** repeats after a partial/absent fourth.
  This drops the incomplete repeat as predeclared, but is not full
  evidence under the review rule. Keep such diagnostics explicitly
  unqualified rather than using them for parity. Rerun without
  `--diagnose` for strict checks.

[D] Check R33 on the first complete pinned result, then mutate its gate
table and raw manifest independently of these parser controls. Continue
R32 viewer diagnostics and publication scans.

## R35 — the committed viewer is internally consistent, not current

[R] `tools/codex_review_d0build4.py b2da5746e1c --direct-only --menus --browser`
replays the **checked-in** graph with the existing
`tools/codex_review_viz3.py:parse,receipts,replay_menu`. Offline browser
passes with GPU disabled. One bound script, no browser request outside
the local document. HTML digest `e02634d201ed1515…`. The viewer agrees
with Python on 60 edits, 1,006 numeric, 20 partial, one illustrative
refusal, 2,092 menus, 13,046 ranked, 1,772 excluded, 3,975 pattern
matches and 16,110 finite recovery ratios. This positive control **does
not** close R30 (fresh build) or R32 (source coverage); a faithful
rendering of stale input can pass. Require both commands after repair.

## R36 — M4 evidence is complete despite the intake defects

[R] `tools/codex_review_cap_trials4.py 78550a77c99 --raw`: all 24
hashes in `data/graph_mag2_m4_raw_manifest.txt:2` agree with the
archive. First non-probe file birth 17:23:22 PST, 21 seconds after the
freeze commit. This is filesystem evidence, **not** embedded launch
timestamps. Freeze → first publication of measurements and scores together
at `78550a77c99` 17:29:06. All 12 attempts present, 96 slots with the
same bench version, 10555, encoded UID `0uR2wNK3i2jU`, solution and
symbol, correct shapes, adaptive fields and throughput units. Twelve
args probes with three packet word copies each. Unlike the probes, the
timings themselves do not print the internal word or loaded host hash;
role per slot is bound by the ordered harness and tables, not independent
dispatch tracing (`bench/gfx1201/uso_col_parity_ab.sh:66,141,183`).
85 converged, two stable, **nine noisy**, max CV 1.88915.

[R] Rebuilt all 27 complete pairs against
`data/graph_mag2_m4_gate_gfx1201.csv:2` and original logs: F and C pass
in all cells; A has two distinct column hashes split at column 256 on
each. F and C full output hashes differ from one another in every cell.
This is **within-launch column** evidence, not identity between kernels:
the gate used wide replicated columns with alpha 2⁻¹⁰, timings used
alpha 1. The gate binds index and symbol, not a printed UID or packet.
One hash over all repeats is not a proof for arbitrary values (R33).

[R] `tools/codex_review_cap_guard4.py 78550a77c99 --diagnose` with
encoded UIDs again gives 14 + 6 accepted faulty inputs plus two with
drops: R34 open. R25/R27/R28 text corrections landed at
`78550a77c99:notes/graph-mag-2.md:227,240,302`.

[D] Next R33 reduction, including the published minimum-time sensitivity
as post hoc only. Count each cell's complete repeats without a `noisy`
slot, signs and the worst paired null; do not refilter or replace the
registered reduction. Four paired repeats give at best two-sided
2/16 sign probability under iid fair signs; mirrored slots do not
necessarily give iid signs. Test whether altering gate digest, path or
summary can still publish a pass and check all positive controls again.

## R37 — real M4 result reproduced; a damaged gate can still publish a pass

[R] `tools/codex_review_cap_score4.py 78550a77c99 --raw` independently
checks the geometrically paired means and signed ratios, four-repeat
medians, nulls, measured floors and transfer references from
`handoff/col-band-cap.md:24`. Matches `data/graph_mag2_m4_cells_gfx1201.csv:2`,
`graph/eval/graph-mag2-m4-score.json:claims,post_hoc_sensitivity_min_us`
and `graph/edits/graph-mag2-m4-cap.json:edits,verdict` (all on that tip).

| M,N,K | C/A % | F/A % | F/C % | floor pp | repeats without noisy slot | worst abs N/O pp |
|---|---:|---:|---:|---:|---:|---:|
| 14336,512,4096 | −1.5479 | +1.6447 | +1.9713 | 6.7623 | 2 | 5.3920/8.4647 |
| 8192,512,8192 | +6.4748 | −4.9420 | −8.6766 | 3.8043 | 2 | 22.7979/6.4594 |
| 28672,512,8192 | +11.4307 | +.1996 | −11.3108 | 9.6655 | 1 | 11.5645/6.4893 |

[R/D] C1 false: 0/3 resolved positive; both larger workloads have
four negative F/C repeats and the graph's sign is **wrong** even on
the post hoc minimum-time sensitivity. C2 false: six direct rows tie
zero at .0334981; by problem .0559162 vs .0551133, paired gap
[−.0012347,+.0009405]. C3/C4/C5 true under their definitions.
The 8192 case is *faster* outside the symmetric floor; it passes C4's
one-sided criterion. Neither one-sided success on three correlated
problems nor wide transfer windows prove equivalence. The gates
support tested column uniformity only (R36), no cross-arm promise.

[R] `tools/codex_review_cap_guard4.py 78550a77c99 --score --diagnose`:
the original outputs reproduce byte for byte before and after. **12/14**
damaged private copies still write scores with `C5_bitwise.holds=true`,
including `nonfinite_max=1`, `refused=1`, `kernel_ok=0`, missing hashes,
one ALGO, wrong USO, wrong raw gate path, absent gate digests and failed
adaptive status rehashed into manifest. Only un-rehashed timing and kernel
damage fail. `tools/graph_mag2_cap.py:load_reduced,score` trusts a summary
flag. Bind all reduced files, manifest and gate digests to the original
release and derive pass from complete raw fields, not just `passes`.
This is **not** a claim of corruption on the published tips.

[D] Next verify follow-up guards, D0 and publication history. Inspect
active branch claims for any conflation of phase-3 model vs viewer
constants or of passing checks vs transfer. Validate handoff and graph
evidence references and final review reproducibility.

## R38 — gates and slots repaired, original manifest still needs a pin

[R] `tools/codex_review_cap_score4.py 1e7eb3bac05 --raw` again verifies
R36–37. The 18 new gate copies under `data/graph_mag2_m4_gate/` match
the earlier manifest and all numeric outputs are unchanged. Only
`full_coverage` and `caveats` added to the score.

[R] `tools/codex_review_cap_guard4.py 1e7eb3bac05 --score --diagnose`:
now **0/21** malformed gate and **0/18** timing cases pass as full;
two still score three repeats (incomplete by review rules, explicitly
flagged). All **14** R37 publication faults closed. Two of four extra
manifest faults still publish: duplicate manifest row, and changing an
E1 digest in all three raw repeats, its reduced row **and** the manifest
together. `tools/graph_mag2_cap.py:589,599,762` resolves the first
matching entry without an immutable manifest pin. Before `score`, bind
the whole manifest to `78550a77c99:data/graph_mag2_m4_raw_manifest.txt`;
require four complete repeats for the archived evidence or refuse the
claim. `check`'s later HEAD comparison cannot prevent publication.

[V] Handoff code pin `c2208e89851` is on `origin/pt/handoff-col-band-cap`,
not a shared-data pin. Shared reference `b7634a4361e` is an ancestor of
`origin/polymorphic-tensile`. Recheck history at final tips.

[D] Next follow up R30/R32/R38 and inspect branch evidence paths, graph
records and chronological support. Check local script syntax, executable
bits, scope, history and machine-readable evidence links. No new fit,
timing or kernel work.

## R39 — M1 replay guard verified; attribution control

[R] `tools/codex_review_mall_guard4.py 28dde2b14a0 --published --camp`
accepts clean controls and rejects all five R12 exploratory parser
faults, 16 R13 cell faults and four R13 forecast faults. Repeating
`c7fa8405e8d --camp --diagnose` still reproduces 4/5, 16/16 and 4/4 bad
admissions. The device header and expected config list were added to
the new parser control (`tools/graph_mag2_camp.py:parse`); there is no
retroactive forecast for `805781784a8`. Keep it exploratory.

[R] `tools/codex_review_pub4.py --history --strict` at MAG `8895e395e70`,
MECH `ac875819498` and reviewer `e7cb760f4b5`: 127/107/163 new blobs,
no scanner hits, 185/185 shared data files verified. R4 inherited-blob
caveat stands. `ruff check --select F` clean on all 38 new helpers.

[D] Next check “the priced-subset gain is Stream-K”
(`8895e395e70:sessions/graph-mag-2/STATUS.md:Summary`). Secondary
diagnostic only, frozen 102 priced E rows and R29 support, both modes:
replay R0 per family, omit one family at a time, and replace one
family's forecasts with zero **without dropping its problems**. Also
show per-architecture support, zero forecasts and measured floors.
Cutting a family's gated path predicts ratio one exactly on that family,
0 pp change elsewhere; the aggregate median need not be additive. Check
for overlapping problem labels. No new dispatch rule or changed floor.
Recheck open R30/R32/R38 on any revisions, with stale or missing
topology evidence refused, original numeric prices preserved and
incomplete repeats ineligible for claims.

## R40 — Stream-K carries the priced point; it does not validate camping

[R] R39 (`b2550534458`), `tools/codex_review_escore4.py 8895e395e70 --families`:
unchanged 396 panels/180 intervals. On the 102 admitted E rows, 62
problems belong to one family, six to two. Therefore adding the problem
counts of the three families overcounts E. R0 draws and absolute log
errors; CIs compare the two medians on exactly the same support.

| priced panel | rows/problems | rank | loss | zero | 95% gap |
|---|---:|---:|---:|---:|---:|
| Stream-K anchored | 17/10 | .856452 | .022178 | .085877 | [−.271020,−.025150] |
| Stream-K structure | 17/10 | −.538286 | .024726 | .085877 | [−.067529,+.082335] |
| column only, either | 11/6 | .942035 | .102451 | .109950 | [−.033651,−.002386] |
| SU removal only, either | 74/58 | .554513 | .035976 | .028480 | [−.002998,+.020318] |
| omit Stream-K, either | 85/58 | .595415 | .037102 | .029345 | [−.002832,+.019490] |
| zero only Stream-K, either | 102/68 | .536192 | .043256 | .042786 | [−.001550,+.019185] |

[R] `tools/codex_review_escore4.py:families` replaces one family's
forecasts with zero and keeps its observations. Anchored full minus
Stream-K cut −.012825 [−.027431,−.000037]; same structure point, CI
reaches zero. Column cut moves the aggregate median by **zero** despite
the within-family gap. SU removal cut *improves* the point by .001951,
but the full-minus-cut interval crosses zero. R10 anchored without the
Stream-K contribution is .161250 vs .161250. Only 17 priced Stream-K
rows (8 gfx942, 9 gfx950, three zero predictions) and all 85 others on
gfx1201: architecture and family are confounded. Secondary contrasts
only; no multiplicity correction or basis for gate changes.

[D] `7b4a6a37990:notes/graph-mag-2.md:587` attributes .687 to tier.
That rank is for the **mixed** anchored subset, not tier alone. Quote
.595415 excluding Stream-K, .554513 for SU removal alone. The next
line's attribution of the aggregate improvement to Stream-K is supported
as a numerical decomposition, not a causal claim. Its rank **reverses**
without the incumbent time anchor. Don't promote the positive 10-problem
slice to an architecture-wide rule.

[R] `tools/codex_review_cap_guard4.py 7b4a6a37990 --score`: R38 closed,
0/21 malformed gates pass, 0/18 timing faults enter even as three
repeats, 0/18 publication faults yield C5. `c77129fd70b` closed the
manifest fault before the low-level repeat guard. Rechecked
`tools/codex_review_cap_score4.py 7b4a6a37990 --raw`: R37 unchanged.
Use the narrow wording at `notes/graph-mag-2.md:453` in the summary and
recovery pattern too: one-sided no slowdown and 512 column hashes at
the gate alpha, not equivalence at all alphas or across launches.

[D] Next check graph-record references, cross-branch pins and D0 end
to end. Keep archival and current-topology validations distinct.

## R41 — which receipts travel with the branch?

[R] `tools/codex_review_pub4.py --records --strict --history --tips 7b4a6a37990 ac875819498 8626c43d34d`
checks changed `graph/edits/*.json`. `records` checks 11- and 40-digit
hex commit tokens in **string values**, relative project file references
(not symbol semantics), and structured path/digest pairs including
path-keyed mappings. `origin_of` checks ancestry, not just a local
object hit. `PEER_FILES` resolves MECH's cross-branch references; do not
substitute the local checkout. More specific timing and identity checks
are in the earlier mechanism sections.

| tree | JSON | distinct tokens | file references | path/digests | new blobs scanned |
|---|---:|---:|---:|---:|---:|
| MAG | 7 | 11 | 35 | 28 | 130 |
| MECH | 10 | 14 | 31 | 9 | 107 |
| reviewer | 6 | 53 | 61 | 0 | 172 |

[V] All resolve. That does **not** mean every commit is already merged.
MAG has eight own pins, two on the shared branch, and one handoff
(`c2208e89851`, R38). MECH has seven own pins, six MAG, one shared.
`7b4a6a37990:graph/edits/graph-core-p3-frozen.json:6` preserves the old
model and plan references. Both predate `d41ad64c59a`, but the two
`data/feature_enable_p3_frozen_gfx{942,950}.csv` blobs are identical at
`8f4c2e40182`, `d41ad64c59a` and the reviewed MAG tip. Replicate legacy
data from the latter shared pin, not by rewriting the receipt. R31's
schema insertion did not change those inputs.

[R] Three MAG digests require archived code: `tools/graph_core.py` at
`e5091c57a69` and `ed23745b09a`, `tools/graph_mag2_sk.py` at `3ad736bf4c1`.
They exist in MAG ancestry; source checkout drift is not a price change.
R4 inherited privacy exception still applies. No new session-delta hits.

[D] M1/M2 use `graph/edits/graph-mag2-m{1,2}-frozen.json:cells` and
separate `graph/eval/graph-mag2-m{1,2}-score.json:frozen,cells`. Ingest
both through their digests: freezing a price is not observing a result.
Keep the defaults abstaining where the primary paired interval reaches
zero. Next check any D0 revision against R30/R32/R35 and require refusal
of a modified legacy touched list, unknown edge ID or mismatched topology
pin; no change expected for legitimate historical numeric prices.

## R42 — do not collapse duplicated viewer pins

[R] R41 (`ba8828f465b`), `tools/codex_review_d0build4.py 7b4a6a37990 --guards --diagnose`.
On disposable inputs the generator passes the unmodified controls before
and after the seven cases. It refuses a wrong legacy digest, wrong v1
topology pin and four changes to historical references, **even with the
changed record rehashed**. Those changes drop an edge, add an unknown
one, inject the later GRID_FILL edge, or add an edge to the empty base.
Only one malformed input renders: prepend a conflicting digest for the
same filename to `tools/graph_viz/evidence.sha256`. The dictionary in
`tools/graph_viz/generate.py:Inputs.verify_evidence` silently takes the
last pin. Require exactly one well-formed line per filename before
building the dictionary. This is a guard defect, not evidence of altered
prices. R32 rerun on the same revision still reproduces all three
missing-edge cases and the stale overlay.

[D] Recheck R30/R32/R35/R42 together after D0 changes. For the E support
check, distinguish *schema* validity (paths, SHA, stable IDs) from
*identifiability*: for a fixed published contrast the independent
reference latency must not include its edited measurement. Trace every
priced Stream-K anchor to the published denominator; compare fixed-gate
structure minus anchored, R0 paired losses, E and priced Stream-K only.
Replacing the anchor by its structural estimate should change no other
family's price (R40); no rank tuning or additional masks.

## R43 — the anchor is the measured incumbent, not the edit

[R] R42 (`a0e4134d5d1`), `tools/codex_review_escore4.py 7b4a6a37990 --anchors`.
On `9b1cc2fa33a:graph/measurements.csv:426` onward, all 17 priced
Stream-K family forecasts use an incumbent time. The 14 P2 rows map
via `source` to matching plans and incumbent means in
`data/feature_enable_p2_measured_gfx942.csv:3,7,12,15,16` and
`data/feature_enable_p2_measured_gfx950.csv:2,5–10,17,18`. All have
pass/pass, successful launch, StaticGrid and 12+12 calls in six blocks.
Five floors exceed 5% (one 53.31%, two 12.41%, two 11.07%); a measured
floor does not imply a precise label. These are table checks, not proof
of dispatch from a UID on every historical run.

[R] The other three are `data/codex_ws_measured.csv:8–10`, tied to
`data/codex_ws_plan.json:12`, `data/codex_ws_pins.json:pins` and the
40 `data/codex_ws_slots.csv:cell=12` rows. `queue_times` verifies three
validation records and one witness against the UID/index bindings, and
replays all six mirrored permutations (36 times). A, Q and S means are
20.71575, 12.4010417 and 12.87815 μs. Incremental S/Q correctly scores
against measured Q, but its *model* ratio divides two forecasts each
anchored to A (`tools/codex_review_skprice4.py:transfer`). This is not
reuse of S as input. The initial one-clock-per-problem check failed:
gfx942 128×128×640 also has a separate 20.298 μs A in the P2 run
(`graph/measurements.csv:432,490–492`). One clock per acquisition,
**11** source groups but **10** resampling units. Do not split the
problem to increase power or interchange the two clocks.

[R] Anchored → structural with gates fixed moves 14 prices, only in this
family. R0 structure minus anchored median error on E: .0215710 vs
.0214317 [−.0010243,+.0018842]. On the 17 rows alone: .0247260 vs
.0221779 [−.0143415,+.3485309]. R40's reversal of rank is real; this
is not a resolved magnitude gain for the anchor. Incumbent and edit were
measured in the same historical trial. The evidence supports conditional
prediction given that reference, not a forecast before acquisition.

[D] Next verify final D0 receipts and test a graph-identity control:
adding and then removing a modeled queue feature with identical
structural clocks should return to the same state and a zero sum of
log changes. Check reciprocal pricing only where both directions claim
to be complete, and trace refusals or exclusions rather than dropping
them. Do not confuse the test with USO validation or kernel timing.

## R44 — reciprocal queue prices despite asymmetric provenance

[R] R43 (`80e28e2f211`), `tools/codex_review_structure4.py 7b4a6a37990 --cycles --diagnose`.
On all four `ws_SQ` and 23 `p3_SQ` operations in `graph/measurements.csv:edit_id`,
the structural A→Q→S price equals direct A→S and Q→S→Q returns to
the original effective Stream-K state. Maximum residual across the 54
log identities: 6.94e−18. No refusals or partials. Yet all 27 incremental
and all 27 reverse receipts lack QUEUE provenance, unlike direct A→S
(`tools/graph_core.py:predict,_sk_transition,_structured`). Preserve the
numeric values; repair attribution only. No anchored cycle is asserted:
the reference clock would have to change with the base state.

[D] Next cut `perf:QUEUE_ATOMIC->TIME` on the same 27 transitions.
`tools/graph_core.py:SK_TERM_CONST,time_terms` associates it with
`ws_probe_us`. The cut should null the incremental charge (0 pp), leave
A→Q unchanged and compose to A→S with the same mask. A cut edge is
not live evidence: count any removed ID still listed in the structured
mechanism IDs separately from numerical discrepancies. No new scores,
timing or coefficient choices. Continue to check D0, final pins and
regression tests.

## R45 — cut clears the charge, not the edge link

[R] R44 (`a8ffc1e59f3`), `tools/codex_review_structure4.py 7b4a6a37990 --cycles --cut --diagnose`.
Remove just `perf:QUEUE_ATOMIC->TIME` from the supplied graph. The mask
is recorded in `cut_terms`, the incremental charge is zero in both
directions on all 27 cells, Q/A does not move, and S/A equals Q/A.
Yet **27/27 direct S/A** receipts still cite the removed edge in
`structured.mechanism_edge_ids`. This concerns a supplied cut graph, not
the unmodified trial ledger. `graph/schema-v2.md:222,288,294` describes
term-level cuts and the viewer's refusal of dangling IDs. At
`tools/graph_core.py:_structured` label cut terms separately and keep
only live IDs in the linkable list, or explicitly distinguish canonical
from active IDs. Preserve R44's reciprocal prices. R32 concerns **missing**
links on uncut incremental transitions; adding all canonical IDs to every
transition would not solve this second issue.

[D] Before signing off, repeat the CPU-only archived suites at the
current tips: holdout/import, M1–M4, independent ID, both peer bridges,
paired scores, gates and publication. Compare later changes to the
checked paths and re-run affected tests. No GPU reprofiling needed.

## R46 — steering change and structural review contract

[V] Steering received at the R45 publication checkpoint; it supersedes
that checkpoint's no-steering footer. Close MECH and add `pt/codex-struct`
alongside MAG. `cbc30b578f0:orchestration/specs/codex-struct.md:1` names
four error mechanisms. `git merge-base --is-ancestor ac875819498 9d9d52d31e7`
and `git diff --quiet ac875819498 9d9d52d31e7 -- polymorphic-tensile/`
both pass from the repository root. The MECH publication is unchanged
in the merge. `tools/codex_review_pub4.py --records --strict --history
--tips 7b4a6a37990 ac875819498 0a086441018` after merge: all 107 new
MECH blobs clean, 10 records, 31 file references and nine bindings; eight
pins now on the shared branch and six on MAG. Final MECH verdict R26
unchanged. Drop as an active target; retain archival controls.

[D] R0 extends to STRUCT. Before evaluating it:

1. Reconstruct the four graph edits, coefficient units, physical sign and
   boundary behavior. Contrast against the *unchanged* predecessor and
   ratio one using each edit's own reference. Separate true model changes
   from stale serialized overlays. Check same-incumbent identities.
2. Check prediction, ID contract, split and coefficient blob order against
   new evidence (including any available timing receipts), then freeze
   order against score. Reading a pre-existing outcome after a commit
   is retrospective, not a prospective run. The 10591 and 10555 examples
   named in the spec are design exposure, not fresh tests of the repair.
3. Cross ID sets with MAG by reference pin and architecture/type/tile/DU,
   not by filename or problem alone. Count every attempted pin as exposure;
   separate legacy fits, M1–3, M4 observations, E, and unknown aliases.
   Audit any use of shared ID-derived constants and report shared problem
   keys even when the declared kernel rule passes. No fitting on E.
4. Require a predeclared held-out score per physical problem pooled and
   by family, signed cost and rank, R0 paired gap intervals vs zero and
   the unmodified graph. No success by dropping unfavourable rows,
   pooling away a family regression, or counting shared pins as
   independent. Inconclusive is not evidence of no harm.
5. Recheck failed validation, UID, index, path and repeats on any new
   acquisition. For accepted edges require schema, Python/viewer replay,
   recovery pattern and handoff impact. No independent benchmarking,
   tuning or product code by reviewer. MAG remains in scope.

## R47 — preflight exclusion keys for STRUCT

[R] `tools/codex_review_struct4.py 7b4a6a37990 --list` prints every
MAG reference pin and macro key by role. Optional `--library DIR`
checks local release metadata (64 unique reverse UID mappings; not
historical launch proof). `pool,probes,stream` bind the keys to the
plans and probes at `9b1cc2fa33a:data/graph_mag_*` and
`7b4a6a37990:data/graph_mag2_*`; `holdout` verifies the E lock. Rows
counted as legacy exposed share their macro key or reference pin with
**any** earlier ID probe. A numeric gfx942 scoped index is not a global
key. Control matches include attempted but unretained cells.

| group | attempts | local pins | tile keys | legacy exposed | E exposed |
|---|---:|---:|---:|---:|---:|
| MAG M1 | 22 | 7 | 6 | 22 | 0 |
| MAG M2 admitted | 11 | 9 | 8 | 9 | 0 |
| M2 probe only | 5 | 4 | 2 | 0 | 5 |
| MAG M3 | 10 | — | 5 | 10 | 0 |
| M4 observations | 3 | 1 | 1 | 0 | 3 |

[D] Use union, not intersection: M1 pins 9477, 10434, 10435, 10451,
10472, 10475, 10613; M2 10445, 10463, 10515, 10553, 10591, 10603,
10604, 10613, 10638. Report the five M2 probe-only attempts separately
(10541, 10573, 10602, 10625); they did not train the model. Treat
M4 10555 as pre-read design exposure; not new ID for E. An index miss
is insufficient: also check `arch|A type|MT0|MT1|DU`, reference UID
and the legacy ID groups via `matches`. This list is an exclusion rule,
not a request to screen benchmarks for winners.

[R] The R45 regression run started before target reassignment with
MAG `7b4a6a37990`, MECH `ac875819498`, reviewer `0a086441018`. All 32
commands exited 0, including `tools/codex_review_eguard4.py --diagnose`
which **reports** R30 rather than asserting it is fixed. Remaining D0
exceptions R30/32/42/45 are separate. Replay by using the usage line of
`tools/codex_review_<name>4.py` with those pins and the flags indicated:

- `score --legacy`, `pub --strict --history --records`, `holdout --faults`,
  `identity`, `mall`, `mall_trials --raw`, `mall_guard --published --camp`,
  `fill`, `fill_trials --raw`, `fill_guard`, `fill_cross`, `skplan`,
  `sktrials --raw`, `skprice`, `skpass --geometry`, `cap_score --raw`,
  `cap_guard --score`, `efreeze --cut`, `escore --sensitivity --reliability
  --families --anchors`, `eguard --diagnose`, `schema`.
- `local --published`, `remote --guard` (archive only), `id`, `model`,
  `transfer`, `provenance`, `mech --raw`, `limits`, `fanin --faults`,
  `bridge`, `cross`. This closes the already-running archived replay,
  not a resumption of MECH as a target.

## R48 — schema names are not interchangeable

[V] `cbc30b578f0:orchestration/specs/codex-struct.md` deliverable 3 says
“graph-v2 schema 2”. Both that base and `7b4a6a37990:graph/schema-v2.md:1`
say `polymorphic-tensile/graph-v2/3` for the mechanism overlay.
`tools/graph_viz/generate.py:V2,Inputs.read` enforces that schema.
**Schema 2** applies to `graph/param-graph.json` after MAG's base-edge
migration (`7b4a6a37990:graph/schema-v2.md:28`, R31). Do not downgrade
the overlay. Use stable edge IDs, explicit signs, magnitude and regime;
test a rebuild, not just a direct rendering of the submitted graph.

[D] `tools/codex_review_pub4.py --active --history --strict` now checks
MAG, STRUCT and review, starting STRUCT at the spec commit to avoid
crediting 53 inherited MECH paths. Add `--records` once edits exist.
Original `--tips MAG MECH REVIEW` mode preserved for R4–R47. The shared
branch now includes MECH, so its former own pins report as shared. The
R46/R47 policy is unchanged. Next check STRUCT reservations at first
publication, including distinctions between observations, constants,
test labels and priors. Continue checking MAG revisions.

## R49 — narrowed cap statement and corrected rank attribution

[V/R] `65a93e8692b:notes/graph-mag-2.md:506,590` now reports one-sided
no slowdown, the specific alpha and hash scope, and distinguishes
the mixed .687 from the non-Stream-K .595. R40/R43 text addressed.
`tools/codex_review_cap_trials4.py:provenance` verifies the only M4
record change vs `78550a77c99` is the `evidence_scope` key at that
revision; checks all later copies against it. Both the score and graph
record regenerate byte for byte under `tools/codex_review_cap_guard4.py
65a93e8692b --score` (0/57 bad admissions). Raw M4 checks at `7b4a6a37990`
and `65a93e8692b` agree with R37. Carry this wording into the final
session summary; the shorthand in `sessions/graph-mag-2/STATUS.md:Summary`
at the latter pin is still broader.

[D] For interpreting any reuse of archived data by STRUCT, predeclare
a set-accounting control using R47. Start with the 893 eligible historical
rows. Count intersection by reference pin OR tile with MAG M1–3, then
also its legacy ID probes; separately add M2 probes not admitted and M4
exposure. Account for E and reserved problems already named in MAG's
protocol. Report unknown-index support and problem spillover. This
describes exposure, not a new evaluation mask or demand that two studies
have disjoint **evaluation** data. A published old outcome can test a
fixed rule retrospectively but is not a new prospective observation.

## R50 — disjoint reservations; no proof of acquisition yet

[V] `056a9856db3:sessions/codex-struct/STATUS.md:3` reserves 10580 and
10450 for ID, eleven other pins for testing. It changes only that status
file from `cbc30b578f0`. This establishes the reservation, **not** a
price freeze. `tools/codex_review_pub4.py --active --history --strict`
passes the first publication, no evidence of measurement there.

[R] `tools/codex_review_struct4.py 65a93e8692b --archive --reservations 056a9856db3`
(`reservations,resolve,archived`). On the same local release as R10, 13
distinct symbols, tiles and reverse-mapped UIDs, all f16 TN. No hits
against R47 (including rejected probes, prior ID, M4 and E). ID:
10580=96×128×32, UID `0uR2wNK3bnUY`; 10450=64×64×128, UID `0uR2wNK9bXvs`.
Test list and provisional bindings in `graph/edits/codex-review-4-struct.json`.
This is a reference-build check; missing historical UIDs and alternative
index spaces still limit a claim about physical identity. Recheck the
actual plan, loaded kernels, exact paths, times and any exclusion.

[R] R49 accounting (`89998c359a0`), **sequential**, not independent
counts. From `9b1cc2fa33a:graph/measurements.csv`'s 893 eligible rows:

| subtract any overlapping key | removed | remaining rows/problems | remaining nonnumeric index |
|---|---:|---:|---:|
| M1–M3 | 267 | 626/191 | 125 |
| prior MAG ID probes | 311 | 315/147 | 96 |
| M2 probes not admitted | 11 | 304/144 | 88 |
| M4 keys | 55 | 249/144 | 88 |
| published E keys | 249 | 0/0 | 0 |

[R/D] Of the last 249, 239 are themselves in E; ten share E keys on
the two reserved designs (`tools/codex_review_holdout4.py:DESIGN`).
M1–3 leave 22 rows on problems shared with those sets even after a
kernel purge; the M4 step similarly leaves 12. Do not equate disjoint
kernels with unseen problems. This does not invalidate a retrospective
E comparison. It does rule out labeling an eligible legacy ledger kernel
as wholly unexposed to both prior MAG identification **and** evaluation.

[D] Next inspect STRUCT's first actual design/freeze: require disjoint
kernel *and* report problem overlap, one denominator per contrast, graph
signs and units, no unsupported coefficient search. Check any frozen
arithmetic and boundary-case identities independently. Require primary
scores and unfiltered coverage, not just the best post hoc mechanism.

## R51 — MAG's exclusion union agrees; retention is not validation

[R] `tools/codex_review_struct4.py 346ddd09c3a --registry --reservations 056a9856db3`
checks each source digest, E membership keys, all 196 attempts against
R47, legacy/E exposure flags, group sets and the union. 36 macro keys,
44 solution keys, 19 encoded UIDs; ID and test bindings match the R50
record. UID coverage is **not** exhaustive: the legacy camping and split
groups and M1 have no published UID lists. Keep the tile and pin checks.

[V/D] `346ddd09c3a:graph/eval/graph-mag2-sets.json:3848,3876` places 210
with `retained=true` under a pass/pass role, but the two validations
are `skipped(size)` (`data/graph_mag2_sk_idset_gfx942.csv:11`).
`tools/graph_mag2_sets.py:groups` copies timing retention, not validation
eligibility. Keep all ten keys excluded, including 210. Label the role
as attempted or add an explicit fit-eligibility flag (9/10), and do not
use the registry as labels. The primary pass/pass fit **already** excludes
210 (R21), so this correction predicts no change in price or membership.

[D] Next verify the published registry reader rejects changed digests
and unbound identity keys. Reconcile STRUCT's experiment definition with
the reserved release and graph gates. In particular, distinguish a
mapping intervention from an edit only of stagger extent: absent a
mapping change, a path that only remaps should have zero cost, and
effective rather than requested extent controls placement. No launches.

## R52 — D0 and registry corrections verified

[R] `5318d6bf017` closes the D0 parts of R30, R32, R42, R44 and R45.
Reproduce from this review branch, one command per row:

| command under `tools/` | result |
|---|---|
| `codex_review_schema4.py 5318d6bf017` | 4,023 base IDs, 83 nodes / 216 overlay edges. No existing edge changed; P3 schema insertion only. |
| `codex_review_structure4.py 5318d6bf017 --cycles --cut --compare e85d26a48c5` | 1,026 exact prior-price and refusal matches; no lost links on 54 toggles. Reverse KRing alone and in composite now partial and unpriced. R44 reciprocal residual ≤6.94e−18. R45 cut is explicit, zero increment and no dangling ID. |
| `codex_review_d0build4.py 5318d6bf017 --browser` | No overlay or pin drift. 21 tests pass, offline browser clean; direct and rebuilt HTML identical, sha256 `b6e20e8d5fa8843a295c7e23826c4774e43301cde296518d1b81b4ca3dba8375`. |
| `codex_review_d0build4.py 5318d6bf017 --direct-only --menus --browser` | 1,027 cases, 2,092 menus, 16,110 recovery ratios match Python. Same digest and offline check. |
| `codex_review_d0build4.py 5318d6bf017 --guards` | Refuses all seven R42 faults, including the duplicate pin. |

[V/R] `graph/graph-additions.json:historical,additions` binds `4b7f69db69d`
plus three later deltas. `tools/graph_viz/additions.py --self-test` in
the same isolated workspace (`tools/codex_review_d0build4.py:workspace`)
accepts the real history and refuses six forged ledgers. The stale
10591 g2 K11008 witness is **−47.789463%** with p3 constants for
committed, rebuilt and compiled graphs. This restores computational
agreement, not physical validity. No change to R28's E verdict or
R30's separate repeat-freeze provenance caution.

[R] `tools/codex_review_struct4.py 34a55cd11db --registry --guards
--reservations 056a9856db3`: R51 closed. All 40 Stream-K entries now
distinguish timing and fit; pass/pass 21/30 legacy and 9/10 new,
including `graph/eval/graph-mag2-sets.json:4054` retained but not fit.
All 196 roles, keys, input hashes and R50 bindings checked. Registry
reproduces, 22 native faults and 23 independent source, identity and
union mutations refused. The previous registry at `e85d26a48c5` already
refused the same 23 faults. `91ee0f3cf9d:sessions/graph-mag-2/STATUS.md:Summary`
also narrows the M4 claim. `e85d26a48c5:notes/graph-mag-2.md:6.3`
correctly separates the new paired F/C test from the older separate
panels (`handoff/col-band-cap.md:40`, `bench/gfx1201/uso_col_parity_ab.sh:65`).

[D] Continue to verify MAG's publication and the independent STRUCT
design. Keep the repaired topology as an implementation check only;
do not score it as another statistical mechanism.

## R53 — prospective controls for the registered experiment

[V] `29b3a5e09e4:notes/codex-struct.md:1` defines the three ID, 22 test,
five design and seven-block contract. `0cb92e8c984:tools/codex_struct/topology.py:binding`
now names the exact panel and code registration. No timing receipt
present in the diff `cbc30b578f0..0cb92e8c984`. R0/R46 apply.

[D] Before the next replay, lock these additional checks:

* Reconstruct pin fields from the release, and exclude R47 and all
  863 earlier local problem rows for ID/test. Count *unique* problems
  and pins, shared pins across split subgroups, exact group and split
  sizes. Derive effective extents and both drivers, not just requested
  SU. Probe one bad UID, symbol, index, shift, occupancy, launch shape,
  incomplete registration and duplicate field on scratch copies. Separate
  git-only table consistency from release and downstream digest checks.
* Replay the pinned P3 graph and the stale graph on each design, ID and
  test problem; compare edited/shipped ÷ reference/shipped with the
  result of editing the reference itself. Neither stale nor shipped is
  the null. A metadata fix should change zero prices. Only fill-sensitive
  split contrasts should move when the missing edge is restored.
* Audit the registered ID, admission and decision rules as written
  (`29b3a5e09e4:notes/codex-struct.md:Endpoints and admission`). For
  accepted-looking scopes also hold out each pin in turn **without
  refitting**, report sign of the remaining point gap and R0 intervals
  over per-pin median losses. Compare with the registered ablation,
  unadjusted prior and repaired P3, retaining all admitted problems. Count
  whether a zero result is an actual prediction or a fallback. Contrast
  short minus long only within complete pairs. Resampling problems is
  not resampling independent releases; diagnostics do not change the
  preregistered gate. No alternative knob, ID estimator or winner search.

## R54 — independent panel and denominator replay

[R] Protocol `b42873bb974`. Run `tools/codex_review_struct_panel4.py
0cb92e8c984 --guards` (`registration,release,exclude,geometry,controls,guards`).
From `056a9856db3` the immutable panel precedes the immutable topology
receipt (`29b3a5e09e4` → `0cb92e8c984`). All 15 decimal UIDs reverse
to their own local indices, symbol SHA and launch metadata. 15 distinct
tiles with DU, f16 TN, WGM8, static grid, SU32, GA2. Of 25 ID/test
problem keys, zero matches to MAG (R47, including rejected probes and
253 E rows on 117 local problems), zero to 863 rows on 174 local
problems in `cbc30b578f0:graph/measurements.csv`. There are 192
non-numeric pins in the latter; this is a shape check, not proof of
every historical kernel. R50 identity result unchanged.

| test scope | problems | independent pin keys | initial groups and intervention |
|---|---:|---:|---|
| cap | 6 | 2 | 128 or 64, three each; two N tiles |
| under | 10 | 6 | 8 (three pairs) or 40 (four singles), g2 |
| full | 6 | 6 | 64 or 128, three g2 and three g8 |

[D] 10431, 10495 and 10501 cross under/full. 10642 crosses the two under
subgroups. Not a leak into ID: IC uses 10580 (192 groups); IF, IU use
10450 (64, 16). But 22 problems are only 11 test pins. Don't interpret
the six cap contrasts as six observations of transfer to a new kernel.

[V/R] `34a55cd11db:tools/graph_core.py:effective_su,e1_start_count,apply_edit`:
all 30 cases have ≥32 usable shifted K steps before the edit. Cap: driver
N→M is **common** to both arms; 2→32 distinct stagger starts for C,
then 32→2 for F. E1 returns 2 for those ten cases and no proposal
elsewhere. Neither new cap pin nor IC qualifies for the automatic
handoff (`c2208e89851:projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:useTwoTileColumnBand`,
UID 366143595390346780 only). Split: both arms have zero stagger and a
single stagger start; g independent split starts are a separate effect.
Full M/N/K tiles except the design controls D4–5 (partial N). None of
this is proof of a subsequently loaded packet or a bitwise claim.

[R] The graph's direct edit of the reference agrees with the ratio of
the two shipped-relative prices on all 30 cases in **both** topologies.
Exactly 13 prices change on restoring GRID_FILL, all underfilled:
IU, ten tests, D4–5. D4 is −47.789463% vs shipped, +0.014697% clamp
vs shipped, −47.797135% vs clamp. `tools/codex_review_pub4.py --active
--history --strict --records --tips 93b9a4c7398 0cb92e8c984 b42873bb974`
binds all eight topology inputs at their respective origins. Rebuilding
the control does not count as testing a structural repair on hardware.

[R/D] `0cb92e8c984:tools/codex_struct/panel.py:read_pins` uses the
panel itself as pin input in the git-only table check. Of 12 damaged
panels, it **accepts six**: empty UID, foreign unique UID, altered symbol
digest, zero occupancy, changed shift and boolean waves. `--release`
and `tools/codex_struct/topology.py:binding` each refuse all 12. This is
not a forecast bypass or evidence of corruption in the original panel.
Keep the frozen registration immutable. Use `binding`, not bare
`read_pins`, in all measurement and score paths. Document this difference
in the git-only invocation; the default check alone is not an identity
gate.

## R55 — MAG publication and STRUCT prior contract

[V/R] `387bb31a581:sessions/graph-mag-2/STATUS.md:Done` correctly
reports a negative. Only that file and `notes/graph-mag-2.md` changed
since `34a55cd11db`. `tools/codex_review_pub4.py --active --strict
--history --records --tips 387bb31a581 0cb92e8c984 874d9d5feaa`:
50 MAG commits, 151 blobs, no new privacy flags, seven records, 35
citations, 28 path/digest pairs. Four unversioned source digests bind
to earlier branch versions, not to tip. The shared data pin verifies.
At `387bb31a581`, rerun these tools under `tools/`:

* `codex_review_escore4.py 387bb31a581 --anchors` matches 396 panels,
  180 CIs. P3 rank .386680/.273621, below .549; gated anchored median
  problem loss .0214317 vs .0223093, paired gap interval
  [−.0045229,+.0010682]. Priced-only interval [−.0206116,+.0083867].
  R40 and R43 hold. The final MAG claim is appropriately narrow.
* `codex_review_efreeze4.py 387bb31a581 --cut`: all 1,220 prices match,
  no E forecast detects a cut of GRID_FILL. This is not a positive test
  of fill transfer. `codex_review_eguard4.py 387bb31a581 --diagnose`:
  exact clean freeze; 20 consumed-input faults refused. Filename and
  JSON receipt metadata still not checked by score; different generator
  can write a different forecast to a new path. No bypass of the frozen
  numeric target. R30's separate provenance recommendation stands.

[V/D] `00d4a3b0861:tools/codex_struct/model.py:components,contrast` and
`tools/codex_struct/identify.py:estimate` are the first priors and ID
contract. Before running these checks: reconstruct all costs from the
panel and published architecture (no receipt values as model inputs),
including exact WGM cohorts beyond the first. Verify packet words,
signs, edges, normalization, control cuts and K pair ordering. Count
which *pins*, not just rows, distinguish the occupancy alternatives.
Check that all gate decisions are on the same frozen data; a zero
direct contribution need not imply a null ablation. Distinguish the
local projection from actual graph_core/viewer prices.

[D] `00d4a3b0861:notes/codex-struct.md:3.4` could be read as also
applying the null and direction gates to each leave-one-block-out
sample. `identify.py:estimate` applies these at the seven-block median
and tests physicality on the deleted estimates. Use a synthetic IC
boundary with four precise and three noisier blocks to separate the
rules. For actual ID compare full-data and stricter admission without
changing the committed primary decision. Require explicit reporting of
any fallback. No selection, refit, GPU or new timing by the reviewer.

## R56 — prior prices reproduce; a graph-path correction

[R] Protocol `45f9db5b6db`; `tools/codex_review_struct_prices4.py
00d4a3b0861 --native` (`cap,split,price,forecast,paths,audit,native`).
`graph/edits/codex-struct-priors.json` SHA `7817c8c26d97…`, introduced
after registration and corrected P3. All 30 priors, 60 simulated words,
both levels of each service, pp contributions, cuts, slot controls and
P3 recovery controls match. Six new nodes, 48 new edges, seven replaced
in the **local projection**, not a change in `graph_core.predict`.
Eleven native CPU tests and byte regeneration pass. R0 direction:
IC −10.78733%, IF +20.84789%, IU −37.49825%. Service units: B/µs,
FLOP/µs, one representative step for cap and whole-grid service for
split; no comparison of the two absolute time scales. The hardware
parameters at `34a55cd11db:graph/graph-v2.json:arch.gfx1201` are model
inputs, not observed clocks, cache or bus counters.

| ablation at frozen prior | distinct test differences / pins | interpretation |
|---|---:|---|
| no_reuse | 6/2 | exactly zero for cap |
| no_post | 16/9 | exactly zero for full |
| no_idle | 10/6 | only under |
| wgp_only | 8/5 | K1, K2 and U1–4 |
| cu_only | 2/1 | **K3 only**, 10431 |
| no_cold | 6/6 | K1l, K2l, K3l, **F2, F3, F4** |
| corrected P3 | 22/11 | all test predictions differ |

[D] The slot-cap hypothesis **vs CU** cannot establish multi-kernel
transfer, even with every test retained. Report the distinguishing
support, not 10/6 for that comparison. A shared cold floor has zero
direct pp and still flips all three K differences: −20.1412/−10.6267/
−22.7573 pp vs +.6318/+.3861/+1.2200 without. On D4−D5 the equivalent
figures are −2.4975 vs +1.2848. The cold term also changes three full
tests: scope an under-only acceptance explicitly and verify the guard
prevents any change to full, not just zero raw `contributions_pp`.

[V/R] `00d4a3b0861:tools/codex_struct/model.py:components,project` uses
`fill_slots × occupancy` for cap, but names only
`der:archCaps.CUCount->CONCURRENCY_WINDOW` among its archCaps paths.
`34a55cd11db:tools/graph_core.py:500,1769` describes the default CU
proxy and optional explicit resident count; they are different. Add
`archCaps.FillSlots` → explicit resident window → both cap terms (or
equivalent direct edges) when exporting. Do not cite the unused CU
default as the active window. Predicted price change **0 pp** from
correcting provenance, not a request to overwrite the frozen forecast.
All complete cap cohorts match the first. D1 (design only) has 224
groups: its final 32 have 16 M tiles and 32/4 C/F phase pairs vs 64/4
in a full cohort. The representative assumption is exact as a count
for the new panel, not this tail. This is not measured co-issue.

[R] R55 synthetic check: IC means 1 and .98 in all seven blocks;
control slots identical four times, .94/1.06 three times. Full null
zero; four of seven deletions produce a 6% null. Frozen estimator
identifies, consistently with its physical-only deleted check. This
fixture is not timing evidence. Recheck the actual deletion deltas and
record any difference without choosing between admission rules.

## R57 — source, ABI, chronology and ID timings

[V] `e2da3598d5a:notes/codex-struct.md:1,3.4` resolves R54–55:
`tools/codex_struct/device.py:plan,read` use `topology.binding`, not
the table as an identity authority; nulls/direction on the full seven,
physicality after each deletion. `0fe321ab1b3:notes/codex-struct.md:4`
acknowledges R56 and records one refused preflight at `e2da3598d5a`.
There is no failed-run trace there. The reported length problem is
credible: the original code checks the main packet **before** forwarding
(`tools/codex_graph2_device/incumbent.cpp:112,148`; first patch
`e2da3598d5a:tools/codex_struct/probe.patch:hipExtModuleLaunchKernel`),
and IC has length 204 not 208. Do not infer no other private attempts.

[R] `tools/codex_review_struct_trials4.py e2da3598d5a --release` and
`tools/codex_review_struct_trials4.py 4973b4d0177 --release --batch id`
(`sealed,kernels,abi,trace,validation,metrics`). Reconstructed both
25-problem plans and templated source digests; eight matching local
release files. Independent raw metadata descriptors in the pinned
image: 13 distinct symbol extent hashes, five packets ending at 204
(10536, 10580, 10582, 10642, 10650), eight at 208, all segment sizes
208. `0fe321ab1b3:graph/codex-struct/abi.json:sizes` agrees. Repaired
plan `158eb02d231c…`, source `d8542c00b1b4…`; binary hash bound
across receipts, **not** an independent rebuild of the executable.
No change to panel, graph priors, words, timing or validation tests.

[V/R] December 16 PST (UTC receipts are on December 17). Panel
18:06:16 → topology 18:08:35 → priors + estimator `00d4a3b0861`
18:12:09 → build 18:15:37 → corrected ABI `0fe321ab1b3` 18:18:09 →
ID gate 18:18:14 → ID measure 18:18:27 → `4973b4d0177` 18:19:00
(`graph/codex-struct/raw/id-gate.txt:1`, `id-measure.txt:1` in same
directory, and Git author/committer timestamps). The immutable receipts
name the ABI commit. `tools/codex_struct/device.py:run` uses the lock,
management query with device fallback, busy and exclusive-open checks;
the two idle records agree per run. Logs establish the reported
sequence, not lock ownership or observed clocks. No reviewer launches.

[R] All 84 timed slots admissible: four warm then 48 hot, seven
alternating mirrored blocks per contrast; convert binary32 event ms
to µs/call, median of within-block ratios of means, sample SD pp.
Both processes repeat 32 full output gates including prefills. Exact
reference SHA reproduced from a period-101/103 dot product and FP16
matrix, all axis error fields 0. `tools/codex_graph2_device/incumbent.cpp:265`
plus `0fe321ab1b3:tools/codex_struct/probe.patch:Arm::gate` compare
bytes on the replicated axes. All three **cross-arm** column digests
differ; this is not the within-output test. Cap is forced packet F/C,
columns only, not a test of host dispatch. No cross-arm or universal
USO or parity claim. `hipExtModuleLaunchKernel` checks main leading
strides, not every post stride: the post branch in the parent at line
125 checks pointers, scalars, dimensions and split, not those strides.
Narrow §4's “strides on every launch” accordingly.

| ID | predicted % | measured % | SD pp | arm nulls % |
|---|---:|---:|---:|---:|
| IC | −10.78733 | +10.34594 | 3.49613 | .18234/.73832 |
| IF | +20.84789 | −63.18128 | 10.83623 | .97862/1.42010 |
| IU | −37.49825 | −49.87513 | 2.84926 | 1.55796/1.15094 |

[D] IC and IF contradict the required cost signs, even if constants
change. These are ID **not** held-out errors. Next solve the registered
equations and deletion checks independently; bound IU by full idle
exposure at the retained π, and with free partial passes. Report block
order and drift, not just arm nulls. Check the frozen test forecast is
unchanged where ID falls back, with only the R56 path correction.
Exercise gate and archived parser controls including swapped ABI,
failed validation, timestamp/order, event precision and missing slots;
distinguish syntax checks from immutable input binding.

## R58 — zero coefficients identified; forecasts remained fixed

[R] Protocol `ff5ff594ecd`; `tools/codex_review_struct_id4.py 219c57353ff`
(`inverse,decision,compare`). Use the full ratio y, unweighted cost u
of the unknown and cost c of everything else. Solve once, no search:
`(y c_ref − c_edit)/(u_edit − y u_ref)`. This reproduces all three
implied coefficients, seven deletions each, admission and decisions in
`219c57353ff:graph/edits/codex-struct-identification.json:decisions`.

| parameter / ID | implied | min to max after one deletion | median ABBA / BAAB effect % | first / last three median % |
|---|---:|---:|---:|---:|
| reuse IC | −.0405024 | −.040564 to −.039767 | +9.706/+10.381 | +10.346/+9.931 |
| pass IF | −1.5950110 | −1.599171 to −1.593203 | −63.429/−63.181 | −63.511/−60.470 |
| idle IU | 1.1142419 | 1.107017 to 1.119342 | −50.714/−49.707 | −51.434/−49.875 |

[R/D] Every deleted sample passes both null ceilings; 0/7, 0/7, 7/7
resolve in the expected direction. No deletion makes its coefficient
physical. IF's extremes are −90.361 and −58.719%; a small median arm
null is **not** small dispersion of block ratios. At η=1, IU costs
−48.436409% with retained π and −50% with free passes. Its observed
−49.875131% contradicts the former, **not** the entire class of models
with sufficiently cheap passes. Neither endpoint is an alternate fit.

[V/R] `4973b4d0177` receipts → `219c57353ff` forecast at 18:20:08 PST.
`graph/edits/codex-struct-frozen.json` SHA `c6bee3b39cfe…`. Every
normalized forecast and control unchanged vs `00d4a3b0861`. R56
corrected (`tools/codex_struct/freeze.py:correct_window,correct_links`):
7/25 receipts replace CU default with `archCaps.FillSlots` and
`occupancy` derivations of the explicit window. Exactly 0 pp impact.
No test results in this freeze. Gate and timing chronology still to
verify at their own publication commits.

[D] For held-out replay extend R0/R46/R53 with the literal scope in
`219c57353ff:notes/codex-struct.md:4.2`. Price the whole affected
contrast against zero and P3, keep the respective comparator unchanged
outside each family and show pooled displacement. Check each control on
the same admissible problems. Report any difference between nominal and
independent intervals or equal-pin/leave-one-pin-out direction. Diagnostic
identity: for prediction p and observation y (positive latency ratios),
strict per-case improvement over zero iff `(ln p)(2 ln y − ln p)>0`.
Count these wins separately from a difference of medians. Show signed
effect resolution using both within-arm floors and compare block-order
direction. No new endpoints for accepting an edit.

## R59 — test acquisition order, admissibility and frozen archives

[V/R] `tools/codex_review_struct_trials4.py cc8990e3b50 --release --batch all`.
All test receipts cite `219c57353ff` (18:20:08 PST). Both Git dates of
the freeze precede every start; every start precedes both dates of the
single results publication `cc8990e3b50` (18:22:36). From the `RUN`
headers at `graph/codex-struct/raw/` in that commit, local December 16:

| prefix | gate start / measure start PST | test slots | repeated output checks per process |
|---|---|---:|---:|
| `cap-` | 18:20:23 / 18:20:33 | 168 | 48 |
| `pairs-` | 18:20:54 / 18:21:00 | 168 | 72 |
| `under-` | 18:21:11 / 18:21:15 | 112 | 48 |
| `full-` | 18:21:21 / 18:21:29 | 168 | 72 |

[R] All 616 ordered test slots and 480 output records pass the same
R57 checks, all 22 retained by both nulls. Primary and all-valid
coincide. Exact reference and replicated columns on 44 arms, replicated
rows also on 32; **no** cross-arm column hash agreement (not required).
U3 −1.734% is smaller than its larger 3.541% arm null, not grounds to
exclude it. K2s has 13.596 pp block SD despite passing both nulls.
All six cap point effects are **positive** (range +1.915 to +27.133%)
vs six negative forecasts. Do not extrapolate M4's two resolved gains
to an unqualified two-tile rule. `cc8990e3b50:notes/codex-struct.md:4`
narrows the R57 stride statement. These are replays of peer evidence;
neither timestamps nor exit status prove what was never logged.

[R] `tools/codex_review_struct_guard4.py cc8990e3b50 --all` tests
positive → 45 altered pairs → positive for each of the five batches
(ID included). `tools/codex_struct/device.py:archived` refuses all
225 changed inputs against the immutable files; restored freeze exact.
`read` alone refuses all 41 structural faults per batch including
missing or changed UID/index, bad native or forwarded word, ABI, post
path, output errors, incomplete repeats and non-event time. Four
coordinated changes per batch pass just the parser: nonexistent commit,
dates before the freeze, opaque swapped axis digest, and digest of the
all-FF prefill (also opaque but impossible for finite f16). This is
**not** admission into the fixed archive or a measured gate failure.
At new acquisition validate reachability and clock order separately,
reject both known prefill hashes, and keep pinning the archive. A
digest alone cannot establish the row/column check; the trusted
instrument must compare bytes, which it does here (R57).

## R60 — independent held-out verdict before the peer score

[R] `tools/codex_review_struct_score4.py cc8990e3b50 --detail --controls`
(`readout,scores,pairs,audit`). Protocols R0, R46, R53, R58; score
only the 22 locked tests. No score in the peer tree at this revision.
One vote per physical problem, paired 10,000-draw difference of
medians of absolute natural-log latency ratio errors, seed 20261216 in
registered order, linear percentiles. Positive gap favors the comparator.
Report all-valid = primary; `p3` is R54's corrected unanchored control.

| family | problems/pins | ρ | structural | zero | 95% gap vs zero | p3 |
|---|---:|---:|---:|---:|---:|---:|
| cap | 6/2 | .543 | .228895 | .134122 | [+.031904,+.138160] | .126809 |
| split | 16/9 | .862 | .149777 | .397086 | [−.507924,−.038204] | .100412 |
| under | 10/6 | .721 | .114363 | .577465 | [−.559120,−.146922] | .070621 |
| full | 6/6 | .486 | .178818 | .212292 | [−.153336,+.140111] | .174541 |
| grid 8 | 6/3 | .086 | .189860 | .629619 | [−.573984,−.193265] | .040833 |
| grid 40 | 4/4 | .800 | .081387 | .201174 | [−.221526,+.082113] | .126877 |
| pooled | 22/11 | .788 | .178818 | .234186 | [−.365878,+.054981] | .110183 |

[R/D] **Reject the combined edit.** The interval includes zero and
cap is harmed. R0 independently [−.361141,+.055613] pooled, no change
of conclusion for any row. Equal-pin pooled gap −.081724, CI
[−.431865,+.031904]. Removing a single pin keeps the pooled point
negative but does not rescue the interval. Pooled structured minus
P3 +.068635 [−.023196,+.153888]; **grid 8 is worse than P3**
(+.149027 [+.040914,+.312749]). R58 individual wins vs zero are
0/6 cap, 9/10 under, 3/6 full, direction counts 0/6, 10/10, 4/6.
Cap ρ is positive even though every direction is wrong.

[R/D] **Reject the K-dependent scope too.** The pooled under-only
replacement beats zero (gap −.092723 [−.398522,−.008908]), but
raises the P3-background point by .010540 [−.041746,+.110404]. Under
beats zero even with equal pin weights (−.370041 [−.537451,−.159018])
and after deleting any one pin. Both grid sizes improve at the point,
not both by interval. Nevertheless, on the six K cases the price
**loses** to its no-cold cut .189860 vs .068016, gap +.121844
[0,+.330354]. Only **1/3** short-minus-long directions match:

| pair | observed pp | forecast pp | without cold pp | P3 pp |
|---|---:|---:|---:|---:|
| K1 | +5.877 | −20.141 | +.632 | −1.400 |
| K2 | +.772 | −10.627 | +.386 | −1.406 |
| K3 | −2.485 | −22.757 | +1.220 | +3.160 |

[D] The additional cold-service criteria at
`29b3a5e09e4:notes/codex-struct.md:Endpoints and admission` fail.
`219c57353ff:notes/codex-struct.md:4.2` scopes the **whole contrast**,
not an isolated idle edge. No post hoc promotion of the no-cold control,
of an unregistered grid-specific cut, or of the split aggregate over
these tests. Full is unresolved; deleting 10433, 10457 or 10501 alone
reverses its point. No handoff expansion or enablement justified.

[R] No opposite ABBA vs BAAB median directions, but F6 first vs last
three blocks −2.100% vs +3.417%. K2s −65.386 vs −47.031%, large
relative to K2's ordering contrast. U3 alone lies within its larger
null. Do not remove any of them or call a signed pair contrast a
confidence interval. The uncertainty here is conditional on the fixed
ID outcome and test frame, not fresh hardware or kernel selection.

[D] Next check the peer publication against every available panel,
scope, pin weighting, pair count and ablation. Independently verify
the small-sample bootstrap signs by exact multinomial multiplicities
for cohorts of at most ten problems or pins (no random draws), without
changing the registered tests. Check any proposed graph or handoff
annotation remains a rejection, not automatic acceptance.

## R61 — exact small-cohort sign check

[R] Protocol `7e2087b2d10`. `tools/codex_review_struct_score4.py
cc8990e3b50 --exact` (`enumerated,exact_gap,exact_intervals`). For
each preregistered panel with n≤10 problems or pins, first compute one
median loss per voting unit per method. Enumerate sorted multisets of n
indices with weights `n! / ∏ multiplicity!`; verify total `n^n`. Invert
this discrete CDF at .025 and .975. This checks Monte Carlo sensitivity,
not an alternative confidence procedure and not additional evidence.

[R/D] Against zero, P3 and no-cold, 33/33 classifications agree with
10,000 draws: five resolved gains, seven losses and 21 unresolved.
Correlated panels are not independent votes. Under vs zero exactly
[−.559120,−.146922] by problem and [−.537451,−.159018] by pin. On
grid 8 the cold term **loses** even by the three equal pins vs P3
[+.136201,+.195481] and vs the no-cold cut [+.089852,+.165177].
Problem-weighted grid-8 vs no-cold touches zero. Conditioning on only
three kernels is not general inference about the architecture.

[V] Integrate `cbc30b578f0`, the shared base containing the MECH merge
and STRUCT spec. No history rewrite: R0/46/53/55/57/58/60 protocol
pins must remain reachable. Recheck against the then-current shared
branch and targets before finalization.

## R62 — publication ancestry

[V] The required pull with rebase after the local R61 integration
flattened that merge, replaying the 19 MECH source commits and shared
spec as copies through `f4067c5425c`. Preserved those commits and every
prior publication, no force. `7c91fb6be5a` joins the actual shared
history with **identical tree** (`git diff --exit-code 7c91fb6be5a^1
7c91fb6be5a`; `git merge-base --is-ancestor cbc30b578f0 7c92c7f3af1`).
Use the R46 original MECH commits for chronology, **not** integration
copies. `tools/codex_review_pub4.py --active --history --strict
--records --tips 387bb31a581 cc8990e3b50 7c92c7f3af1` verifies 312
review-branch blobs, all session messages and paths, no new flags.
The net `cbc30b578f0..7c92c7f3af1` diff adds only review artifacts.

## R63 — all published STRUCT scores agree; distinguish two group counts

[R] `tools/codex_review_struct_report4.py e0cc1a380f9 --native`
(`holdings,verify_panel,ranks,decisions`). Strict append-only order
`219c57353ff` → `cc8990e3b50` → `e0cc1a380f9`. Checked 22 exact
row ranges with their pin, UID, symbol, batch, delta, bounds, seven
ratios, contributions, prices and control links. Rebuilt 152 problem
and equal-pin summaries, 462 loss or gap intervals, all pin omissions,
14 nonconstant rank intervals and their defined draw counts; seven
undefined constant ranks. Exact scorer regeneration and 21 native CPU
tests pass. `graph/codex-struct/scores.json:primary.decision` matches
R60: four rejections. R59 chronology, all-FF and raw checks are in
`tools/codex_struct/score.py:verify_start,chronology,locked_forecast`;
the sealed score uses them, not the bare parser alone.

[V/R] One integration caveat. In
`e0cc1a380f9:graph/edits/codex-struct-heldout.json:86` C1 `groups=64`
while `graph/codex-struct/raw/cap-measure.txt:5` binds a 128-group
grid. `tools/codex_struct/score.py:held_out` copies
`arms[0].regime.groups`. This is a representative resident **cohort**
for cap (`model.py:components`), the reference **grid** for split.
Three 64 vs 128 and three 32 vs 64. Do not label this a launch error;
the bindings are correct. Document it and separate `cohort_groups`
and `launch_groups` in any new export. `stats.py:in_panel` uses this
field only for underfilled split grids. Metadata correction predicts
0 pp and zero changed panel memberships. Keep score and freeze intact.

[R/D] Not all structural forecasts lose to zero. The **prior study's**
repaired ungated P3 control has pooled problem gap −.124003
[−.455275,−.021811] and ρ=.839639 on this designed 22-problem
test. Do not re-label it as STRUCT's own accepted model, MAG's E or
a library-wide result. Next distinguish reference weighting and
family support of this counterexample: compare P3 vs zero in all
seven prespecified panels, equal pins, omissions and point sign counts,
without further model or cohort selection. Recheck graph annotations,
frozen file bindings and native evidence refusals as they land.

## R64 — where the older control does and does not transfer

[R] Protocol `5507c0e0fde`; `tools/codex_review_struct_score4.py
e0cc1a380f9 --p3` (`predecessor`). Same controls as R54 and R60.
Repaired P3 **vs zero**, not STRUCT vs P3. All 22 nonzero forecasts;
within each panel, case order and sorted pin order respectively.

| panel | sign / strict wins / n | ρ | problem gap [95%] | equal-pin gap [95%] |
|---|---:|---:|---:|---:|
| pooled | 21/19/22 | .840 | −.1240 [−.4553,−.0218] | −.1573 [−.5660,−.0563] |
| cap | 6/6/6 | .543 | −.0073 [−.0182,−.0064] | −.0112 [−.0159,−.0064] |
| split | 15/13/16 | .844 | −.2967 [−.5701,−.0470] | −.1651 [−.6091,−.0589] |
| under | 10/9/10 | .576 | −.5068 [−.6081,−.1014] | −.4537 [−.5947,+.0014] |
| full | 5/4/6 | .657 | −.0378 [−.2506,+.2064] | −.0378 [−.2506,+.2064] |
| grid 8 | 6/6/6 | −.943 | −.5888 [−.6228,−.4474] | −.5733 [−.6238,−.4713] |
| grid 40 | 4/3/4 | .800 | −.0743 [−.4360,+.0658] | −.0743 [−.4360,+.0658] |

[D] Pooled R0 check [−.454347,−.021797]; every single-pin omission
retains a negative point gap (−.161073 to −.090991). This is a
meaningful counterexample to “the graph never beats zero”. **Not**
support for unconditional enablement: grid-8 magnitudes all beat zero
yet the order is nearly reversed; R60's P3 K contrasts all have wrong
signs. Full, grid 40 and the under equal-pin interval remain unresolved.
The cap gain in error is small, conditional on the two test pins and
not transport of a performance benefit: positive predictions mean harm.

[D] Predeclare a **retrospective** edge attribution before computing it.
`0cb92e8c984:graph/edits/codex-struct-topology.json:predictions` already
froze stale and repaired controls before all acquisition; R54 verified
them. Cut `perf:GRID_FILL->TIME` with P3 costs fixed. Predicted impact
on the controls only: 10 under predictions move, no price change for
the six full or six cap cases. Hypothesis: removing fill eliminates the
pooled win vs zero; test without refitting, paired in every R60 panel
and with equal pins. Explicitly check the small-n equal-pin P3 interval
against exact multiplicities. These post-score questions cannot earn a
new acceptance. Record non-support if evidence goes the other way.

## R65 — a terminal fill cut erases the resolved P3 win here, not on MAG E

[R] Retrospective question `a5ba12bd797`, prior controls frozen in
`0cb92e8c984`. `tools/codex_review_struct_score4.py e0cc1a380f9 --cut
--exact` (`fill_cut`). Remove only `perf:GRID_FILL->TIME` from the
current R54 snapshot (MAG `34a55cd11db`); apply the same edits directly
to each triggered reference without anchoring. All 22 cut results match
the independently archived stale recovery forecasts. Exactly the ten
underfilled prices move; no cap or full price changes. Compare R55:
no E forecast responded to the very same cut. This panel **can**
distinguish that term.

| scope | cut signs | cut minus zero gap [95%] | restored P3 minus cut gap [95%] |
|---|---:|---:|---:|
| pooled | 12/22 | −.0040 [−.0721,+.0631] | −.1200 [−.4841,−.0225] |
| split | 6/16 | +.0261 [−.0380,+.0561] | −.3227 [−.6164,−.0794] |
| under | 1/10 | +.0307 [−.0218,+.0570] | −.5375 [−.6550,−.1446] |
| grid 8 | 1/6 | +.0478 [+.0095,+.0742] | −.6366 [−.6931,−.4625] |
| grid 40 | 0/4 | +.0463 [+.0431,+.0514] | −.1206 [−.4874,+.0163] |

[D] “Erases” refers to the **resolved** advantage, not literally all
point gain. Restored minus cut with equal pins is unresolved pooled
(−.159109 [−.609722,0]) but negative on under (−.484116
[−.641903,−.044937]) and grid 8 (−.630351 [−.680820,−.480827]).
Exact equal-pin P3 **vs zero** on under is [−.594723,+.001369],
confirming the narrow non-resolution in R64. Attribution is to the
presence of a price term at fixed coefficients, **not** causal proof
of WGP saturation, transfer of K ordering, or a measured speedup from
fixing a serialized file. Preserve explicit `GRID_FILL` input and
ablation receipts in graph tests; do not substitute a kernel or a
favorable diagnostic model.

## R66 — final export checks, before replay

[V] `74c9233a4a4:notes/codex-struct.md:6,7` proposes explanatory
bounds and three **advisory** pattern amendments, not another model.
The public result is already known. This is a post-score audit.

[D] Rebuild limits from `219c57353ff:graph/edits/codex-struct-frozen.json:predictions`
and the R59 slots. Check extrema directly at the allowed service
boundaries, not by fitting constants. Compare every row and panel,
including the reported larger arm null in pp. As a second descriptive
sensitivity, for observed ratio r and the two median absolute arm nulls
n0,n1 as fractions, try the whole interval
`[r(1−n1)/(1+n0), r(1+n1)/(1−n0)]`. This is **not** a confidence
interval or a rejection test. Expect the six cap signs and some split
violations still to contradict their model envelopes. Keep all data.

[D] Apply only the three advertised sign/limits patches to the pinned
pattern sources in memory. Require no change to guards, price, menus,
or witnesses; six cap/start aliases count once each. Verify handoff
references, costs, launch grids vs representative groups, status and
evidence links; rerun native receipts in isolation. Predicted metadata
effect 0 pp per case and zero new acceptances (R63). Validate the last
published tips and history without rewriting or dispatching anything.

## R67 — twelve observations outside the model, no price change from the patches

[R] `b85d489d945` protocol. `tools/codex_review_struct_limits4.py
74c9233a4a4 --native` (`bound,checks,receipt,menus`; Python `jsonpatch`
for the in-memory test). Independently reconstruct the arms from the
registered geometry (`tools/codex_review_struct_prices4.py:arms`), use
the R59 slot ratios and compare all 22 records and all seven summaries
to `74c9233a4a4:graph/edits/codex-struct-limits.json:edits,panels`.
All match, including the maximum common excess. For cap a common floor
and weakly lower nonnegative reuse charge make 0% the largest possible
slowdown. For split set the pass price to zero and idle fraction to
one to attain the smallest possible latency ratio. The gap to this
boundary tests the **model**, not whether the actual machine violates
a physical law (`74c9233a4a4:tools/codex_struct/diagnostics.py:envelope`).

[R] Same 12/22 failures under the two R66 perturbations. Signed distance
outside the nearest allowed boundary after moving *both* arms in the
model's favor, pp (positive = still outside):

| cases | two-arm stress distance, pp |
|---|---|
| C1, C2, C3 | +0.496, +8.933, +12.250 |
| C4, C5, C6 | +25.617, +9.454, +17.060 |
| K1l, K2l, K3l | +16.492, +5.582, +16.557 |
| U2, F4, F5 | +2.235, +2.060, +22.833 |

[D] A perturbation by two observed median mirror discrepancies is not
an uncertainty bound. C1 is close. Reject the fixed mechanism on this
panel, **not** every possible service model. No cases removed, no new
test for acceptance or extrapolation to other UIDs.

[R/V] `74c9233a4a4:graph/edits/codex-struct-recovery.json:pattern_updates,edits`
closes R63: 44 grid counts and six separate cohorts agree, no price
change. `34a55cd11db:tools/graph_core.py:pattern_lookup,e1_start_count`
returns identical before/after lookup records for the **three amended
patterns only** (28 entries on 22 cases). The JSON patches change sign
and limits, **not** the native witness list or dispatch. Import the
separate measured records by key if needed; never replace native pairs
with strings. E1 and the tested two-start cap specify the same forced
word on six cases, not twelve measurements. Split scratch is 4gMN bytes
and logical partial traffic 8gMN, not measured DRAM. R63's four
rejections stand. Native score, diagnostics and recovery receipts are
byte-identical; 26 CPU tests pass.

[V/D] Preserve the two different suggested note amendments in
`74c9233a4a4:notes/codex-struct.md:7`. Append M4's paired F/C **host**
panel to `6a55be3ebd7:handoff/col-band-cap.md:Evidence`, not as F/A
or a larger guard. Add STRUCT's forced-word losses vs COL to
`423a131c1c6:handoff/uso2-start-count.md:Evidence`, not as E1/OFF or
grouped evidence. No separate split patch or new product edit.
`tools/codex_review_pub4.py --active --history --strict --records
--tips 387bb31a581 74c9233a4a4 b85d489d945` now follows the explicit
MAG `source_commit` for the three pattern sources and M4, the pinned
handoff refs, and the ID and test archives: 27 STRUCT path/digest
bindings, zero inferred historical inputs and no new privacy flags.

## R68 — verdict and replay guide

**[D] Use the graph to prioritize short, guarded checks on the same
incumbent. Do not enable edits from these prices.** Keep the corrected
`GRID_FILL` serialization (R52), the static fan-in count (R19) and the
three advisory qualifications (R67). They do different jobs. A count is
not a duration, a repaired export is not a device speedup, and a lower
prediction error is not parity with shipped StaggerU. No general
magnitude, kernel-substitution, work-stealing or USO guarantee follows.

[R] Headline medians of absolute natural-log **latency ratio** errors,
one vote per physical problem. Zero predicts ratio one. Intervals are
paired problem bootstrap **model minus zero**, not latency percentages.
Rows differ in eligibility and denominator. Do not pool them. R11 uses
the independent R0 seed; R28, R60 and R64 use the registered draws.

| comparison | problems | model | zero | 95% gap | evidence here |
|---|---:|---:|---:|---:|---|
| MECH split / clamp | 5 | .19978 | .12107 | [−.26933,+.16496] | R11 |
| MECH Stream-K S+P | 12 | .32885 | .16441 | [−.15582,+.57499] | R11 |
| MAG E gated, anchored | 145 | .021432 | .022309 | [−.004523,+.001068] | R28, R55 |
| MAG E priced, anchored | 68 | .030431 | .042786 | [−.020612,+.008387] | R28, R40 |
| STRUCT proposed repair | 22 | .178818 | .234186 | [−.365878,+.054981] | R60, R63 |
| Same 22, older repaired P3 control | 22 | .110183 | .234186 | [−.455275,−.021811] | R60, R64 |

[V/R/D] **What survives scrutiny:**

* **MECH** (`ac875819498`, merged unchanged at `9d9d52d31e7`, R46).
  Prospective identification, retrospective held-out tables. The M2
  prior rule predates the observations but the explicit projection does
  not precede all starts (R23). The split row point even reverses by
  problem. The small M3 S advantage is not a broad Stream-K win (R18).
* **MAG** (`387bb31a581`, R55). No measured-winner search found. Its E
  back-test excludes its own declared identification keys, not all prior
  exposure. Four peer K12 rows, cap design exposure, 87 missing and nine
  nonnumeric indices, only 158/305 floors in the measured category
  (R27–28). Ungated rank .387/.274 misses .549. The priced gain depends
  on anchored Stream-K; family and architecture are confounded. Preserve
  generator and receipt digests in addition to prices (R30). Keep the
  validation-only M3 exclusions distinct from numeric noise retention
  (R21, R51–52); the M1 memory-only variant is exploratory (R13–15).
* **STRUCT** (`219c57353ff` → `cc8990e3b50` → `e0cc1a380f9`, R54–63).
  The strongest prospective test: new physical keys, disjoint ID/test
  and MAG exclusion checks, fixed references, no fitted constants or
  dropped tests. Reject all four proposals. Underfill beats zero, but
  the registered K-order and no-cold comparisons fail. All six cap
  directions are wrong. Repaired P3's narrower win is real on this
  panel: cutting fill changes only ten forecasts and removes the
  resolved pooled win, yet P3 ranks grid 8 nearly backwards (R64–65).
  Do not replace a rejected forecast with the best diagnostic control.
* **Bitwise scope.** MAG M4's one-sided no-slowdown and single-launch
  column-hash checks (R36–40) and STRUCT's 44 replicated-column and 32
  replicated-row arms (R59) apply only at the tested inputs, axes and
  launch conditions. They do not establish equality between edits or
  performance parity. R67 distinguishes the paired host F/C evidence
  on 10555 from forced packet changes outside its guard.

**[V] Replay from `polymorphic-tensile/` after fetching origin.** CPU,
no launches. Requires local Git objects for the cited branches, Python
with NumPy/SciPy and `jsonpatch` for the patch check. See R11 for the
optional raw split archive, R52 for optional offline browser checks and
R57/R59 for installed-release ABI checks. Older failures are diagnostic
at their named pins, not statements that they still reproduce on tip.

```sh
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1
tools/codex_review_mech4.py 289cdc640bd
tools/codex_review_fill_cross4.py 8bf40fa2e9a ac875819498
tools/codex_review_escore4.py 387bb31a581 --anchors
tools/codex_review_efreeze4.py 387bb31a581 --cut
tools/codex_review_struct_id4.py 219c57353ff
tools/codex_review_struct_guard4.py cc8990e3b50 --all
tools/codex_review_struct_score4.py e0cc1a380f9 --controls --p3 --cut --exact
tools/codex_review_struct_limits4.py 74c9233a4a4 --native
tools/codex_review_struct_replay4.py 069bcc8985a --native
tools/codex_review_pub4.py --active --strict --history --records
```

[R] `tools/codex_review_pub4.py:records,structural_sources,history` also
checks the reviewer forecast digests and revision tokens. Against
`64215bd84f2` all 123 distinct note tokens, 24 status tokens and three
explicit review bindings resolve on the expected origin refs. The
shared legacy input pin is `d41ad64c59a`. R4 reports inherited flags;
R62 separates integration copies from original publications. The seven
`graph/edits/codex-review-4-*.json` records store the evidence and
edits for graph ingestion. No new timing or product change by reviewer.
Git ancestry and logged metadata cannot certify private machine use,
launch provenance or absence of undisclosed measurements.

## R69 — STRUCT final publication, preview isolated from recommendations

[V/R] `069bcc8985a:sessions/codex-struct/STATUS.md:Done` is the only
change from `2fd478bb60f`. No new prices or timings. R67 amendments
acknowledged at `2fd478bb60f:notes/codex-struct.md:6,7`. Both targets
complete; MAG still `387bb31a581`. R46 steering has not changed.
`tools/codex_review_pub4.py --active --history --strict --records
--tips 387bb31a581 069bcc8985a f1195c0dd65`: 13 STRUCT commits, 70
new blobs, eight edit records, 27 distinct path/digest bindings. Its
`graph/edits/codex-struct-replay.json:source,inputs` bind the same
MAG tree as the control, **not** the STRUCT checkout. No new flags.

[R] R0/R46 export and R65 cut checks. `tools/codex_review_struct_replay4.py
069bcc8985a --native` (`check`; `tools/codex_review_struct_score4.py:fill_cut`)
verifies all 22 reference and evidence links, the ten changed prices,
28 cut intervals (seven panels × two weightings × two contrasts) and
88 projection controls. Omitting reuse/cold/idle/pass moves 6/6/10/16
respectively. Exact regeneration of the held-out score, limits, recovery
and integration artifacts; 29 CPU tests pass. No new acceptance.

[R] Run the same command with `--browser` instead of `--native` for the
optional offline check (Playwright and Chromium, GPU disabled). In
temporary review storage, `tools/codex_review_struct_replay4.py:browser`
captures both native pages and verifies the actual embedded payloads.
Both pass. The preview has the exact pre-test extension digest:
six more mechanisms, 50 more edges, 89/266 total overlay nodes/edges.
The old nodes are not literally unchanged: the generator reindexes
`referenced_by` on `archCaps.CUCount` and `archCaps.FillSlots` from the
incident edges (`34a55cd11db:tools/graph_core.py:1010-1019`). Rebuilding
those lists accounts for both differences. All old edges, 1,027 cases
including the example, 15 patterns, menus and historical predictions
match. The 22 table rows, signs and displayed precision match the
rejected comparisons vs their triggers. `2fd478bb60f:tools/codex_struct/viewer.py:preview`
is a labelled **map**, not a new price evaluator. R68 verdict unchanged.
