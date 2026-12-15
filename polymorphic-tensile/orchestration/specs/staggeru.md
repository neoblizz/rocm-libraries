# Spec: staggeru (research)

## Objective
Deep dive into StaggerU and its neighbors (StaggerUStride, StaggerUMapping, any WorkGroupMapping / GlobalSplitU /
GSU algorithm / StreamK interactions) so we know exactly what removing it from the RDNA libraries means, whether it
actually affects numerics, and how to re-tune affected solutions analytically with minimal benchmarks.

## Questions to answer (with path:line citations)
1. Semantics: what does StaggerU do in the generated kernel (start offset of the unroll/K loop per workgroup, wrap
   logic, how stride/mapping are computed, which kernel args/SGPRs it uses, runtime vs compile-time parts, how the
   host side sets the stagger value — check hipBLASLt/TensileLite host code for staggerU kernel args too).
2. Numerics: does StaggerU change the order of K-dimension accumulation? Reason it through: if each workgroup still
   accumulates the full K range but starting at a different offset (rotated), floating-point summation order changes,
   so results can depend on the stagger value — and the stagger value can depend on workgroup id / problem size.
   Determine whether the result is run-to-run deterministic (same shape, same kernel) and whether it differs across
   shapes/batches/solutions for the same row. Contrast with GSU (multiple workgroups on K with atomics or a
   reduction kernel) and StreamK which may be the real non-determinism sources. Report truthfully; design a tiny
   numerical experiment (to be run by the baseline session) that would confirm it.
3. How to disable: is there a global/codegen switch, a solution parameter value (StaggerU: 0), library-logic edits,
   or a runtime env/flag? What happens to kernels (code size, VGPR/SGPR usage, instruction scheduling) when disabled?
   Is it cheap to regenerate only those kernels?
4. Statistics: for each RDNA arch (gfx1103, gfx1150-1153, gfx1170/1171, gfx1200, gfx1201, gfx1250) — number of logic
   files, solutions, fraction with StaggerU != 0, value distribution of StaggerU/StaggerUStride/StaggerUMapping,
   correlation with tile size, depth-U, GSU, data type, and transpose layout. Do the same for gfx942/gfx950 briefly
   for contrast. Put a reusable script in polymorphic-tensile/tools/staggeru_stats.py (outputs to ~/pt-data/staggeru/).
5. Performance theory: why does StaggerU help (channel/bank conflicts on memory controllers / TLB / MALL partition
   camping when many WGs read the same K-offset concurrently)? Which shapes/layouts benefit most? On RDNA4 (gfx1201)
   what memory-system facts (channels, interleave granularity, L2/MALL) matter? Cite sources (code comments, docs,
   commit messages; web public docs allowed).
6. Analytical re-tuning plan: propose how to remove StaggerU and pick replacement settings without full retuning,
   e.g. (a) classify affected solutions by predicted sensitivity (stride pattern of K-reads vs channel interleave),
   (b) for each class pick candidate compensating params (WorkGroupMapping, swizzle, tile shape, PrefetchGlobalRead,
   different solution from the same logic file that has StaggerU=0) using the param graph, (c) a minimal benchmark set
   (representative shapes per class) to calibrate, (d) acceptance test (no regression > X% on a defined shape set,
   bitwise determinism checks). Estimate the number of benchmarks needed vs brute force.

## Deliverables
- polymorphic-tensile/notes/staggeru.md (answers to all questions, verified vs hypothesis marked).
- polymorphic-tensile/tools/staggeru_stats.py + compact summary table in the note.
- A short "experiment requests" section for the baseline/bench session (exact GEMMs and what to compare).

## Done criteria
All six questions answered with citations; stats for gfx1200/gfx1201 at minimum, ideally all RDNA archs; plan
written; committed, pushed; STATUS.md Phase: DONE. No benchmarking in this session (CPU-only analysis is fine).

## Addendum (orchestrator): build on prior work
- PR ROCm/rocm-libraries#17802 (gfx950 StaggerU=0 conversion + SU0 retune merge) is required reading: summarize its
  method (how solutions were converted, what was retuned, how they validated "no regression", tooling used, results),
  cite files, and design the RDNA plan as an adaptation of it (what carries over, what differs for gfx1200/gfx1201).
- Use shared/origami as the analytical selection model in your re-tuning plan where it fits.
- Measurement plan must follow projects/hipblaslt/harness (ab.md, PROFILING.md) and the stinkytofu compare flow: first a
  CPU assembly diff (generate kernels with StaggerU as shipped vs StaggerU=0 for the RDNA logic) to identify which
  kernels actually change; only those go to GPU A/B. If generating a handful of kernels on CPU is feasible, do it for a
  few representative gfx1201 solutions and report the diff (CPU-only; no GPU).
- Also read vmijovic/streamk-rdna-findings and users/davidd-amd/tensilelite-streamk-ws-fix for related RDNA findings.
