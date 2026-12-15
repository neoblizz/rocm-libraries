# STATUS — staggeru (research session)

## Phase
DONE

## Orchestrator steering
- ORCHESTRATOR.md (appeared after the previous checkpoint) acknowledged and actioned.
- **History rewrite: done.** Rebased onto the scrubbed copy per its instructions, then forward onto
  the current origin/polymorphic-tensile so the branch sits on the base tip and carries the new
  finalize-history.sh. Content preserved exactly: the tree was byte-identical across the first
  rebase, and after the second the only delta in polymorphic-tensile/ is the base's own two files
  (finalize-history.sh, specs/_common.md). All six of my deliverables hash-identical before/after.
- Finalization check (polymorphic-tensile/orchestration/finalize-history.sh staggeru), exit 0:
  `pt/staggeru tip=a9a16ac3a42 contains_old_base=no host_hits_in_history=0`
- Verified independently: the pre-rewrite base dad589e is no longer an ancestor; e29dc900d is;
  and `git log -p origin/polymorphic-tensile..HEAD` has 0 host-name hits. For the record, my own
  commits never contained host names — the scrub was of the shared base history.

## Done
- All six spec questions answered in polymorphic-tensile/notes/staggeru.md (1234 lines), every
  claim tagged [V] verified / [M] measured / [H] hypothesis, with path:line citations.
- Q1-Q3 (semantics, numerics, how to disable). Headline: StaggerU is a TensileLite _INTERNAL_ARG —
  runtime-packed, zero effect on generated assembly (proved three ways, including a byte-identical
  CPU generation A/B). Premise correction: StaggerU IS run-to-run deterministic; what it breaks is
  row/column uniformity and shape stability.
- Q4 statistics, four tools, cross-checked against each other and against grep:
  * staggeru_stats.py — all 18 arch dirs, 720k solutions. RDNA ~100% staggered at the fork DEFAULT.
  * staggeru_effective.py — 26.2% of gfx1201 / 25.4% of gfx1200 shipped size entries are already
    stagger-INERT after the device clamp (Class 0): SU=0 is a provable no-op there.
  * staggeru_classify.py — offline port of origami::select_staggerU. Class 1 (model wants no
    stagger) = 30.6% gfx1201 / 25.7% gfx1200. Class 0 + Class 1 = 48.8% / 44.6% excluded with
    zero measurement.
  * staggeru_kernel_identity.py — the same shipped code object registered with StaggerU 0 and 32.
- Where origami does want a stagger it agrees with the shipped (SU, mapping, shift) triple on only
  1.2% (gfx1201) / 0.5% (gfx1200) of entries. The systematic part is ONE constant: shipped
  StaggerUStride 256B (HBM channel width) vs origami's 128B L2 line, which makes the stride shift
  differ by exactly one on 91-98% of entries — shown to be an arithmetic identity, not a measurement.
- Refuted my own section 5.3 hypothesis: the L2-capacity check never fires on RDNA4 (0 of 840k
  entries). What decides origami's answer is numMT_K > 64, i.e. how long K is. Corrected in place.
- Q6 benchmark set GENERATED, not estimated: 550 shapes for gfx1201, one per populated stratum,
  Class 2/3 only, committed at polymorphic-tensile/data/benchset_gfx1201.csv.
- Experiment requests E0-E4 written and updated to use it, with null controls and a long-K
  boundary test for the one assumption the Class 1 exclusion rests on.
- Committed and pushed; branch based on the current origin/polymorphic-tensile.

## Next
- Bench session, in order: E1 (is the premise true?), E2 (550-shape A/B via
  TENSILE_DISABLE_STAGGERU, set already committed), E3 (camping mechanism + the long-K boundary
  that decides whether Class 1 is safely excluded), E4 (fairpair A/B on one converted logic file).
- For the stakeholder: notes/staggeru.md section 9 item 3. Four independent lines now say the RDNA
  StaggerUStride (256B, an HBM constant) is mistuned, one of them a proof. "Retune the stride" is
  cheaper and more reversible than "remove the stagger" — but addresses performance, not determinism.

## Blockers
- None.

## Last-updated
2026-12-15T11:46:39-08:00

Summary:
- Phase: DONE — six questions answered, four tools + 1234-line note + benchmark set, pushed
- History rewrite done: tip=a9a16ac3a42 contains_old_base=no host_hits_in_history=0
- 48.8% of gfx1201 shipped entries need no measurement (Class 0 inert + Class 1 model-refused)
- Benchmark set committed: 550 gfx1201 shapes, one per stratum, Class 2/3 only
- Shipped RDNA stride 256B disagrees with origami's 128B by an arithmetic identity on 91-98%
