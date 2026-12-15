# STATUS — staggeru (research session)

## Phase
DONE

## Orchestrator steering
- ORCHESTRATOR.md acknowledged and actioned (unchanged since; no new steering this checkpoint).
- **History rewrite: done.** Rebased onto the scrubbed copy per its instructions, then forward onto
  the current origin/polymorphic-tensile. Content preserved exactly: tree byte-identical across the
  first rebase; after the second the only delta in polymorphic-tensile/ is the base's own two files.
- Finalization check (orchestration/finalize-history.sh staggeru), exit 0:
  `pt/staggeru contains_old_base=no host_hits_in_history=0`; branch is on the current base tip.
- My own commits never contained host names — the scrub was of the shared base history.

## Done
- All six spec questions answered in polymorphic-tensile/notes/staggeru.md (1274 lines), every
  claim tagged [V] verified / [M] measured / [H] hypothesis, with path:line citations.
- Q1-Q3: StaggerU is a TensileLite _INTERNAL_ARG — runtime-packed, zero effect on generated
  assembly (proved three ways, incl. a byte-identical CPU generation A/B). Premise correction:
  StaggerU IS run-to-run deterministic; it breaks row/column uniformity and shape stability.
- Q4 statistics, four tools, cross-checked against each other and against grep:
  * staggeru_stats.py — all 18 arch dirs, 720k solutions; RDNA ~100% staggered at the fork DEFAULT.
  * staggeru_effective.py — 26.2% gfx1201 / 25.4% gfx1200 shipped size entries already
    stagger-INERT after the device clamp (Class 0): SU=0 is a provable no-op there.
  * staggeru_classify.py — offline port of origami::select_staggerU; Class 1 (model wants no
    stagger) = 30.6% / 25.7%. Class 0 + Class 1 = 48.8% / 44.6% excluded with zero measurement.
  * staggeru_kernel_identity.py — same shipped code object registered with StaggerU 0 and 32.
- Where origami does want a stagger it agrees with the shipped (SU, mapping, shift) triple on only
  1.2% / 0.5% of entries. The systematic part is ONE constant — shipped StaggerUStride 256B (HBM
  channel width) vs origami's 128B L2 line — making the stride shift differ by exactly one on
  91-98% of entries; shown to be an arithmetic identity, not a measurement.
- NEW this checkpoint: sensitivity sweep of the two hand-supplied hardware inputs (section 4.6.1).
  L2 capacity (4/8/16 MiB) changes NOTHING at all — origami's capacity branch never fires on RDNA4.
  CU count (32/64/96) moves Class 1 by 0.03%; Class 0+1 stays 48.80/48.79/48.79%. Only the Class 3
  mapping split is CU-sensitive (71.8/69.2/69.0%), which changes how the benchmark set is sliced
  (548 vs 550 shapes), not its size or the exclusion claim. Also verified skGrid=0 is a property of
  the corpus (every shipped gfx1200/1201 solution is StreamK 0), not an assumption.
- Refuted my own section 5.3 hypothesis: the L2-capacity check never fires on RDNA4 (0 of 840k
  entries); what decides origami's answer is numMT_K > 64. Corrected in place.
- Q6 benchmark set GENERATED, not estimated: 550 gfx1201 shapes, one per populated stratum,
  Class 2/3 only, committed at polymorphic-tensile/data/benchset_gfx1201.csv.
- Experiment requests E0-E4 written, with null controls and a long-K boundary test for the one
  assumption the Class 1 exclusion rests on.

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
2026-12-15T11:50:29-08:00

Summary:
- Phase: DONE — six questions answered, four tools + 1274-line note + benchmark set, pushed
- History rewrite done: contains_old_base=no host_hits_in_history=0, on the current base tip
- 48.8% of gfx1201 shipped entries need no measurement (Class 0 inert + Class 1 model-refused)
- That headline is robust: L2 input changes nothing, CU count moves it by 0.03% (section 4.6.1)
- Shipped RDNA stride 256B disagrees with origami's 128B by an arithmetic identity on 91-98%
