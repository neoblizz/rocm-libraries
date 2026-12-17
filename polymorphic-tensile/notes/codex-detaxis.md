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
