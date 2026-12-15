# STATUS — staggeru (research session)

## Phase
DONE

## Done
- All six spec questions answered in polymorphic-tensile/notes/staggeru.md (1082 lines) with
  path:line citations, every claim tagged [V] verified / [M] measured / [H] hypothesis.
- Q1 semantics: full StaggerU path — parameters and derivation, host calculateAutoStaggerU +
  internalArg0 bit packing, device declareStaggerParms / calculateStagger / removeStaggerAB, and
  every case where codegen gates stagger off.
- Q2 numerics: StaggerU IS run-to-run deterministic. It breaks row/column uniformity within a run
  and makes results depend on problem shape and on the selected solution. The real run-to-run
  non-determinism is atomic GSU accumulation and the Stream-K dynamic queue. Corrects the spec's
  premise; experiment E1 is designed to settle it on hardware.
- Q3 how to disable: five levers documented. Kernels do not change — proved three ways, including
  a real CPU generation A/B (byte-identical .s, same md5, same kernel-name hash; Appendix A).
- Q4 statistics: tools/staggeru_stats.py over all 18 shipped arch dirs (720k solutions). RDNA is
  ~100% staggered at the TensileLite fork DEFAULT SU32/SUS256 — never tuned on StaggerU.
  PLUS tools/staggeru_effective.py: 26.2% of gfx1201 and 25.4% of gfx1200 shipped size entries are
  already stagger-INERT after the device clamp, so SU=0 is a provable no-op for them (Class 0).
  Where stagger IS active, declared SU32 is realised as 32 for under a fifth of entries.
- Q5 performance theory: channel/L2/MALL camping, origami::select_staggerU documented as the
  existing analytical model, measured RDNA3 evidence from the upstream campaign archives.
- Q6 plan: 4-class analytical classifier (Class 0 now measured, not estimated), compensating
  parameters from the parameter graph, ~600-750 GEMMs/arch vs ~3000 + 184 tuning campaigns in
  PR 17802, acceptance test following PROFILING.md.
- PR ROCm/rocm-libraries#17802 summarized and adapted to RDNA.
- Experiment requests E0-E4, now stratified by effective stagger with Class-0 null controls.
- Closed: no RDNA solution has a handwritten-custom-kernel stagger the host cannot clamp.
- Corrected one real error from the first draft (origami gfx1201 MALL) — recorded in Appendix C.
- Found and fixed two parser bugs that each silently distorted the corpus counts (positional vs
  SolutionIndex; SFCWGM two-element lists counted as size entries). The two independently written
  parsers now agree exactly on every arch; both pitfalls documented in Appendix B.
- Committed and pushed to origin/pt/staggeru.

## Next
- Bench session, in order: E1 (is the premise true?), E2 (free whole-library A/B via
  TENSILE_DISABLE_STAGGERU, stratified by effective stagger), E3 (with Class-0 null controls),
  E4 (fairpair A/B on one converted gfx1201 logic file).
- Follow-up research: split the active entries into Class 1/2/3 by reimplementing origami's
  L2-capacity check offline; that turns the benchmark count into a derived number.
- Worth raising with the stakeholder: section 9 item 3 — three independent lines now point at
  StaggerUStride (256B is an HBM constant) as the cheaper performance lever than removal.

## Blockers
- None.

## Last-updated
2026-12-15T11:27:44-08:00

Summary:
- Phase: DONE — all six questions answered, three tools + 1070-line note committed and pushed
- StaggerU is a runtime internal arg: SU=0 conversion changes ZERO assembly (proved by generation)
- 26.2% of gfx1201 / 25.4% of gfx1200 shipped size entries are already stagger-inert (Class 0)
- Premise correction: StaggerU IS run-to-run deterministic; it breaks row uniformity + shape stability
- Next: bench session runs E1 (premise check) then E2 (free whole-library A/B via env var)
