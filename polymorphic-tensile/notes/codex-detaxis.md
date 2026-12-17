# Which duplicate axis survives the shipped K rotation?

**Item 4:** the graph predicted which axis was preserved in the MI300X
test. It did not establish a performance recovery. [Verdict and next
experiment](#d16-item-4-verdict) · [OFF rule](../handoff/preserved-axis.md)
· [Column mode](../handoff/uso2-start-count.md).

## D0. CPU falsifier, registered before replay (December 17, 2026)

**Hypothesis, not a guarantee.** OFF means the incumbent's usual summation,
not disabling stagger. Follow `graph/graph-v2.json:der:StaggerUMapping->K_START_SPREAD`.
For the one-batch, one-split dense cases here the OFF launch gets its
mapping, shift and stagger from its own serialized solution; check them
against the actual packet. `projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:calculateAutoStaggerU`
allows overrides, so neither a kernel name nor a layout is sufficient.
`projects/hipblaslt/tensilelite/tensilelite/KernelWriterAssembly.py:8487-8561`
clamps the count, masks the driver tile index, then shifts. Consequently:

* Mapping 0 uses M. Varying N at fixed M cannot rotate K: predict **columns**.
* Mapping 1 uses N. Varying M at fixed N cannot rotate K: predict **rows**.
* A single effective start predicts **both**. Otherwise the driver axis is
  at risk, **not required to fail**: changed order need not change rounding.

**Test.** Recheck all A6/K1/K8 OFF and USO1 duplicate-row and duplicate-column
receipts from `692adbb1921:graph/edits/codex-usotail-determinism.json:facts`.
Any nonzero mismatch count on a predicted invariant axis falsifies the rule.
Report the actual failing axis, ties and missing cases separately; missing
is not a pass. No split arms, no new launches, no estimate of timing or
generalization. This is retrospective even though the replay is registered.
Only a separate frozen test crossing layout and driver on fresh bodies can
justify a guarded recovery pattern (`notes/codex-review-7.md:R8 #15, R21 #31`).

## D1. Retrospective result (CPU only)

**Observed.** No predicted invariant axis failed in the 129 usable cases.
Of 109 active cases, 91 differed on the driver axis and 18 differed on
neither. A claim that the driver axis *must* differ would be false. The
other 20 had a single effective start. Nine planned K8 cases have no
observation; the code predicts their axes but does not score them.

| frame | active M: rows differ / tested | active N: cols differ / tested | one start, neither | missing M/N |
|---|---:|---:|---:|---:|
| A6 | 25/25 | 59/66 | 20 | 0/0 |
| K1 | 3/7 | 1/1 | 0 | 0/0 |
| K8 | 2/7 | 1/3 | 0 | 7/2 |

Source: `graph/edits/codex-detaxis-retrospective.json:cases,measured_delta`.
`tools/detaxis/retro.py:forecast,replay` joins the pinned plans to the
phase-6 facts and hashed attempts. It verifies the packed OFF word and
decodes both axis counts with `tools/codex_review_demand6.py:validation`
and `tools/codex_review_kprobe6.py:decode`, **not** the expectation in
`tools/codex_review_demand6.py:gates`. K8 must match its earlier gate.
`tools/detaxis/axis.py:predict` passes the released fields to the existing
`tools/graph_core.py:correctness,effective_su,tiles_along`. The recorded
mapping digest covers the original full mapping, not the reduced recipe
(`tools/demand/release.py:110`, `tools/graph_origami/panel.py:local_kernel`).
All inputs are TN. This replay is not a new test, causal attribution,
performance estimate or recovery pattern. From `polymorphic-tensile/`:

```sh
export PYTHONPATH=tools:tools/demand
python3 -B -m detaxis.retro
python3 -B -m unittest detaxis.test_axis
```

## D2. Selection rule before release screening and before any new gate

**T0, review-8 R2 #3.** Separate the natural OFF question from a
counterfactual. On each active body first freeze OFF from the serialized
solution, then flip **only** bit 29 of its packed control (mapping 0 ↔ 1).
Thus each active body contributes an M and an N launch, without changing
the body, shape, strides, operands, SU, shift, GSU, tile or traversal.
The flipped packet is a controlled graph edit, never a second shipped
incumbent or an estimate of the frequency of either mapping. No timing.
Check OFF and USO1 on single-start controls; never force stagger on to
improve coverage. For every arm compare all output elements with the
first duplicate, separately for rows and columns. Exact-product, finite,
nonzero and replay checks must pass. Any protected-axis mismatch defeats
the rule. At-risk axes are descriptive. A missing result is not a pass.

**Predeclared frame.** `tools/detaxis/build.sh:devices` builds scoped
releases, not the full production selector. Scope at
`6cec8bbf141:projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/aquavanjaram/gfx942/`:
standard `Equality` FP16/BF16 no-bias `*_BH_UserArgs` and `GridBased`
FP16 zero-bias `*_BH_Bias_HAS_SAV_UserArgs`, all available A/B layouts.
Inspect exact keys only. Require validated static, runtime-editable single
dispatch, known packet ABI, positive WGM, one local and one global split,
one batch, natural strides, both tile axes >1, exact representability of
K/1024, M,N ≤ 16384, MN ≤ 2²⁴, (M+N)K ≤ 2²⁷, K ≤ 16384. Resolve auto-GSU
only above 152 groups (`projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:calculateAutoGSU`).
Exclude both ledger tiers, identities including body aliases and typed
macros, problems and peer reservations. An index is release-local.

**Selection, without outcomes.** Take at most eight distinct texts per
natural layout × active driver and eight single-start texts across layouts.
Prefer proximity to (M,N,K) = (2048,2048,2048) by sum of absolute distances,
then hashed ID. Resolve scarce M before N, layouts TT, NN, NT, TN; take up
to two single-start per layout before filling the remaining quota. One
problem per body and no duplicate problems. Publish counts including empty
cells. No substitute after a refused pick or gate. Only the crossed active
launches can test direction. The separate E1g cohort will exclude the
axis frame, **including** its macros, and target actual count reductions
plus unchanged-count controls. Request a separate `panel` grant for each.

**Build.** `tools/detaxis/build.sh:archive,host` uses the host code from
`5ecc792883c` itself (tip of `pt/handoff-uso2-start-count` at registration),
Release, three jobs, native on the bare node since its glibc is 2.35 vs
2.39 locally. CPU-only, detached transport. The local generator follows
`tools/usotail/device.sh` with the phase-6 gfx942 generator build and three
jobs. No device source modification: CPU A/B is the packet comparison.
As in T0, use one attested bare MI300X, physical ordinal 2, inside the
shared lock, and two clock brackets per receipt. No local GPU reservation.
Update the research handoff note only unless a product patch changes.

## D3. Prospective axis registration (CPU only; requesting `panel` on this commit)

**Frame.** `graph/detaxis/axis.json:release,inventory,coverage,kernels,rows`
is the freeze. `tools/detaxis/registry.py:inventory,expand,candidate`
joins 729 Equality and 1,306,982 GridBased exact keys to 581 and 4,040
solutions respectively. These are **scoped** families, not a claim
about whole-library heuristic picks. Each gate must independently get
the same OFF pick. The UID and index resolve in the named release's
inverse map; symbol and main-text hashes use `tools/usotail/registry.py:object_table`.
The solution's actual mapping, shift and SU feed the host word and the
graph, not a filename heuristic. Zero SU resets the mapping at
`projects/hipblaslt/tensilelite/tensilelite/SolutionStructs/Solution.py:5534`.

| layout | natural active M | natural active N | single | paired flips to M / N |
|---|---:|---:|---:|---:|
| TT | 0/0 | 8/115 | 1/1 | 8 / 0 |
| NN | 0/0 | 1/1 | 3/160 | 1 / 0 |
| NT | 0/0 | 8/166 | 2/3 | 8 / 0 |
| TN | 2/2 | 7/7 | 2/102 | 7 / 2 |

Cells are selected / eligible **texts** before the uniqueness pass, not
keys or independent draws. TT M has just two keys, both outside the shape
guard. Among NT M keys, the three surviving structural exclusions all
clamp to one start. The FP16 NN Equality pool belongs to underfill;
remaining NN M keys are shape-, split-, control- or exposure-excluded or
single-start. See `axis.json:inventory` for first refusal per key, D2 for
the deterministic order. No filling these holes with forced mappings.

**Exclusion.** Steering T1, T2 and `5f05f6ef22d:notes/claude-steer-7.md:T3`;
review-8 R4 #7–9 and R6 #12–13. Use ledger 7 revision 2 (no waiver), also
normalize HHS/BBS to f16/bf16. `tools/detaxis/register.py:audit,aliases`
and `registry.py:ledger` include all 252 F1 candidate tuples (sources and
runs, both archs) and plan aliases. `graph/detaxis/screen-axis.json`:
zero hard, soft or warning; untyped tile matches are informational. No
shared keys. The 34 texts include 61 release entries with aliases. Index
is release-local: an unlaunched alias at GridBased index 61 is **not**
the U2 index 61 in a distinct release. No shared UID, body, symbol or
typed macro. Also conservatively exclude bare U2 run indices as picks.
No chanphase GEMM candidates at this check; redo joint admission when
published. No use of U2's earlier reservation.

**Predictions.** `axis.json:rows[].predictions` gives each arm's packed
word, driver, device-clamped count, distinct starts and protected axes.
34 OFF, 34 USO1, 26 paired flips; the flips here remain active.
`tools/detaxis/{axis.py:predict,register.py:predictions,packet.py:launch}`.
`frame.cpp:main` uses identical inputs on each arm; normal API calls for
OFF and USO1 and bit 29 only for the flip. For each pattern require exact
function, grid and bytes (null-normalized pointers), two different output
poisons, identical replay, finite output and at least one nonzero element.
The all-ones product must equal K/1024 elementwise. Count every unequal
bit pattern against row 0 or column 0 in distinct duplicate experiments;
also retain general-output hashes. No equality across modes is required.
**Any** nonzero protected count falsifies, even on a flip or USO1. Missing
is not a pass. No timing. No pattern until successful prospective gates.

**Observed CPU A/B.** From the handoff base `9adc6cf7502` and tip
`5ecc792883c` (local builds, plus the actual bare target tip build),
`tools/detaxis/pack.cpp:main` loads each serialized solution and invokes
`generateSingleCall<false>` on a 304-CU gfx942 descriptor, without GPU
access. All three OFF/USO1 transcripts: 68 packets each, byte-identical
including geometry and launch keys. All also equal the independent ABI
reconstruction. `graph/detaxis/cpu-axis.json:bindings,target` pins each
transcript and binary; packets are `axis.json:rows[].launch[12:]`. The
flip is **derived** by XOR (not an API mode); USO1 clears just bytes 6–7.
The gate will reject any actual packet difference. Host and frame build
brackets, UTC December 17, 2026 (two clocks; no offset correction):
workstation 14:11:51–14:15:09 and 14:30:09–14:30:24, target
14:10:59–14:14:16 and 14:29:21–14:29:32. CPU only; HIP hidden at build.

**Reproduce.** From `polymorphic-tensile/`, `PYTHONPATH=tools:tools/demand`.
`python3 -B -m detaxis.cpu axis` reconstructs the complete expected
transcripts and checks their published hashes and native source binding.
`python3 -B -m unittest detaxis.test_axis` includes rejection tests.
With the two D2 device builds, `python3 -B -m detaxis.register axis`
replays selection and admission. For actual CPU packing, build the base
like `build.sh:host` with the base source and target `tensilelite-host`;
in each build root run `bash pack.sh src build-gfx942`, then
`HIP_VISIBLE_DEVICES=-1 LD_LIBRARY_PATH=$PWD/build-gfx942/tensilelite:/opt/rocm/lib:/opt/rocm/llvm/lib ./pack "$D/device" axis < "$D/axis.in"`.
Here `D=~/pt-data/codex-detaxis`. Compare `baseline/axis.out`,
`pack/axis.out` and `cpu/axis.out` with `detaxis.cpu axis --scratch`.

## D4. Ticket for D3; separate column sampling rule

**No device work yet.** `graph/detaxis/control-axis.json` pins the D3
authorization target `8c3216f0dac3f1f2ec6fc3a640061dda46648447`.
`tools/detaxis/worker.py:inputs,bound,runtime` binds releases by all
image bytes, not just the host digest (review-8 R7 #15); the inverse
UID maps are `52c21249a338…` Equality and `18c23e7050bf…` GridBased.
`acquire.py:permit,run,envelope` requires exact steering lines before
the lock and per case, validates both clock brackets without shifting
either clock and retains refusals. `detach.sh axis DRIVER stage HOST`
does only CPU preflight; `detach.sh axis DRIVER run HOST N` uses at most
six bodies under `orchestration/gpu-lock.sh -w 0` and
`tools/usotail/service.py:resource,available,attempt`, no clock changes.
No automatic retry. Publish the raw receipts before decoding them with
`detaxis.acquire axis DRIVER check RAW_SHA`. `frame.py:decode` validates
the complete ordered transcript and the analytical product hash. A
well-formed protected mismatch is **data**, not a parser exclusion.

**Column sampling.** CPU shape inventory shows both reduction and
no-reduction support on TT and NT. Before choosing any body, fix the
following algorithm. Take only active N-driven zero-bias GridBased FP16
cases with whole DepthU steps in these two layouts, same structural and
exposure guards as D3. Exclude D3 in full, including aliased indices
and typed macros. Within each layout aim for four reductions (two with
power-of-two shipped starts, two needing upward rounding) and four
non-lowering re-aim controls. Resolve exact reductions first, then rounded,
then controls; within each stratum TT then NT; D2's distance and hash.
Require a new text, problem, UID, symbol, index and typed macro for each
pick; take fewer if necessary. No substitution after a refusal. Check
the actual clean host **mode 2**, not a manually edited word. Predict
columns invariant; rows are at risk. OFF must protect rows, USO1 both.
Columns and times require distinct further authorizations.

## D5. Separate E1g panel registration (request `panel` on this commit)

**Scope.** T3 grants D3 only, issued 14:42:05 UTC. I adopt T3's
discrimination criterion: report unprotected breaks per layout × driver
and require at least one for each driver, in addition to zero protected
breaks, for mechanism support. Interpret NN narrowly. Flips are not
deployable. D3 receipts will be published before decoding, including
any refusal (`tools/detaxis/gates.py:score`). No timing grant yet.

**Column frame.** `tools/detaxis/column.py:stratum,select,registration`
runs the D4 algorithm, without access to the gates. The CPU pilot and
packet check preceded T3; rerun the full selection after the joint
D3/F1 check, retaining the identical roster. No actual D3 counts used.
`graph/detaxis/column.json:strata,rows`:

| layout | exact reduction | rounded reduction | re-aim only |
|---|---:|---:|---:|
| TT | 2/18 | 2/29 | 4/81 |
| NT | 2/58 | 2/63 | 4/127 |

Selected / eligible texts within each stratum (the pools can overlap,
the selections cannot). 16 distinct texts and typed macros, 41 entries
with aliases. `screen-column.json` revision 2: zero hard, soft or
warning; zero shared keys across the axis, column and both F1 files.
No chanphase GEMM candidates at this check (review-8 R8 #16). Check the
release namespace as in D4. Zero-valued bias is present, not removed.

**Prediction.** Path `graph/patterns/graph-core-uso2-keep-start-count.json:trigger,compensation`
via `tools/graph_core.py:e1_start_count`. Shipped starts 8 → 8 (four)
or 7 → 8 (four) instead of the plain re-aim's 16. The unchanged eight
are controls for **lowering SU**, not controls for re-aiming or keeping
the same distinct count. Check `rows[].predictions`: every OFF protects
rows, USO1 both, E1g columns. Same refusal, falsifier and all-output tests
as D3, but E1g is the real mode-2 API arm, never a flip. Require D3's
bare lane and identical frame, approvals, clocks and evidence procedures.

**Observed CPU A/B.** `cpu-column.json:bindings` and each frozen image:
32 common OFF and USO1 packets match the base on both candidate builds.
All 16 E1g words, geometry and remaining argument bytes also match the
prediction on both builds. Target CPU pack brackets 14:40:59–14:41:00
workstation and 14:40:07–14:40:08 target, UTC. Rebuild with
`detaxis.column`, verify with `detaxis.cpu column`, D3 packing commands
with `column.in` (argument `axis` on the base, `column` on the tip).

**Follow-up, conditional.** Only accepted gates may reach a later
timing freeze. Same incumbent OFF, strict and E1g; forecast both
E1g/OFF and E1g/USO1 via stock, extended Origami and zero. No fitted
alias term, no comparison to a timed plain re-aim. The incremental
effect of the cap alone is **not** identified by these arms.

## D6. D3 archive, before decoding

**Transport only.** `graph/detaxis/axis-raw.json:attempts` holds all 34
ordered receipts, SHA256 `14a8692e68c38eaf3fb0c9245d8747450cfd2a13fb2d235968160ef4a9a38360`.
No retries, no timing. T3 approval on D3 at 14:42:05 UTC, corroborated
by steering `7f277940cdb:notes/claude-steer-7.md:T4.3`. On December 17
the workstation brackets span 14:42:43.668–14:50:40.532, the bare MI300X
brackets 14:41:51.153–14:49:49.547 UTC; only the workstation orders the
approval. `tools/detaxis/detach.sh axis DRIVER run HOST N` under the
shared locks, N = 4, 6, 6, 6, 6, 6, with driver
`ea38693af146c578e2bfe9ee79c7c72414db7e10`. `detaxis.acquire axis DRIVER
publish` verified the envelopes. No pass inferred. Pattern database
unset. D5 column ticket `graph/detaxis/control-column.json` requests
`panel d86a15c8791da199b0d04f933e6abf7a7be04ac9`, not a grant.

## D7. Prospective verdict: the non-driver axis held

**Measured.** All 34 MI300X bodies, 94 arms, **0/136** predicted
invariant axes with even one bit difference. No missing arms or refusals.
This comprises 52 active arms with one protected axis, plus 8 natural
single-start and 34 USO1 arms with both. All exact, finite, nonempty and
two-poison replay checks passed. D6 `stdout`: HIP runtime and driver
70226015 throughout, device property 2100000 kHz. SMI at the idle
boundaries was 132/900 MHz, not a measurement of clock during a GEMM.

**Discrimination, T3.** Counts are arms with at least one difference on
the **unprotected** axis / multi-start arms. The first two columns
include flips; the last two exclude them. No unprotected break was
required per body or counted as a correct prediction.

| Layout | M: rows | N: columns | natural M: rows | natural N: columns |
|---|---:|---:|---:|---:|
| TT | 8/8 | 6/8 | — | 6/8 |
| NN | 0/1 | 0/1 | — | 0/1 |
| NT | 8/8 | 8/8 | — | 8/8 |
| TN | 7/9 | 4/9 | 1/2 | 4/7 |
| All | 23/26 | 18/26 | 1/2 | 18/24 |

Holding the body, problem and operands fixed, changing bit 29 moved the
observed difference from columns to rows in 17 pairs (6 TT, 8 NT, 3 TN).
In seven pairs only one arm showed a difference, in two neither did.
The result meets the predeclared requirement under **both** drivers and
rules out layout alone on these inputs. NN has one active pair (no
breaks) and three single-start controls; **non-discriminating**. Only
TN had natural active M cases, both BF16. There is no product flip,
claim about arbitrary inputs, or timing inference. Never infer that
both axes are safe from a particular all-equal output.

`graph/edits/codex-detaxis-axis.json:arms,measured_delta` binds each
prediction, both observed counts and the receipt hash. Replay D3 against
D6 from `polymorphic-tensile/` with `PYTHONPATH=tools:tools/demand`:

```sh
python3 -B -m detaxis.gates axis "$(git rev-parse ea38693af14)" "$(git rev-parse a1e5b0495dd)"
```

## D8. E1g test rules before decoding D5

**T4.** The column panel grant on D5 was issued at 14:54:00 UTC.
Same D6 transport, driver `a1e5b0495dd59f9bda4ee55dfd300e6a58ffdfbe`.
All three arms use the **same** `5ecc792883c` Release build. The base
in D5 was a CPU packet check only. `tools/detaxis/frame.cpp:main`
sets modes 0, 1 and 2 on public descriptors. D7 was already published.
`tools/detaxis/gates.py:column_checks` separates handoff acceptance
(all 16 E1g column checks present and clean), discrimination (any E1g
row breaks), and protected breaks on controls. Review-8 R9 #18 verified
the predictions and aliases independently. For R9 #17, recheck D7 and
require equal counts for equal same-pattern digests before scoring D5.

**Conditional timing design; not a grant.** Only if all protected checks
pass. No new bodies, price fitting, counter probes or substitution. Freeze
OFF, USO1 and E1g on the same actual incumbent with stock Origami, the
existing native extensions and zero. Price E1g/OFF first, E1g/USO1 second;
for each reference subtract its own cycles and divide by them for percent.
The zero comparator always predicts 0%, not a missing estimate. Report
the measured USO1/OFF contrast descriptively as context. Distinguish
re-aim controls from count reductions; these are not paired treatments
of the same body. No estimate of the cap alone or of host-side latency.

`frame.cpp:timeBlocks` times hot packet replay on general input only
after fresh bitwise gates and matching D5 identity. One locked process
per problem. Twelve blocks: all six arm permutations twice, each followed
by its reverse. Per slot four warmups, then `rows[].launch[10]` calls
between HIP events, separately recording enqueue time. Use the median
of 12 ratios of within-block two-slot means, not the ratio of medians.
Positive percent = slower. SD is sample SD of the 12 ratios × 100.
Flag differences at least one SD for review. As in `notes/codex-usotail.md:U7`,
floor = larger of two median within-arm absolute mirror differences
divided by pair means, in percent. Resolve sign above one floor and
score magnitude above two; neither a small point nor an unresolved
difference proves equivalence. No exclusions on timing, noise or clocks.

Use `tools/usotail/score.py:metrics` on complete, matched UIDs (one
problem each), absolute log-ratio error, paired percentile 95% bounds
on median-error gaps vs zero, 20,000 UID draws, seed 94206. Sign hits
and within-one-floor hits have the denominators above. Descriptive
timing check, not a population claim. Identical forecasts necessarily
tie regardless of timings. No timing result until separate `freeze`
and `acquisition` grants and raw publication. No retry or replacement.

**Raw publication.** `graph/detaxis/column-raw.json:attempts` SHA256
`2c84f4e94a0eb616767fdc8c4af16307ab1db0a157efd7f7b39821e6bb88ad74`.
All 16 envelopes in three detached batches (6, 6, 4). Workstation
14:54:36.854–14:56:55.797, device 14:53:44.821–14:56:03.466 UTC.
Grant corroboration `114d7a1bb43:notes/claude-steer-7.md:T5.2`.
These are not timing observations. No decode before push.

## D9. E1g passes the column gate; rows are not preserved

**Offline correction.** Reproduced review-8 R9 #17: a synthetic
same-output record changed a count without changing the identity.
`tools/detaxis/frame.py:decode` now enforces equal nonzero counts per
digest and equal difference counts per pattern and digest within each
case. `match_gate` compares the full metadata for a timing replay.
The negative fixtures use distinct digests for genuine falsifications.
`acquire.py:setup` takes the two historical transport/decoder file hashes
from their **driver commit** for offline panel replay only; no live
source check is relaxed. No relaunch. D7 reproduces byte for byte after
the change. Review-8 R10 #19 independently verified D7 including these
checks. The 136 checks are not independent draws.

**Observed, separate D5 cohort.** 16 bodies, 48 arms, zero violations
in 64 protected checks, no missing or refused. Runtime and driver
70226015; device property 2100000 kHz; idle SMI 132/900 MHz. OFF,
USO1 and E1g all used `5ecc792883c`, not a before/after binary switch
(`graph/detaxis/cpu-column.json:bindings.cpu,target,libraries`). Actual
mode 2 preserved columns on 16/16 and differed on rows on 16/16. USO1
held both axes on 16/16. OFF held rows on 16/16. T4 acceptance and
discrimination both pass. Here are bodies with unprotected differences:

| Layout | Mode 2 rows: exact / rounded / control | OFF columns: exact / rounded / control |
|---|---|---|
| TT | 2/2, 2/2, 4/4 | 2/2, 2/2, 3/4 |
| NT | 2/2, 2/2, 4/4 | 2/2, 2/2, 4/4 |

These observations distinguish the axis, **not** the cap from the
re-aim. No grouping, cost or general correctness inference. The handoff
note for `pt/handoff-uso2-start-count` lives here per T0; that product
branch contains only the patch series. No patch or branch change.
`tools/graph_core_patterns.py:PATTERNS` updates E1g `verification`, not
historical pairs, graph structure, price or eligibility. Reproduce the
edit `graph/edits/codex-detaxis-column.json:arms,measured_delta`:

```sh
PYTHONPATH=tools:tools/demand python3 -BO -m detaxis.gates column "$(git rev-parse a1e5b0495dd)" "$(git rev-parse 6eb689764c5)"
```

## D10. Timing freeze — requesting `freeze`, then `acquisition` on this commit

**Prospective, CPU only.** T5 accepted D7 and D8's descriptive design;
review-8 R11 #20 verified D9. No timing so far. Every one of the 16
D5 gate signatures must match. `tools/detaxis/forecast.py:admitted,price`
loads D5, D8 and D9, checks the corrected gate replay against the
published verdict, then applies the E1g pattern's trigger on the original
solution and binds `$E1_SU` only when its guard fires. The USO1 endpoint
also starts from OFF. All 48 closures reproduce the actual argument
words. No workgroup or kernel selection, inference weights, fitted price,
channel-map term or retune. Receipt: `graph/detaxis/freeze.json:rows`
(`31338cf2ed62da03e1178ae89a894cbce907e9805b32eab1e23f9ab528965606`),
projection `graph/edits/codex-detaxis-forecast.json:predicted_delta`.

**Predictions.** E1g/OFF and E1g/USO1: **0%** in every case for
stock, extended and zero. USO1/OFF is also flat. This is an exact
tie, not a sign success, a calibrated zero or equivalence. Using
`tools/usotail/model.py:estimate` with the phase-7 native trees, all
48 extended cycle counts equal stock. In each E1g contrast, predicted
L2 miss bytes change on 12/16 and concentration on 15/16, DRAM bytes
on none. The trace is sensitive but the price is not. Stock substitutes
a different internal WGM on 12/16 bodies (36 arms); all flags retained.
The extension passes the actual mapping and effective stagger; it does
not set a gfx942 phase penalty. It uses its existing cold model against
hot packet replay, a limitation. See `tools/graph_origami/backend.py:launch`,
`extensions.py:resolved_launch,options`, `shared/origami/src/origami/gemm_extensions.cpp:trace_panels,estimate_with_mechanisms`
and `gemm.cpp:2099–2143,2948–2956`. These are model observables, not
counter data or a diagnosis of hardware behavior.

**Request.** D8 protocol, all 16 cases in D5 order, only the three gated
arms, bare GPU 2 under shared locks. Calls per slot: 4, 4, 4, 4, 10, 4,
4, 4, 25, 4, 38, 4, 4, 4, 7, 4; 72 slots each. Use the D9 host and
exact frame. `tools/detaxis/acquire.py:setup,checked` checks both grants
against the same freeze commit, the published gate data and all gate
metadata on timing replay. `timing.py:observe,summarize` implements D8;
`test_timing.py` exercises nonzero prices, outliers, order, denominators
and ties. 20 CPU tests with assertions disabled. Raw before score.

```sh
BUILD=$HOME/pt-data/codex-detaxis/ext
bash tools/graph_origami/build.sh "$BUILD" "$(git rev-parse 6cec8bbf141)"  # fresh directory, once
PYTHONPATH=tools:tools/demand:$BUILD/py python3 -BO -m detaxis.forecast
PYTHONPATH=tools:tools/demand python3 -BO -m unittest detaxis.test_axis detaxis.test_frame detaxis.test_timing
```

## D11. Timing request bound to D10

`graph/detaxis/control-time.json` binds the panel to D5 and both
requested timing grants to `e0185f5936cde3a022deb5325022e218e4f48326`.
This is a request, **not** permission. The D10 CPU replay reproduced
both artifacts byte for byte. `tools/detaxis/worker.py:inputs,bound`
and `acquire.py:permit,run` require the corresponding steering lines
and D9 gate identities. Use `tools/detaxis/detach.sh time DRIVER stage
HOST` for CPU preflight only; `run HOST N` needs both grants. DRIVER
is this transport commit, not the forecast. No hardware change or
timed observation here. Pattern check skipped (no harness database).

## D12. Timing acquisition, before score

**Permission.** T6 issued `freeze` and `acquisition` at 15:10:10 UTC
on December 17, 2026, both on D10 (`aabf60fd0e1:notes/claude-steer-7.md:T8`).
`tools/detaxis/detach.sh time d0792b6b29d788eb2021e102ae31a662185b14c4
stage HOST` staged 16 cases (CPU only). D5 plan `51800b9e…`, D9 build,
same three arms. The grants permit D8 descriptive costs, not a new model
comparison. `tools/usotail/service.py:resource,available,attempt` requires
the shared lock and checks SMI and KFD before and after each process.

**CPU checks.** Replayed `detaxis.cpu axis --scratch` and `column
--scratch` against the three builds. Re-ran `7f277940cdb:tools/steer7/exposure_ledger.py`
`admit` on both exports with the pinned revision 2 digest and D5 build:
34 and 16 candidates, zero violations, soft hits or warnings. `disjoint`
with both `ba0e51b3f13:graph/underfill/CANDIDATES-*.json` files: zero
shared keys and zero index-only collisions across four files. No new GEMM
frame from chanphase (`fa6fd7232fd:notes/codex-chanphase.md:P13`).

**Archive.** Same detached driver, `run HOST N` for N = 6, 6, 4 in D5
order on bare MI300X GPU 2. No retries, replacements or clock changes.
Workstation brackets 15:11:05.344–15:13:05.402 UTC; device brackets
15:10:12.923–15:12:14.113 UTC. The workstation alone orders approvals.
`detaxis.acquire time DRIVER publish` verified the 16 envelopes, not the
timings. `graph/detaxis/time-raw.json:attempts` SHA256
`aa01bf407e69811f5d50c1dc70ba638b3caa91b34d356731ccce4c58bd5a4be0`.
No scoring before publication.

## D13. MI300X cost of column mode

**Measured, descriptive.** D12 (`f9cf8b7b104`) was pushed before scoring.
All 16 D5 UIDs and all 48 arm checks reproduced D9, including each
duplicate count and output hash. No refusals, exclusions or replacement.
One MI300X (gfx942, 304 CUs), HIP runtime/driver 70226015, 2100000 kHz
device property. All 32 idle boundaries read 132/900 MHz (SCLK/MCLK);
these are **not** clocks during execution. Same Release `5ecc792883c`
for all arms. Twelve mirrored blocks per body, 1,152 slots, 9,216 timed
calls. No slot had mean host enqueue time ≥ event time (maximum ratio
0.622). This is hot replay, not host/API latency. Source: D12
`graph/detaxis/time-raw.json:attempts`, `tools/detaxis/frame.cpp:timeBlocks`,
`graph/detaxis/score.json:rows` (including per-UID sample SD).

**D8 estimator.** Percent latency relative to the denominator. Medians
across UIDs; sign and magnitude use each UID's own floor, never the
median floor. See `graph/detaxis/score.json:summary` and
`graph/edits/codex-detaxis-timing.json:measured_delta`.

| Pair | Median % | Median floor pp | Median SD pp | Faster / unresolved / slower | Magnitudes resolved |
|---|---:|---:|---:|---|---:|
| E1g/OFF | −0.213 | 2.524 | 2.807 | 0 / 15 / 1 | 0/16 |
| E1g/USO1 | −0.193 | 2.288 | 2.824 | 1 / 15 / 0 | 0/16 |
| USO1/OFF (context) | +0.095 | 2.444 | 2.223 | 1 / 15 / 0 | 0/16 |

The only resolved signs were on three **different** problems. First
two need human review (≥ one SD); the third is below one SD despite
crossing the mirror floor. Zero-based `score.json:rows`:

| Row | Layout, stratum, index | Comparison | Change % | Floor pp | SD pp |
|---:|---|---|---:|---:|---:|
| 11 | TT, re-aim only, 2876 | E1g/OFF | +2.061 | 1.720 | 1.836 |
| 1 | TT, exact, 2366 | E1g/USO1 | −1.688 | 1.544 | 1.177 |
| 14 | NT, re-aim only, 128 | USO1/OFF | −1.504 | 1.429 | 2.275 |

| Layout, stratum | n | Median E1g/OFF % | Median E1g/USO1 % |
|---|---:|---:|---:|
| TT exact | 2 | +0.026 | −1.301 |
| TT rounded | 2 | −0.489 | −0.276 |
| TT re-aim only | 4 | −0.427 | −0.117 |
| NT exact | 2 | +0.017 | +0.121 |
| NT rounded | 2 | −0.236 | −0.355 |
| NT re-aim only | 4 | +0.304 | +0.265 |

**Interpretation.** No parity, general win or incremental cap effect
established. E1g restores column equivalence here; it does **not** supply
both axes. The USO1/OFF context does not transfer the +6.62% seen on six
local cases (`notes/codex-usotail.md:U10`) to these MI300X keys. The
three D10 forecasts coincide exactly, so this is not a test of which
model ranks or prices better. Median absolute log errors in table order
are 0.003164, 0.003399 and 0.004020 for **each** method. Every paired
error gap is zero with bounds [0, 0] by construction; rank undefined,
0/1 sign hits per pair and no magnitude denominator. No fitted edge or
product change. The result updates `handoff/uso2-start-count.md` and
the E1g pattern's `verification` only, not its historical recovery pairs.

```sh
PYTHONPATH=tools:tools/demand python3 -BO -m detaxis.timing "$(git rev-parse d0792b6b29d)" "$(git rev-parse f9cf8b7b104)"
```

**Replay checks.** D10 and D13 reproduce byte for byte. Review-8 R12
#24 also reproduced D10. The 20 D10 CPU tests and `tools/handoff_series.py`
pass. `python3 -B tools/test_handoff.py`: 7/9 here **and** in an archive
of `6cec8bbf141`. The two failures are unchanged split-pattern checks:
`PatternChecks.test_evidence_pins_and_product_links` requires `db6dd744142`
but `graph/patterns/graph-core-uso1-split.json:qualification` uses
`933285fba1d`; `test_struct_amendments_and_paired_cap` expects the earlier
sign text rather than the phase-6 qualification (`notes/codex-splitcost.md:1039`).
No unrelated test, split pattern or product commit changed.

## D14. Keep OFF where the natural driver protects the requirement

**T5, T6.** [Graph pattern](../graph/patterns/graph-core-uso1-preserved-axis.json)
and [handoff](../handoff/preserved-axis.md). This is a way to decide
**which bitwise check to try**, not permission to override an explicit
USO request. For a caller who needs duplicate equivalence, take the
strict `add_node(USO,mode=1)` control and consider `remove_node(USO)`
on the same body. That restores the natural packet, not the flipped
probe. Require D2 scope and a new bitwise check. `der:StaggerUMapping->K_START_SPREAD`
with the device clamp and driver tile count gives the rule:

| Starts | Row-only | Column-only | Both |
|---|---|---|---|
| Multiple, N driver (1) | Test OFF | No | No |
| Multiple, M driver (0) | No | Test OFF | No |
| One | Test OFF | Test OFF | Test OFF |

`tools/detaxis/recovery.py:protected` takes a screened D2 candidate,
its registered release kernel, the resolved OFF word and the exposure
sets. It repeats `registry.py:candidate`, checks the word against the
solution, applies the pattern through `tools/graph_core.py:apply_edit`
and checks the requested axes against `requirement_ok`. It does not
consume gate outcomes. The worker still has to attest MI300X and the
complete packet, UID and index (`worker.py:runtime`, `frame.cpp:main`).
The pattern is correctness-only, unpriced: neither `graph_core.py:pattern_lookup`
nor `graph_origami/menu.py:match` converts it into a performance offer.
This uses existing controls. No patch, branch update, price or new mode.

**Scope, not a new test.** From `618a3e10325:graph/edits/codex-detaxis-axis.json:arms`
exclude NN (one active pair without discrimination and three single
starts). That leaves **0/120** protected breaks on 85 correlated arms,
30 bodies in TT, NT and TN. Of 25 active natural arms, 23 N held rows
(18 broke columns), two M held columns (one broke rows). Both natural M
cases were TN BF16. Five more natural arms had one start; 30 strict
controls held both axes. The remaining 25 arms are flips, **not**
deployable; M evidence rests mostly on these. The 17 paired changes
from column to row differences all remain. No obligation for a driver
axis to differ; no inference to NN or general library coverage.

**Checks.** `python3 -B tools/graph_core_patterns.py` regenerates the
native catalogue. `python3 -B tools/graph_core.py check` passed. D7/D9
reproduce and 24 CPU tests pass, including `detaxis.test_recovery` on
the D3 roster and D7 counts. It rejects a flipped word, stale identity,
out-of-scope shape and contradictory axis rule. `tools/test_handoff.py:PatternChecks`
uses the exact D7 source pin for this new qualification only; D13's
two pre-existing split-check failures remain.

```sh
PYTHONPATH=tools:tools/demand python3 -BO -m unittest detaxis.test_axis detaxis.test_frame detaxis.test_timing detaxis.test_recovery
```

### D14a. Viewer evidence correction and T7

Review-8 R13 #25 (`bd01015cb76`) independently reproduced D13 from
D12. **#26 confirmed:** `sha256sum -c` found the stale D9 E1g digest;
`tools/graph_viz/generate.py:Inputs.verify_evidence` also refused the
missing D14 pin. Checked D13's verification-only diff and D14's new
correctness rule. Pinned the two exact blobs from `17c09c41638` and
`8722da80f41` respectively in `tools/graph_viz/evidence.sha256`. No
other pin, test or data changed. All checksums now pass, generation
produces 1,027 replays, 21 viewer tests pass, and the offline browser
check covers all 18 core and 26 Codex patterns without errors. T7:
the E1g handoff now says plainly that no USO1 slowdown cleared its floor
on these 16 MI300X problems. This is not a claim of zero cost.

```sh
out="$HOME/pt-data/codex-detaxis/viewer.html"
sha256sum --quiet -c tools/graph_viz/evidence.sha256
python3 -B tools/graph_viz/generate.py -o "$out"
python3 -B tools/graph_viz/test_graph_viz.py
python3 -B tools/graph_viz/check_browser.py "$out"
```

### D14b. A matching row and recipe are not an identity check

Review-8 R14 #27 (`f8bed187ad7`) independently checked the D14 counts.
**#28 reproduced** on `6138036103c` with that revision of the reviewer's
`tools/codex_review_recovery8.py`: the two viewer pins matched but all
six malformed recipes still produced a column offer when the caller
rebuilt the row to match. The flaw was in the reusable CPU guard, not
in the D3 registration or observed launches.

`tools/detaxis/recovery.py:check_identity,protected` now validates the
release, nonnegative integer index (not bool), canonical nonzero 64-bit
UID, digest syntax, typed macro and selected alias. For registered rows
it also recomputes predictions and the **whole** launch, including the
pick and OFF bytes. `test_recovery.py:test_reject_self_consistent_bad_identities,test_registered_launch_is_binding`
cover the counterexamples, missing fields, stale aliases and packet
changes. All 26 CPU tests pass; D7, D9 and D13 reproduce unchanged.
These consistency checks do **not** replace `registry.py:pool,inventory`
or device attestation: the caller needs the genuine release, ExactLogic
pick and inverse UID map, not an arbitrary self-consistent recipe.

## D15. Local replication: selection rule before screening

**T7, CPU first.** Try D4 unchanged on gfx1201: FP16 input **and output**,
TT and NT GridBased, zero bias, natural N driver, multiple starts, whole
DepthU steps. Keep D2's shape guards, D4's quotas, order and uniqueness
(`tools/detaxis/column.py:stratum,select`), ledger 7 revision 2, all F1
including aliases and the entire local BF16 TT pool, and D3/D5 exclusions.
No TN, mixed-output or forced-driver fallback. If even the necessary
source and exposure checks leave no candidate, stop on CPU. Otherwise
require a bound device library and handoff build, packet A/B, ledger 2.1
admission and joint disjoint check before a panel request. No timing
without accepted gates, a new D8 freeze and both grants. No use of U10
as a timing forecast: those six cases were TN with an M driver.

### D15 result: no eligible local key

**CPU exclusion proof, not a failed gate.** Rule `6138036103c`. Replay
`PYTHONPATH=tools python3 -BO -m detaxis.local` in `polymorphic-tensile/`.
`tools/detaxis/local.py:screen` reads the problem headers of all 42 files
at `6cec8bbf141:projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/gfx1201/GridBased/`.
Only the TT family `gfx1201_Cijk_Alik_Bjlk_HHS_BH_Bias_SHB_HA_S_SAB_SCD_SAV_UserArgs.yaml`
qualifies by layout and type (376 solutions, 7,000 exact keys). No NT
family has both the required inputs and output.

Of **176** natural N keys with nonzero stagger, six miss shape or whole
step. Of the remaining 170, **53** hit hard typed macros and **116**
hit soft ones. `tools/detaxis/local.py:tiers` uses revision 2 and the
2.1 loader (`7f277940cdb:tools/steer7/exposure_ledger.py:load,norm_macro`),
including HHS → f16 and hard precedence. The last key is 512×3072×64,
batch 1, source solution 0. Its FP16 stride 256 and DepthU 32 give
shift 2. Two K iterations are fewer than even `1 << 2`; SU 32 clamps
to **0**, i.e. **one start**. See `tools/graph_core.py:stride_shift,effective_su`,
`projects/hipblaslt/tensilelite/tensilelite/SolutionStructs/Solution.py:5531–5548`
and `KernelWriterAssembly.py:8508–8521` in the same project.

This leaves **zero possible candidates before** the release, alias and
peer checks, which can only remove keys. No build, admission, joint
screen of a new file, grant request or GPU launch. Not a result about
other gfx1201 families. [Graph record](../graph/edits/codex-detaxis-local.json):
`counts,remaining_single_start,evidence`; both time fields null. Review-8
R15 #30 (`30ceb340df0:tools/codex_review_detaxis8.py:local`) independently
gets the same zero upper bound.

## D16. Item 4 verdict

**Yes for the protected axis in scope; no demonstrated time recovery.**
The prediction is about **which duplicates must match in a given
launch**, not whether a different order will round differently. Read
`der:StaggerUMapping->K_START_SPREAD` on the selected solution, check the
actual packet, clamp the starts, and gate the requested axis bitwise.
No retuning, substitution, new price, patch or change to the graph schema.

| Question | Evidence and decision |
|---|---|
| Was this already known? | D1 (`445458900f9`): no protected mismatch in 129 usable historical cases, nine missing. All TN; retrospective only. |
| Does the driver distinguish axes on new bodies? | D3 → D7 (`8c3216f0dac` → `618a3e10325`): 0/136 protected breaks, 94 arms on 34 bodies. In 17 matched pairs, changing only the driver moved the observed difference from columns to rows. No inevitable failure on the driver axis. |
| What may a caller try? | D14 (`8722da80f41`, guard `ac0505b7b66`): for a duplicate requirement only, test natural OFF for rows with N, columns with M, both with one start. TT/NT/TN only, 0/120 correlated protected checks. Only two active natural M cases, both TN BF16; flips are probes. No NN rule, no weakening strict USO. |
| Is E1g a column solution? | D5 → D9 (`d86a15c8791` → `286ee3b3583`): on 16 separate TT/NT FP16 incumbents, columns matched on 16/16 and rows differed on 16/16. USO1 preserved both. This supports a guarded column check, not a default. |
| Did E1g buy speed? | D10 → D13 (`e0185f5936c` → `17c09c41638`): E1g/OFF −0.213%, E1g/USO1 −0.193%, USO1/OFF +0.095%. Each has 15 unresolved signs and **no resolved magnitudes**. One E1g slowdown vs OFF and one gain vs USO1, on different keys. No measurable USO1 slowdown to recover here. No equivalence, isolated cap effect, or ranking: stock, extended and zero all forecast 0%. |

The OFF rule is a **correctness** pattern, not a time offer. The E1g
results update `verification`, not the historical performance pairs.
The product series stays at `pt/handoff-uso2-start-count` (`5ecc792883c`);
the handoff notes live here per T0. D15 offers no local extension. D13
does not price USO1 → TIME or test split magnitude; those are separate
phase questions.

**Checks and limits.** D3/D5 CPU packet checks, D7/D9 gate replays,
D10 forecasts and D13 score reproduce. The 26 detaxis tests, graph-core
checks, handoff series check, viewer checks (D14a) and R14 #28 reproducer
pass. `tools/test_handoff.py` still has the two **pre-existing** failures
in `PatternChecks.test_evidence_pins_and_product_links` and
`PatternChecks.test_struct_amendments_and_paired_cap` (7/9 also at
`6cec8bbf141`; D13 and review-8 R13 #26). Neither split assertion nor its
evidence was changed to pass.

### What would move the answer next

1. **Transfer of the OFF rule.** On a new release, pre-register fresh
   natural M drivers in TT/NT and both drivers in NN, retaining one-start
   and strict controls. Require zero protected breaks and observable
   discrimination under both drivers before extending the pattern. An
   empty cell or a non-discriminating pair cannot extend it.
2. **Isolate the cost of the cap.** On fresh active N cases where the
   graph predicts an actual start reduction, compare E1g **directly to
   plain mode-2 re-aim** on the same text, keeping OFF and USO1 controls.
   The D5 re-aim-only cases are different bodies, not that contrast.
   Predeclare precision and a practical equivalence margin; freeze all
   deltas before timing and gate every arm. If the forecasts tie again,
   report costs only. Neither proposal is registered or authorized; both
   need new exclusions and steering grants.
