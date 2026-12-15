# batch-invariance

Phase: BENCH

## Done
- Tooling (bench/gfx1201/): invariance_harness.cpp (pinned solution, per-row hashes, --uso,
  --list, --policy, per-call + burst timing), build/sweep/analyze scripts, arm_ab.sh (general
  two-arm ABBA), policy_table.sh, h3_autogsu_probe.sh, report_policy.py, run_remaining.sh;
  tools/sig_parse.py.
- H1 VERIFIED, stronger than stated: a pinned solution is batch-invariant across M=1..8192 even
  with the shipped StaggerU=32 live. All five StaggerUMapping values take an input that is a
  function of the element's OWN tile coordinate, never the token-tile count
  (KernelWriterAssembly.py:8525-8561); the clamp uses ceil(K/DepthU) (:8508-8517).
  The gfx1201 f16 TN slice is 591 mapping-1 and 191 mapping-0 solutions, and which pinned
  solutions change bits under USO matches the mapping exactly.
- H2 VERIFIED: with USO on, 33 experiments spanning DepthU 16..256 and macro-tiles 16x16..256x256
  give one identical row hash. Macro-tile and DepthU are NOT in the summation-order signature.
- H3 VERIFIED (measured): GSU=-1 (auto) resolves to a different K split at different M
  (calculateAutoGSU divides the CU count by the workgroup count, which includes the token dim).
  On llama3-8b-kv three pinned auto-GSU solutions flip their bits exactly where the resolved GSU
  flips (4->1, 4->1, 2->1); USO does NOT exclude them. The shipped heuristic itself picks
  auto-GSU solutions (10514/10601) at M=3/16/17 on the 70B shapes. No StreamK and no LocalSplitU
  exist on gfx1201 f16, so those exclusions are untested here.
- H4 VERIFIED: M=1 and M=3 always take the handwritten wvSplitK path, a class of its own, and it
  is the only remaining break once USO is on.
- Policy prototype verified end to end: one row hash for every M from 1 to 8192.
- Noise floor measured; per-M bands 0.7-2.6% at M in {1,16,512,1000,2048,8192}, 6-25% at
  M in {3,17,100,128} (more cells being collected).
- notes/batch-invariance.md complete except section 6 (perf), which report_policy.py generates.

## Next
- run_remaining.sh (running) finishes: policy A/B (354/420 cells), policy table over all 14
  shapes, the USO-cost-alone A/B, the pin-one-solution-per-(N,K) variant, extra noise cells.
- Fill notes section 6 from report_policy.py; final summary; finalize-history.sh.

## Blockers
- none. The GPU lock is shared with the sibling pt-su0-retune session, so sweeps proceed in short
  interleaved holds and wall-clock is lock-bound, not compute-bound.

## Last-updated
2026-12-15

Summary:
- Phase: BENCH. H1-H4 all resolved; H3 and H4 now measured, not just argued.
- Key correction: StaggerU does NOT break batch invariance; kernel selection and auto-GSU do.
- The invariant class is large (any Cijk with GSU pinned to 1), so the policy is a filter, not a table.
- Interim cost: ~1.5x at M=1-3 (avoiding wvSplitK), ~1.19x at M=16-128, ~1.00-1.05x at M>=512.
- All work committed and pushed to pt/batch-invariance.
