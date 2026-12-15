# STATUS — staggeru (research session)

## Phase
RESEARCH

## Done
- Read repo + project guidance (AGENTS.md, polymorphic-tensile/{README,AGENTS,CLAUDE}.md, notes/).
- Mapped the full StaggerU code path: TensileLite codegen (KernelWriter/KernelWriterAssembly),
  solution validation (SolutionStructs/Solution.py), host runtime (ContractionSolution.cpp),
  naming (SolutionStructs/Naming.py), origami::select_staggerU.
- Key verified fact: StaggerU/StaggerUStride/StaggerUMapping are _INTERNAL_ARGS -> runtime-packed,
  do NOT change generated assembly.
- tools/staggeru_stats.py written and validated against grep on gfx1201; full survey running.
- Read upstream PR 17802 (gfx950 Equality SU0 conversion + retune).

## Next
- Finish the corpus survey, write notes/staggeru.md (all six questions), experiment requests.

## Blockers
- None.

## Last-updated
2026-12-15T10:52:53-08:00

Summary:
- Phase: RESEARCH, code path fully mapped
- StaggerU is a runtime internal arg: SU=0 conversion changes no assembly (big simplification)
- origami::select_staggerU already is an analytical StaggerU model; basis for the re-tune plan
- Stats tool done; corpus survey in progress; note drafting next
- No blockers
