# batch-invariance

Phase: DONE

## Done

### Hypotheses (ledger: notes/batch-invariance.md section 11)
- **H1 VERIFIED, and the spec's premise corrected.** A pinned solution is batch-invariant across
  M=1..8192 *with the shipped StaggerU=32 live*. All five StaggerUMapping values feed the stagger
  a function of the element's OWN tile coordinate, never the token-tile count
  (KernelWriterAssembly.py:8525-8561); the clamp uses ceil(K/DepthU) (:8508-8517).
  **StaggerU does not break batch invariance** — it breaks uniformity within a launch.
- **H2 VERIFIED.** Signature written down (section 4). Macro-tile and DepthU are NOT in it; DepthU
  enters only through the stagger clamp, so it drops out once the stagger is 0. 33 experiments
  spanning DepthU 16..256 and tiles 16x16..256x256 give one identical hash under USO. With stagger
  live, the hash groups are fully explained by (mapping, MacroTile0, clamp).
- **H3 VERIFIED for GSU; vacuous for StreamK.** gfx1201 f16 ships no StreamK and no LocalSplitU
  (782/782 TPSN, LSU=1). GlobalSplitU=-1 (auto) is the live hazard: calculateAutoGSU divides the
  CU count by a workgroup count that includes the token dimension, so a pinned auto-GSU solution
  runs a different K split at different M. Measured on llama3-8b-kv: three such solutions flip
  their bits exactly where the resolved GSU flips, and USO does NOT exclude them.
- **H4 VERIFIED.** M=1 and M=3 always take the handwritten wvSplitK path, its own class, and it is
  the only remaining break once USO is on.

### Policy
- **Prototype:** uniform summation order + a filter admitting only generated Tensile kernels with
  GlobalSplitU pinned to 1, LocalSplitU 1, no StreamK. Macro-tile and DepthU unconstrained.
  Because the invariant class is large, it is a FILTER, not a per-(N,K) table.
- **Verified end to end:** bit-identical at every M from 1 to 8192 on all 14 shapes and every row
  tested — 70/70 row series, against 14/70 for the shipped default.
- Applies through the shipped hipblaslt-bench with no client patch.
- The alternative "pin one solution per (N,K)" was measured and REJECTED: geomean 1.50x vs 1.19x,
  and worse exactly where it matters (2.88x vs 1.61x at M=1).

### Performance (754 ABBA cells total, all against a measured per-M noise floor)
- policy/default geomean: **1.00-1.06x at M>=512, ~1.2x at M=16-128, ~1.6x at M=1-3** (worst 2.9x).
- The M=16-128 cost is **measured directly** to be the uniform-summation-order mode, i.e. the
  StaggerU clamp (210-cell A/B with the kernel held fixed per M and only the mode toggled;
  reproduces the main A/B's same-pick cells cell for cell). So pt-su0-retune's work recovers it.
- The M=1-3 cost is entirely the wvSplitK exclusion, and is the one genuine open problem.
- M in {3, 100, 128} are inside the noise floor and are reported as "no conclusion", not numbers.

### Deliverables (all committed and pushed to pt/batch-invariance)
- notes/batch-invariance.md (11 sections, every code claim cited to path:line).
- bench/gfx1201/: invariance_harness.cpp + build_invariance_harness.sh, invariance_sweep.sh,
  make_h1h4_plan.py, analyze_invariance.py, policy_ab.sh, arm_ab.sh, analyze_ab.py,
  policy_table.sh, h3_autogsu_probe.sh, report_policy.py, run_remaining.sh,
  uso_on_policy_kernel_ab.sh, policy_hipblaslt_bench.sh.
- tools/sig_parse.py; compact result CSVs under bench/gfx1201/results/ (all < 1 MB).
- finalize-history.sh batch-invariance: `pt/batch-invariance tip=c83ca23b996
  contains_old_base=no host_hits_in_history=0`; branch is based on current
  origin/polymorphic-tensile, 27 commits, 0 unpushed.

## Next
- For whoever picks this up: give wvSplitK a batch-invariant sibling (the only way to make M=1
  cheap); re-run the signature study on bf16/fp8 and on gfx942/gfx950, where MatrixInstruction,
  LocalSplitU and StreamK all actually vary; and note that auto-GSU is 52.6% of the gfx1201
  library overall, so the exclusion bites far harder outside this f16 TN slice.

## Blockers
- none

## Last-updated
2026-12-15

Summary:
- Phase: DONE. H1-H4 all resolved and measured; policy prototype verified bit-identical M=1..8192.
- Key correction: StaggerU does NOT break batch invariance; kernel selection and auto-GSU do.
- Policy = uniform summation order + a GSU==1, generated-kernel-only filter. No per-shape table needed.
- Cost: free above M=512, ~1.2x at M=16-128 (all StaggerU, so pt-su0-retune recovers it), ~1.6x at M=1.
- finalize-history.sh clean (no old base, no host names); 27 commits, 0 unpushed.
