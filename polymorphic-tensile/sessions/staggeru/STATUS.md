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
- All six spec questions answered in polymorphic-tensile/notes/staggeru.md (1357 lines), every
  claim tagged [V] verified / [M] measured / [H] hypothesis, with path:line citations.
- Q1-Q3: StaggerU is a TensileLite _INTERNAL_ARG — runtime-packed, zero effect on generated
  assembly (proved three ways, incl. a byte-identical CPU generation A/B). Premise correction:
  StaggerU IS run-to-run deterministic; it breaks row/column uniformity and shape stability.
- Q4 statistics cover ALL RDNA archs for every analysis (the done criterion's "ideally all RDNA
  archs", in full). Five tools, now reconciled against each other by an executable check:
  * staggeru_stats.py — all 18 arch dirs, 720k solutions; RDNA ~100% staggered at the fork DEFAULT.
  * staggeru_effective.py — Class 0 (stagger-inert after the device clamp): 23-39% per RDNA arch.
  * staggeru_classify.py — offline port of origami::select_staggerU; Class 0 + Class 1 excluded
    analytically = 30.0% to 48.8%, no RDNA arch below 30%.
  * staggeru_kernel_identity.py — same shipped code object registered with StaggerU 0 and 32.
  * staggeru_selfcheck.py (NEW) — asserts the cross-tool invariants; exit 0 on all 12 RDNA archs.
- Section 4.6.1 (sensitivity): the L2 input changes NOTHING (origami's capacity branch never fires
  on RDNA4); CU count moves Class 1 by 0.03%. Only the Class 3 mapping split is CU-sensitive.
- Section 4.6.2 (all RDNA): Class 1 is 23-31% on gfx1170/1171/1200/1201 but only 2.6-5.2% on the
  older parts — driven everywhere by numMT_K > 64. The saving is largest where the libraries are.
- Where origami does want a stagger it agrees with the shipped (SU, mapping, shift) triple on only
  1.2% (gfx1201) / 0.5% (gfx1200) of entries. The systematic part is ONE constant — shipped
  StaggerUStride 256B (HBM channel width) vs origami's 128B L2 line — an arithmetic identity on
  91-98% of entries.
- Q6 benchmark set GENERATED: 550 gfx1201 shapes, one per populated stratum, Class 2/3 only,
  committed at polymorphic-tensile/data/benchset_gfx1201.csv.
- Experiment requests E0-E4 written, with null controls and a long-K boundary test for the one
  assumption the Class 1 exclusion rests on.

## Caveats recorded in the note
- gfx1151: 14% of its active entries carry WorkGroupMapping 0, which origami rejects as unsupported
  input. Reported separately as "not evaluable", not counted as Class 1; its percentages are over
  the evaluated subset. Every other RDNA arch evaluates completely.
- Four parser/accounting issues found and fixed, all of the same shape (partial data that still
  yields a plausible number): positional vs SolutionIndex; SFCWGM lists counted as size rows; older
  logic files carrying only a unified DataType:; and a 4-entry definitional gap on gfx1150 between
  the two parsers' notions of "entries on a staggered solution". All documented in Appendix B and
  now guarded by staggeru_selfcheck.py.

## Final verification (this checkpoint)
Re-ran end-to-end; nothing outstanding:
- all five tools run and are self-documenting (`--help` OK)
- `staggeru_selfcheck.py`: OK, all cross-tool invariants hold across 12 RDNA archs
- note: 1357 lines, 0 placeholders, 0 TODOs, 90 tagged claims (45 [V] / 35 [M] / 10 [H])
- the three named spec deliverables are tracked (notes/staggeru.md, tools/staggeru_stats.py,
  data/benchset_gfx1201.csv); sections 1-6 answer the six spec questions, 7 covers PR 17802,
  8 holds the five experiment requests, 9 the open questions
- no host names in any tracked session artifact; ORCHESTRATOR.md correctly untracked
- branch on the current origin/polymorphic-tensile; finalize-history.sh: contains_old_base=no,
  host_hits_in_history=0

## Next
- Bench session, in order: E1 (is the premise true?), E2 (550-shape A/B via
  TENSILE_DISABLE_STAGGERU, set already committed), E3 (camping mechanism + the long-K boundary
  that decides whether Class 1 is safely excluded), E4 (fairpair A/B on one converted logic file).
- For the stakeholder: notes/staggeru.md section 9 item 3 — four independent lines say the RDNA
  StaggerUStride (256B, an HBM constant) is mistuned, one of them a proof.

## Blockers
- None.

## Last-updated
2026-12-15T12:04:40-08:00

Summary:
- Phase: DONE — six questions answered; all RDNA archs covered; five tools; pushed
- StaggerU is a runtime internal arg: SU=0 conversion changes ZERO assembly (proved by generation)
- 30-49% of shipped entries per RDNA arch need no measurement (Class 0 inert + Class 1 model-refused)
- staggeru_selfcheck.py reconciles the tools; exit 0 on all 12 RDNA archs
- Shipped RDNA stride 256B disagrees with origami's 128B by an arithmetic identity on 91-98%
