# Which duplicate axis survives the shipped K rotation?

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
