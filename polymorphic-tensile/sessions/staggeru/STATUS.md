# STATUS — staggeru (research session)

## Phase
DONE

## Orchestrator steering
- ORCHESTRATOR.md acknowledged and actioned; unchanged since, no new steering this checkpoint.
- **History rewrite: done.** Branch is on the current origin/polymorphic-tensile.
  finalize-history.sh staggeru: `contains_old_base=no host_hits_in_history=0` (exit 0).
- ORCHESTRATOR.md is correctly untracked (.git/info/exclude); only PROMPT.md and STATUS.md are
  tracked under sessions/staggeru/.

## Done
- All six spec questions answered in polymorphic-tensile/notes/staggeru.md (1340 lines), every
  claim tagged [V] verified / [M] measured / [H] hypothesis, with path:line citations.
- Q1-Q3: StaggerU is a TensileLite _INTERNAL_ARG — runtime-packed, zero effect on generated
  assembly (proved three ways, incl. a byte-identical CPU generation A/B). Premise correction:
  StaggerU IS run-to-run deterministic; it breaks row/column uniformity and shape stability.
- Q4 statistics now cover ALL RDNA archs for every analysis, satisfying the done criterion's
  "ideally all RDNA archs" in full. Four tools, cross-checked against each other and against grep:
  * staggeru_stats.py — all 18 arch dirs, 720k solutions; RDNA ~100% staggered at the fork DEFAULT.
  * staggeru_effective.py — Class 0 (stagger-inert after the device clamp): 23-39% per RDNA arch.
  * staggeru_classify.py — offline port of origami::select_staggerU; Class 1 (model wants no
    stagger) per arch; Class 0 + Class 1 excluded analytically = 30.0% to 48.8%, no arch below 30%.
  * staggeru_kernel_identity.py — same shipped code object registered with StaggerU 0 and 32.
- Section 4.6.1 (sensitivity): L2 capacity input changes NOTHING (origami's capacity branch never
  fires on RDNA4); CU count moves Class 1 by 0.03%. Only the Class 3 mapping split is CU-sensitive.
  That is what makes running every RDNA arch at one nominal hardware setting defensible.
- Section 4.6.2 (all RDNA): Class 1 is 23-31% on gfx1170/1171/1200/1201 but only 2.6-5.2% on the
  older parts — driven everywhere by numMT_K > 64, i.e. the newer tuned size tables reach much
  further into long-K territory. The analytical saving is largest where the libraries are largest.
- Where origami does want a stagger it agrees with the shipped (SU, mapping, shift) triple on only
  1.2% (gfx1201) / 0.5% (gfx1200) of entries. The systematic part is ONE constant — shipped
  StaggerUStride 256B (HBM channel width) vs origami's 128B L2 line — shown to be an arithmetic
  identity on 91-98% of entries.
- Q6 benchmark set GENERATED: 550 gfx1201 shapes, one per populated stratum, Class 2/3 only,
  committed at polymorphic-tensile/data/benchset_gfx1201.csv.
- Experiment requests E0-E4 written, with null controls and a long-K boundary test for the one
  assumption the Class 1 exclusion rests on.

## Caveats recorded in the note
- gfx1151: 14% of its active entries carry WorkGroupMapping 0, which origami rejects as unsupported
  input. Reported separately as "not evaluable" rather than counted as Class 1; its percentages are
  over the evaluated subset. Every other RDNA arch evaluates completely.
- Three parser pitfalls found and fixed, all of the same shape (partial data that still yields a
  plausible number): positional vs SolutionIndex; SFCWGM lists counted as size rows; and older
  logic files carrying only a unified DataType:. Documented in Appendix B; the classifier now warns
  when >0.5% of an arch is outside the model's domain.

## Next
- Bench session, in order: E1 (is the premise true?), E2 (550-shape A/B via
  TENSILE_DISABLE_STAGGERU, set already committed), E3 (camping mechanism + the long-K boundary
  that decides whether Class 1 is safely excluded), E4 (fairpair A/B on one converted logic file).
- For the stakeholder: notes/staggeru.md section 9 item 3 — four independent lines say the RDNA
  StaggerUStride (256B, an HBM constant) is mistuned, one of them a proof.

## Blockers
- None.

## Last-updated
2026-12-15T11:57:01-08:00

Summary:
- Phase: DONE — six questions answered; all RDNA archs covered for every analysis; pushed
- StaggerU is a runtime internal arg: SU=0 conversion changes ZERO assembly (proved by generation)
- 30-49% of shipped entries per RDNA arch need no measurement (Class 0 inert + Class 1 model-refused)
- Headline robust: L2 input changes nothing, CU count moves it 0.03% (4.6.1); all archs in 4.6.2
- Shipped RDNA stride 256B disagrees with origami's 128B by an arithmetic identity on 91-98%
