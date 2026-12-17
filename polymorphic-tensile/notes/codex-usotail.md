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

## U2. Locked cohorts and design request (CPU only)

`T/` below means `tools/usotail/`; `G/` means `graph/origami/usotail/`.
Request design approval for the following sets. **Not** a timing or
counter request yet. `graph/edits/codex-usotail-{gfx942,gfx1201}.json:evidence`
pins each plan. The FP16 TT primary is a regime transfer, **not** the
exposed TN tail, a fresh estimate on A, or evidence for all FP16.

| Plan | Keys, UIDs, symbols and bodies (one each) | K/DU=16 | K/DU=32 | Location |
|---|---:|---:|---:|---|
| `G/probe.json` | 8 | 4 | 4 | bare MI300X, counters only |
| `G/panel.json` | 32 | 8 | 24 | 16 bare + 16 scheduled MI300X |
| `G/local.json` | 6 | 5 | 1 | gfx1201 timing only, descriptive |

**Checked before dispatch.** `T/device.sh` scoped an unmodified GridBased
TT logic file to the gfx942 release build, not a reconstruction of the
full product's selector. `T/registry.py:release,object_table` joins **all**
285,772 TT keys and 9,699 local TN keys by ExactLogic → serialized index
→ solution UID and inverse → ELF symbol, ABI and text. `G/*:release`
identifies the source logic relative to the `asm_full` directory in U1,
the images and host digests. `T/build.sh` builds the same `frame.cpp`
from `tools/graph_origami/fresh_probe.cpp` and `T/frame.patch` separately
for each platform. The first local `ldd -r` found unresolved rocRoller
symbols with the system library. Using the pinned build's own rocRoller
resolves them; `G/local.json:release.libraries`. No device execution.

**Exposure and sampling.** Review-7 R1 #1–2 and R2 #4–5. `T/registry.py:ledger,expand_release`
joins both tiers of ledger 5, the independent prior-release expansion
(`tools/codex_review_kstart6.py:expanded,exclusions`, re-derived with
`--audit`), both full K plans including the nine losses, and B20
`graph/splitx/aliases.json:panels.*.groups`. A prior UID, symbol, body or
local index also blocks its aliases and their typed macros in the actual
release. Cross-build gfx942 ordinal equality is not identity. All three
`G/*-candidates.json` lists separately pass the ledger's `admit` check
(`T/register.py:documents`). R2's B local correction: the 33 accepted
gates span 29 UIDs but only 26 texts, not 33 independent replications.

`T/registry.py:candidate` restricts to active, budgeted, supported K=2048
keys. `T/register.py:nearest,cohorts,selection,validate` takes the minimum
Manhattan distance to (2048,2048) per body with DU 128 or 64, ties by
hashed ID. Use **all** six surviving local texts. Per primary DU, order
macro groups by increasing body count then nearest key. Take one from
each of the first four groups for the counter probe; reserve **all** their
aliases and macros. Take up to 24 remaining bodies in hashed order for the
panel, alternating lanes within DU. No transferred sizes, price-based
selection, fallback for a refused row, or extra chance at a primary test.

**Graph closure and CPU A/B.** No kernel assembly edit: one compiled
function per pair. The CPU comparison is of the two registered normalized
argument images (`T/frame.py:packet_args`, `G/*:rows[].launch[-2:]`).
Only high bits of word 1 differ. TT's 1,092 solution overrides have
auto-GSU: require >152 groups, so `floor(304/groups) <= 1` and default g=1
(`TL/src/ContractionSolution.cpp:calculateAutoGSU`). Do **not** set GSU.
Require that same actual low word, grid, WGM and XCC and all other argument
bytes at the gate. `rows[].placement` records the driver, shift, distinct
K offsets, WGM and XCC. The two prior A bodies have eight starts and
shifts **0 and 1**; TT here has shift 0, requested SU16, XCC8 instead of
XCC1. K/DU is matched, not the whole placement. Local is M-driven. There
is no non-power-of-two negative control here: no test of necessity.

Replay the three registrations with the releases present:

```sh
export PYTHONPATH=polymorphic-tensile/tools
python3 -B -m usotail.registry gfx1201 --audit
python3 -B -m usotail.register gfx1201
python3 -B -m usotail.register gfx942
```
