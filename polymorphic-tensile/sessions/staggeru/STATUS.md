# STATUS — staggeru (research session)

## Phase
DONE

## Done
- All six spec questions answered in polymorphic-tensile/notes/staggeru.md (1232 lines), every
  claim tagged [V] verified / [M] measured / [H] hypothesis, with path:line citations.
- Q1-Q3 (semantics, numerics, how to disable) as previously recorded. Headline: StaggerU is a
  TensileLite _INTERNAL_ARG — runtime-packed, zero effect on generated assembly (proved three ways,
  including a byte-identical CPU generation A/B). Premise correction: StaggerU IS run-to-run
  deterministic; it breaks row uniformity and shape stability.
- Q4 statistics: four tools, all cross-checked against each other and against grep.
  * staggeru_stats.py: all 18 arch dirs, 720k solutions. RDNA ~100% staggered at the fork DEFAULT.
  * staggeru_effective.py: 26.2% of gfx1201 / 25.4% of gfx1200 shipped size entries are already
    stagger-INERT after the device clamp (Class 0) -> SU=0 is a provable no-op there.
  * staggeru_classify.py (NEW this round): offline port of origami::select_staggerU over every
    active entry. Class 1 (model says no stagger) = 30.6% gfx1201 / 25.7% gfx1200.
    Class 0 + Class 1 = 48.8% / 44.6% excluded with zero measurement.
  * staggeru_kernel_identity.py: same code object shipped with StaggerU 0 and 32.
- NEW Finding: where origami does want a stagger it agrees with the shipped (SU, mapping, shift)
  triple on only 1.2% (gfx1201) / 0.5% (gfx1200) of entries. The systematic part is ONE constant —
  shipped StaggerUStride 256B (HBM channel width) vs origami's 128B L2 line — which makes the
  stride shift differ by exactly one on 91-98% of entries. Shown to be an arithmetic identity.
- NEW: refuted my own section 5.3 hypothesis. The L2-capacity check never fires on RDNA4 (0 of
  840k entries); what decides origami's answer is numMT_K > 64, i.e. how long K is. Corrected
  in place and recorded in section 9.
- Q6 benchmark set is now GENERATED, not estimated: 550 shapes for gfx1201 (1311 for gfx1200),
  one per populated stratum, drawn only from Class 2/3, in ~/pt-data/staggeru/benchset_<arch>.csv.
- Experiment requests E0-E4 updated to use it, with null controls and the long-K boundary test.
- Committed and pushed to origin/pt/staggeru.

## Next
- Bench session, in order: E1 (is the premise true?), E2 (550-shape A/B via
  TENSILE_DISABLE_STAGGERU, set already generated), E3 (camping mechanism + the long-K boundary
  that decides whether Class 1 is safely excluded), E4 (fairpair A/B on one converted logic file).
- For the stakeholder: section 9 item 3. Four independent lines now say the RDNA StaggerUStride
  (256B, an HBM constant) is mistuned, one of them a proof. "Retune the stride" is cheaper and more
  reversible than "remove the stagger" — but only addresses performance, not determinism.

## Blockers
- None.

## Last-updated
2026-12-15T11:39:30-08:00

Summary:
- Phase: DONE — six questions answered, four tools + 1232-line note committed and pushed
- StaggerU is a runtime internal arg: SU=0 conversion changes ZERO assembly (proved by generation)
- 48.8% of gfx1201 shipped entries need no measurement at all (Class 0 inert + Class 1 model-refused)
- Benchmark set generated: 550 shapes for gfx1201, one per stratum, from Class 2/3 only
- Shipped RDNA stride 256B disagrees with origami's 128B by an arithmetic identity on 91-98% of entries
