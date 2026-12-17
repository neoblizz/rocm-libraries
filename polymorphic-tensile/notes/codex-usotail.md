# Can L2 request imbalance price the same kernel's USO1 clamp?

Paths are relative to `polymorphic-tensile/` except `TL/` =
`projects/hipblaslt/tensilelite/` and `O/` = `shared/origami/`.

## U0. What the bitwise evidence establishes (December 17, 2026)

**Verified graph edit.** `graph/graph-v2.json:clamp:USO1->StaggerU`,
`clamp:USO1->StaggerUMapping` and `clamp:USO1->strideShift` remove
the workgroup-dependent K start (`TL/src/ContractionSolution.cpp:calculateAutoStaggerU`).
Append **observed**, not universal, edges from USO1 to row and column
equivalence. Do not change the structural edges or infer a time price.

**Replayed measurements, not new runs.** In `graph/edits/codex-usotail-determinism.json`
the support is exactly `facts.<label>.cases`.
Each row names the UID, release index, symbol and body hashes, shape key,
and receipt source, zero-based attempt ordinal and SHA256. `evidence`
binds the source labels to file paths, hashes and commits on the research
base. Counts are cases, not independent trials. Control means OFF on the
same workload, not bitwise comparison of the two modes' output matrices.

| Label, TN inputs | Planned | USO1 clean on both axes | OFF fails either | Not certified |
|---|---:|---:|---:|---:|
| A6 gfx942 FP16 g=1 | 111 | 111 | 84 (all active) | 0 |
| K1 gfx942 BF16 g=1 | 8 | 8 | 4 | 0 |
| K8 gfx942 BF16 g=1 | 19 | 10 | 3 | 9 transport losses |
| B-gfx942 BF16 g=1 and g=2/4 | 25 | 21 (17/4 split) | not tested | 4 |
| B-gfx1201 BF16 g=1 and g=2/4 | 35 | 33 (27/6 split) | not tested | 2 |

`tools/usotail/facts.py:static,split_gates` checks the original plan,
packet and all-element gates via `tools/codex_review_demand6.py:gates`,
`tools/codex_review_kprobe6.py:probe,decode`, `tools/codex_review_kpanel6.py:gates,measurement`
and `tools/codex_review_split6.py:staged,scheduled,products,confirm_packets`.
K8's gate must reproduce on its acquisition. A6 has 91 active and 20 inactive
(`graph/edits/codex-demand-gate.json:bitwise`). B sets USO1 in **both**
arms (`tools/splitx/probe.cpp:269,327,424`): 21 and 29 distinct UIDs,
respectively, each case checked twice per axis and arm (168 and 264 checks).
This neither tests OFF vs USO1 at g>1 nor proves equality across reductions.
Duplicate-axis equality is not run-to-run randomness or a guarantee on
new kernels, inputs or shapes. Timing support is a different denominator.

CPU replay from repository root, with the phase-five branches fetched:

```sh
export PYTHONPATH=polymorphic-tensile/tools
python3 -B -m usotail.facts
python3 -B -m unittest usotail.test_facts
```

## U1. Proposed support for steering — no acquisition requested yet

**Prior evidence.** Both exposed tails have K=2048, DU=128, PGR=2, N-driven
stagger, and GSU1 (`graph/origami/demand/panel.json:rows,kernels`, UIDs
`0uR2vpkkPu6W`, `0uR2vpkb3wuN`; `notes/codex-demand.md:A9`). Neither
outcome enters a price. The gfx942 FP16 TN GridBased file explicitly sets
StaggerU=0 on the solution overrides, unlike the TT file (both under
`projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/aquavanjaram/gfx942/GridBased/`,
`aquavanjaram_Cijk_Alik_{Bljk,Bjlk}_HHS_BH_Bias_HAS_SAV_UserArgs.yaml:Solutions`).

**Proposed, not timed.** Use active FP16 **TT** GridBased shipped keys on
gfx942, K=2048, same N-driven request, DU=128 where possible. Require the
actual OFF winner and GSU1 at those keys, not a forced split or a new
assignment. This changes B layout relative to A; it tests a hypothesis,
not reproduction of either exposed tail. Local replication on gfx1201
uses its active TN GridBased keys and the same K/DU class, descriptively.
No transplant of an MI300X rate to RDNA. Review-7 R1: reject all K1/K5
plans and aliases and B20 groups as well as ledger 5, including refused or
unmeasured cases. Separate the counter cohort by macro, identity, problem
and compiled text. Capture max/mean TCC read and request counts on the
bare MI300X; use both bare and scheduled lanes for prospective testing.
Whole-dispatch imbalance may miss **transient** concentration. A new
time edge is a hypothesis, not a deployment rule or a recovery patch.
