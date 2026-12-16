# feature-enable session status

Phase: DONE

## Done
Phase 1 (CPU-only) complete. No GPU was used, local or remote. No ORCHESTRATOR.md appeared.

Deliverables, all committed and pushed to `pt/feature-enable`:
- `notes/feature-enable.md` — the reusable feature-enablement procedure (6 steps), the forced
  closure of the Stream-K edit on an incumbent with file:line, CPU codegen validity results,
  whole-library stratification, the two-ended delta model, the guarded-check design, case (a)
  expressed in the same procedure (citing pt/graph-delta, not duplicating it), limitations,
  and the phase-2 plan.
- `tools/feature_enable.py` — `closure` / `codegen` / `predict` / `checks`.
- `data/feature_enable_streamk_{gfx942,gfx950}.csv` — per-regime prediction tables.
- `data/feature_enable_codegen_{gfx942,gfx950}.csv` — CPU codegen A/B on 34 shipped incumbents.
- `data/feature_enable_checks_{gfx942,gfx950}.csv` — 45 and 30 guarded-check cells incl. controls.
- Indexed in `notes/README.md` and `data/README.md`.

Results worth naming:
- Forced closure: the edit changes 8/9/10 derived parameters and leaves the tuned geometry
  (MacroTile, DepthU, ThreadTile, LDS layout, prefetch, GRVW) untouched. `_PersistentLoop` is
  cached in the shipped solution and must be invalidated first (ExecutionPolicy.py:61-62).
- Codegen: LDS unchanged on all 27 generated pairs; VGPR never rises on gfx942; WorkQueueStealing
  costs exactly +44 instructions on all 26 kernels. Two validity limits found by running the
  generator (complex x MIArchVgpr, Solution.py:4359-4362; grouped GEMM x persistent, :3349) and
  two silent failure modes that `Valid: True` does not catch (edit silently dropped; empty
  assembly after SGPR overflow). The tool now detects both.
- Stratification: 80.54% of the gfx942 main profile is provably inert (the shipped host keeps the
  data-parallel decomposition). 197 826 entries (0.56%) survive as candidates; 239 765 (0.62%)
  across all gfx942 device profiles.
- The result that changed the answer: 89% of gfx942 incumbents ship GlobalSplitU=-1, so the host
  already k-splits (calculateAutoGSU, ContractionSolution.cpp:1732-1806). Transcribing it moved
  5.64 M entries out of "Stream-K wins big" into "the incumbent already does this", with a
  predicted loss of +5.36% and zero candidates. Candidates fell 6 320 620 -> 239 765 (26x).
- gfx950 is already 94.85% Stream-K by size entry; the procedure has essentially nothing to do
  there (49 candidates).

Honest summary: the procedure reliably finds *where not to measure* (99.4% of gfx942 retired by
arithmetic) and gives only a bound, not a point prediction, where a measurement is warranted —
the same split `notes/graph-edit-procedure.md` found for the StaggerU edit.

## Next
Phase 2 (remote MI300X/MI355X guarded checks) — plan in `notes/feature-enable.md` §9. Not started
in this session beyond a prerequisite check: all four remote pools answer BatchMode ssh and the
MI300X bare node reports 8 gfx942 agents of 304 CU each (unpartitioned SPX), which is the CU count
the predictions used and should satisfy the Stream-K device guard. Phase 2 needs a scoped
hipBLASLt device-library build containing the edited variants, which is a multi-hour job on a
shared node and was deliberately left out of this session.

## Blockers
(none)

## Last-updated
2026-12-16T00:05:00-08:00

Summary:
- Phase 1 DONE, CPU-only, committed and pushed; finalize-history.sh: contains_old_base=no, host_hits_in_history=0.
- 80.5% of the gfx942 library is provably inert under the Stream-K edit; 0.56% are candidates; check set is 45 cells.
- Key finding: auto-GSU (GlobalSplitU=-1, 89% of incumbents) already takes the k-split win, so Stream-K is predicted to LOSE (+5.36%) in the regime it was expected to win.
- Codegen confirms the edit keeps the tuned geometry and LDS, and found two silent failure modes that `Valid: True` misses.
- Phase 2 NOT started (needs a device-library build on a remote node); plan and prerequisite check are in notes/feature-enable.md §9.
