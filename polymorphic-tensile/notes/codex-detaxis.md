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
