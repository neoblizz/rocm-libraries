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
