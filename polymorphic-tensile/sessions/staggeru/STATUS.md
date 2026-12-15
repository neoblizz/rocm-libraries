# STATUS — staggeru (research session)

## Phase
RESEARCH

## Done
- Full StaggerU code path mapped (codegen, solution validation, host runtime, naming, origami).
- Key verified fact: StaggerU/StaggerUStride/StaggerUMapping are TensileLite _INTERNAL_ARGS -> packed
  runtime args; they do NOT change the generated assembly. Confirmed empirically on the shipped
  corpus (gfx1201 ships the same KernelNameMin with StaggerU 0 and 32).
- Corpus survey complete over all 18 arch dirs (tools/staggeru_stats.py, ~/pt-data/staggeru/).
  RDNA is ~100% staggered with a single default value (SU32/SUS256); gfx1250 is already ~0%.
- PR 17802 read and summarized; upstream RDNA campaign archives read.
- notes/staggeru.md drafted with all six spec questions answered.

## Next
- Finish CPU asm A/B demonstration, insert into the note, commit and push.

## Blockers
- None.

## Last-updated
2026-12-15T11:06:24-08:00

Summary:
- Phase: RESEARCH, note drafted, stats done
- StaggerU is a runtime internal arg: SU=0 conversion changes zero assembly, no regeneration needed
- RDNA libs are ~100% staggered at the fork DEFAULT (SU32/SUS256), i.e. never tuned on StaggerU
- Premise correction: StaggerU IS run-to-run deterministic; it breaks row uniformity + shape stability
- No blockers
