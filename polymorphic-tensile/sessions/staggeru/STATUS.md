# STATUS — staggeru (research session)

## Phase
DONE

## Done
- All six spec questions answered in polymorphic-tensile/notes/staggeru.md with path:line citations,
  with every claim tagged [V] verified / [M] measured / [H] hypothesis.
- Q1 semantics: full StaggerU path mapped — ValidParameters/GlobalParameters, Solution.py derivation,
  host calculateAutoStaggerU + internalArg0 packing, device declareStaggerParms/calculateStagger/
  removeStaggerAB, and every case where codegen gates stagger off.
- Q2 numerics: StaggerU IS run-to-run deterministic. It breaks row/column uniformity within a run and
  makes results depend on problem shape and on the selected solution. The real run-to-run
  non-determinism is atomic GSU accumulation and the Stream-K dynamic queue. This corrects the spec's
  premise; experiment E1 is designed to settle it on hardware.
- Q3 how to disable: five levers documented (logic edit, uniform-summation-order API,
  TENSILE_DISABLE_STAGGERU, TENSILE_FIXED_STAGGERU*, tuning fork params). Kernels do not change.
- Q4 statistics: tools/staggeru_stats.py surveyed all 18 shipped arch dirs (720k solutions).
  RDNA is ~100% staggered at a single value (SU32/SUS256 = the TensileLite fork default);
  gfx1250 is already ~0%; gfx950 11%; gfx942 50%.
- Q5 performance theory: channel/L2/MALL camping, with origami::select_staggerU documented as the
  existing analytical model, plus measured RDNA3 evidence from the upstream campaign archives
  (StaggerU near-neutral, WGM is the lever, 64B stride beat 256B on GDDR6).
- Q6 plan: 4-class analytical classifier, compensating parameters from the parameter graph
  (WGM is also an internal arg, so a WGM retune is also free), minimal benchmark set (~750 GEMMs/arch
  vs ~3000 + 184 tuning campaigns in PR 17802), acceptance test following PROFILING.md.
- PR ROCm/rocm-libraries#17802 summarized and adapted to RDNA (what carries over, what differs).
- CPU asm A/B actually run (Appendix A): the same gfx1201 solution generated with StaggerU 32 and 0
  is BYTE-IDENTICAL (same md5, same kernel-name hash, 0 diff lines), baseline self-check passes, and
  the StaggerU=0 kernel still contains all 53 stagger sites.
- Experiment requests E0-E4 written for the baseline/bench session.
- Committed and pushed to origin/pt/staggeru.

## Next
- For the bench session: run E1 (is the premise true?) before anything else, then E2 (free
  TENSILE_DISABLE_STAGGERU preview of the whole library), then E3, then E4.
- For a follow-up research session: compute the Class-0 fraction (size entries whose effective
  stagger is already clamped to 0/1 by ceil(K/DepthU)) — the single number that sizes the work.

## Blockers
- None.

## Last-updated
2026-12-15T11:08:46-08:00

Summary:
- Phase: DONE — all six questions answered, tools + note committed and pushed
- StaggerU is a runtime internal arg: SU=0 conversion changes ZERO assembly (proved by generation)
- RDNA libs are ~100% staggered at the fork DEFAULT SU32/SUS256, i.e. never tuned on StaggerU
- Premise correction: StaggerU IS run-to-run deterministic; it breaks row uniformity + shape stability
- Next: bench session runs E1 (premise check) then E2 (free whole-library A/B via env var)
