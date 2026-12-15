# STATUS — staggeru (research session)

## Phase
RESEARCH

## Done
- All six spec questions answered in polymorphic-tensile/notes/staggeru.md with path:line citations,
  every claim tagged [V] verified / [M] measured / [H] hypothesis.
- StaggerU/StaggerUStride/StaggerUMapping are TensileLite _INTERNAL_ARGS: runtime-packed, zero effect
  on generated assembly. Proved three ways, including a real CPU generation A/B (byte-identical .s).
- Premise correction: StaggerU IS run-to-run deterministic; it breaks row uniformity + shape stability.
- Corpus survey over all 18 shipped arch dirs; RDNA is ~100% staggered at the fork DEFAULT SU32/SUS256.
- NEW (this round) tools/staggeru_effective.py: the Class-0 question answered with real numbers.
  26.2% of gfx1201 and 25.4% of gfx1200 shipped size entries are already stagger-INERT (the device
  clamp drives StaggerU to 0/1), so SU=0 is a provable no-op there -- no benchmark, no retune.
  Where stagger IS active, declared SU32 is realised as 32 for under a fifth of entries.
  Root cause of the inert fraction: the inherited 256B stride gives shift 2-3 on RDNA tiles, while
  tuned gfx950 uses shift 0 and is inert for only 4.1%.
- Closed open question: NO RDNA solution has a handwritten-custom-kernel stagger the host cannot
  clamp (663 custom-kernel solutions exist, all on gfx1150/1151, all already StaggerU 0).
- Corrected a real error from the first draft (origami gfx1201 MALL); recorded in Appendix C.
- Fixed a parser bug in both survey tools: the shipped size tables index solutions by POSITION, not
  by the SolutionIndex field, which is a sparse global id in the logic-corpus files. This had been
  silently dropping ~15% of gfx1170/gfx1171 entries.

## Next
- Re-running the full corpus survey with the positional-indexing fix to refresh the section 4.1
  "size entries" column, then commit and push and set Phase: DONE.
- Follow-up (not this session): split the active entries into Class 1/2/3 by reimplementing
  origami's L2-capacity check offline; that turns the benchmark count into a derived number.
- Bench session: E1 (is the premise true?), then E2 (free whole-library A/B via
  TENSILE_DISABLE_STAGGERU), E3 (now with stagger-inert control shapes), E4.

## Blockers
- None.

## Last-updated
2026-12-15T11:19:05-08:00

Summary:
- Phase: RESEARCH, final survey re-run in flight; all deliverables written
- StaggerU is a runtime internal arg: SU=0 conversion changes ZERO assembly (proved by generation)
- NEW: 26.2% of gfx1201 / 25.4% of gfx1200 shipped size entries are already stagger-inert (Class 0)
- The RDNA 256B stride is too coarse: a quarter of shapes cannot use the stagger at all
- Next: refresh section 4.1 numbers from the re-run, then DONE
