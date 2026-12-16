# batch-invariance

Phase: WRITEUP

## Done
- All four hypotheses resolved; ledger in notes/batch-invariance.md section 11.
  H1 VERIFIED, and the spec's stagger clause corrected: StaggerU does NOT break batch invariance
  (all five StaggerUMapping values feed the stagger a function of the element's OWN tile
  coordinate; KernelWriterAssembly.py:8525-8561).
  H2 VERIFIED; the signature is written down and macro-tile and DepthU are not in it.
  H3 VERIFIED for GSU: auto-GSU (GlobalSplitU=-1) measured breaking invariance on llama3-8b-kv,
  and uniform summation order does not exclude it. Vacuous for StreamK/LocalSplitU, which gfx1201
  f16 does not ship at all.
  H4 VERIFIED; wvSplitK is the only remaining break once uniform summation order is on.
- Policy prototype measured and verified end to end: bit-identical at every M from 1 to 8192 on
  all 14 shapes, 70/70 row series (shipped default: 14/70).
- Perf: complete 420-cell ABBA grid, plus a 210-cell mode-isolation A/B, a 60-cell pinned-solution
  variant and 64 noise cells. policy/default geomean 1.00-1.06x at M>=512, ~1.2x at M=16-128
  (measured directly to be entirely the StaggerU clamp), ~1.6x at M=1-3 (entirely the wvSplitK
  exclusion, worst case 2.9x).
- The pin-one-solution-per-(N,K) alternative measured and rejected: geomean 1.50x vs 1.19x.
- The policy applies through the shipped hipblaslt-bench with no client patch.
- Deliverables committed: notes/batch-invariance.md; bench/gfx1201/{invariance_harness.cpp,
  build_invariance_harness.sh, invariance_sweep.sh, make_h1h4_plan.py, analyze_invariance.py,
  policy_ab.sh, arm_ab.sh, analyze_ab.py, policy_table.sh, h3_autogsu_probe.sh, report_policy.py,
  run_remaining.sh, uso_on_policy_kernel_ab.sh, policy_hipblaslt_bench.sh}; tools/sig_parse.py;
  compact CSVs under bench/gfx1201/results/.

## Next
- Final read-through, then finalize-history.sh batch-invariance, then Phase: DONE.

## Blockers
- none

## Last-updated
2026-12-15

Summary:
- Phase: WRITEUP. All four hypotheses resolved; policy measured and verified end to end.
- Key correction: StaggerU does NOT break batch invariance; kernel selection and auto-GSU do.
- Policy = uniform summation order + a GSU==1, generated-kernel-only filter. No per-shape table needed.
- Cost: free above M=512, ~1.2x at M=16-128 (all StaggerU, so pt-su0-retune recovers it), ~1.6x at M=1.
- All work committed and pushed to pt/batch-invariance.
