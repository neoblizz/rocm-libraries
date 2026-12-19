# OptGraph: incumbent analysis on CPU

Use a TensileLite development environment with rocisa and `amdclang++` available.
The compiler probes gfx942 capabilities; no GPU or client build is required.
From `projects/hipblaslt/tensilelite` in a source checkout:

```sh
HIP_VISIBLE_DEVICES=-1 ROCR_VISIBLE_DEVICES=-1 python -m pytest -q tensilelite/OptGraph/tests
```

## Produce a plan

```sh
logic=../library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/aquavanjaram/gfx942
python -m tensilelite.OptGraph "$logic/Equality/aquavanjaram_Cijk_Ailk_Bljk_BBS_BH_Bias_UserArgs.yaml"
```

The Python entry point is `tensilelite.OptGraph.enumerate_edits(logic_file) -> dict`.
`dumps(plan)` returns sorted, two-space JSON with a final LF. Run from an in-tree
Git checkout: `source` records the relative path, YAML SHA-256 and checkout HEAD.
`source.tensilelite_dirty` is true for staged, unstaged or non-ignored untracked
changes in that checkout. Only the flag is recorded, not the changed paths.
Keep generated plans outside the tree for reproducible clean-checkout reports.
Missing Git provenance is an input error (CLI exit 2).
By default, `source.edit_id_scheme` is `logic-row-v1`. Each `id` is SHA-256
over a JSON object with exactly `logic_sha256` (from `source`), `exact_index`, `solution_index`,
`param`, `from` and `to`, encoded by `dumps` as UTF-8. It identifies a logical
edit, **not** the evidence for it. Bind the full plan separately before reusing
scores or verification. For older readers, `enumerate_edits(..., edit_id_scheme=None)`
emits an unmarked legacy plan using the complete row excluding `id`.
`exact_index` is the zero-based file row; `solution_index` is the **YAML-local**
slot referenced by that row. As in `MatchingLibrary.FromOriginalState`, this is
positional: a duplicated `SolutionIndex` label cannot overwrite another slot.
Invalid slots and non-integer dimensions are input errors. An exact row with
a zero or negative extent retains its identity in `unresolved`, without an edit.
`source.library_type` preserves the declared matching mode, not the directory
name. A `GridBased` table row is an anchor, not proof that the runtime will
dispatch that slot for the given shape.
Stored names are preferred. For missing names, the planner prepares a private
kernel copy via `getKernels()` before naming it, just as library creation does.
An installed library can renumber solutions and regenerate names. Confirm the
installed index and symbol before verification; never launch on a file index alone.

For each exact row, a positive split goes to 1 (removal) or from 1 to 2
(addition). For `GlobalSplitU=-1`, the planner now resolves the natural split
**per exact key** before proposing the same edits. It models the unoverridden
launch on the scorer's offline gfx942 profile (304 CUs), not a detected GPU.
A null `CUCount` imposes no restriction. A conflicting count, unbound mapping,
grouped GEMM, persistent execution (including Stream-K), fused all-to-all, or
missing exact dimensions cannot supply an automatic split. GSU 0 is not a grid
split. `unresolved` explains skipped edits; WGM remains independent.

In `optgraph.edits/1`, `from` is the resolved integer. Only automatic GSU
edits carry `derived_changes.AutoGSU: [-1, from]`. For example, a split of 2
produces `from: 2`, `to: 1`, `direction: removal`, `AutoGSU: [-1, 2]` and,
where applicable, `WorkspaceCheck: [[4, 0, 2], [4, 0, 1]]`. The last element
of each workspace descriptor is the effective split. The original YAML, UID,
active signature and logic digest still identify the automatic incumbent.
Rewriting the YAML to force 2 changes its digest and therefore the edit ID.
Neither resolution nor a score authorizes delivery. The verification queue
excludes additions by default, and only a measured, verified win may ship.

`auto_gsu.py:AutoGSU` uses `Contractions.py:SizeMapping.FromOriginalState`
for tile, workgroup and synchronizer geometry. It implements
`src/ContractionSolution.cpp:1430-1462,1815-1892` for an ordinary GEMM with
one free dimension per operand, one batch dimension and one K dimension.
Each exact table slot is replayed once per distinct resolved split, not once
per shape. GridBased anchors still do not prove runtime selection.

Only custom-WGM-capable kernels get a WGM change: remove mapping (1) or, from 1,
restore the generator default. `--wgm N` or `wgm=N` requests a single alternative
instead; an unchanged, automatic or packed mapping is not a candidate. A positive
runtime-support flag does not replace the separate `legal` or device checks.
`source.legality_scope` is `generator_only`: `legal` means the edited solution
passed derivation without normalizing the requested value. The limits used to
resolve the **incumbent** do not validate the **edited** launch against runtime
predicates such as `GlobalSplitUCheckMinK` or `WorkspaceCheck`.

`equivalence` groups solution IDs, not edit IDs. `active_signature` on the plan
identifies the **incumbent**. `code_objects={index: path}` supplies explicit
file-local bindings. The hash covers the whole file, which may contain several
kernels. Missing hashes have a reason and never form a group. An optional
`dominance(fingerprint)` callback can return an external group key or `None`;
no scorer, comparison or kernel choice runs by default.

To deduplicate across files without materializing edit plans for all shapes,
pass a stream of `solution_fingerprints` to `equivalence_groups`:

```python
from tensilelite.OptGraph import equivalence_groups, solution_fingerprints

groups = equivalence_groups(
    fingerprint for path in logic_files for fingerprint in solution_fingerprints(path)
)
```

This visits unreferenced solutions and non-exact libraries too. Look at
`fingerprint.unsupported_reason` for incumbents that cannot be replayed, e.g.
handwritten code or `NoReject`. These have no active-signature group. The
solution ID is the stored UID or, if absent, the YAML digest and slot.

## Inspect the graph

`load_logic(path)` uses `LibraryIO` to construct live gfx942 solutions.
`Oracle(solution).evaluate("GlobalSplitU", 1)` replays the control and edit on
separate copies of the incumbent. It resets both assignment flags. The verdict
contains generator legality, rejection reasons, derived changes (excluding the
requested edit), the edited signature and the trace. Failed derivations have no
completed closure. The incumbent and generator defaults are never edited.
`verdict.reject_reasons` excludes earlier DepthU attempts that the generator
retried by resetting `Valid`. `verdict.trace.reject_reasons` retains the full
history for inspection, even if a later attempt succeeded.

Only an explicit `with track(state) as (tracked, trace)` uses the dict proxy;
pass `tracked` to the derivation. `enabled=False` passes the input dict through.
Exiting the scope or pickling the state leaves plain dictionaries, not a live trace.
There is no global switch, monkey-patch or change to normal solution construction.
The proxy observes named lookups, not bulk copies or iteration. It attributes
reads since the previous write to the next write or the generator's `reject`
call and records keys looked up by `Component` and `Components` helpers. These
are observed edges, not proof of causality or a trace of unexecuted assembly
generation. Legality comes from TensileLite itself, not from those edges.

The active signature conservatively hashes replayed values for all observed
reads (including unregistered geometry), the full and minimal parameter sets
and solution defaults. This covers codegen inputs that derivation never reads.
It includes the complete problem and argument support records, CU count, device
names, code object version, stored kernel name and compile key on the replayed
state. That key is a grouping guard, not the emitted symbol: preparing a kernel
can add a `K1` token.
Solution indices, UIDs, solution labels and assignment flags are not inputs.
This may separate equivalent solutions; matching signatures do **not** establish
identical machine code, performance or launch eligibility. Never substitute
kernels or reuse predictions on this basis.
