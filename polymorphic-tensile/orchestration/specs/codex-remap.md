# Spec: codex-remap (Codex session) - independent prototype of a two-sided-USO-safe same-kernel fix

## Goal
Independently prototype a fix that satisfies BOTH axes of the USO contract (row AND column bitwise equivalence) within the
SAME kernel/solution, while delivering the memory-channel spread that StaggerU provides: a deterministic tile/workgroup
remap with a FIXED K summation order, framed as a graph ADD-NODE edit with a predicted delta derived from structure.
The standing directives in _common.md apply: graph edits, NO RETUNING, no kernel substitution, origami reference only,
USO scope is row-wise OR column-wise equivalence (the column-only one-axis variant is in scope; you own the two-sided case).

## Read first
Repo AGENTS.md/CLAUDE.md files, polymorphic-tensile/notes/* and notes/decisions.md. Then read-only:
- pt/graph-delta: notes/graph-delta.md (mechanism node K_START_SPREAD, axis theorem, option B "GSU with
  GlobalSplitUCoalesced=0", performance edges), data/graph_delta_samekernel_gfx1201.csv
- pt/uniform-summation-order and pt/uso-fp8 notes for the row/column harnesses (bench/gfx1201/rowcol_equivalence_harness.cpp,
  graph_delta_axis.sh).

## Coordination with pt-graph-delta
pt-graph-delta works on the one-axis StaggerUMapping rewire and has derived (not measured) a two-sided GSU route. Read its
branch read-only (git fetch origin pt/graph-delta) and state in notes/codex-remap.md which designs it is pursuing. Choose a
DIFFERENT design where possible, e.g. a deterministic workgroup-to-tile remap / swizzle of the launch order that changes
which workgroups are co-resident and when they issue their K reads, without changing any workgroup's K traversal order
(so each output element's summation order is unchanged), or a deterministic K-start offset driven by a summation-index
quantity that is identical for all outputs. Record the design choice and why it differs.

## Tasks
1. Mechanism and constraints from source (file:line): how workgroups map to output tiles (WorkGroupMapping, WGM swizzle,
   serial numbering), where the K-loop starts, what determines channel spread, and what USO changes.
2. Design: define the add-node edit precisely (new parameter or codegen change), prove or argue that each output element's
   K summation order is unchanged (both axes safe), and predict the spread and the performance delta per regime
   (occupancy, K depth, tiles/CU) from structure, with provenance for constants.
3. Prototype: implement the minimal change in a scratch copy or via existing runtime knobs if any exist; build only in your
   own build dir ~/pt-build/codex-remap following notes/baseline-gfx1201.md. CPU codegen/asm checks first.
4. Validate predictions with minimal GPU A/B under polymorphic-tensile/orchestration/gpu-lock.sh (short batches,
   gpu_busy_check.sh first, ABBA, >= 4 repeats, noise floor): performance vs StaggerU-on baseline and vs StaggerU=0, and
   bitwise row AND column equivalence on the exact launch config. Focus on the 128-512 token band.
5. Write notes/codex-remap.md: design, proof/argument of fixed K order, predicted vs measured deltas, equivalence results,
   comparison with pt/graph-delta's designs, and what remains open. Report honestly if the design fails.

## Done criteria
Design, prototype and validation complete or explicitly blocked; committed and pushed to pt/codex-remap; STATUS.md
canonical line "Phase: DONE".
