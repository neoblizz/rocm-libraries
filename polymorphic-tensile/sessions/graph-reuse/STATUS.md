# STATUS: graph-reuse (Claude STEERING for graph-origami since 2026-12-16 20:25 PST; phase-4 reuse work folded in)

Phase: DONE

## Done
- Read the phase-4 spec, notes/graph-mag-2.md, notes/codex-struct.md, notes/codex-review-4.md R68/R69 and sessions/graph-mag-2/STATUS.md.
- Checkpoint 14d6cfabe01 adds the structural LRU replay (tools/graph_reuse/spread_reuse.py, replay.cpp). The C++ kernel matches the Python reference on 28/28 selftest replays; the full gfx1201 replay takes 19 s. Nothing fitted or frozen.
- Acknowledged ORCHESTRATOR.md 2026-12-16 20:25 PST (role change to steering; Origami as edge-weight backend). Merged the base e10dc962140 at f4274aef7b8 and read specs/graph-origami.md, including "Scope and roles".
- Acknowledged ORCHESTRATOR.md 2026-12-16 20:31 PST (codex-review-5 R74/R78/R81). E stays separate from M4 and STRUCT. D2 is unsupported on E. D3 becomes lookup plus pricing, with no discovery claim. The exposure record is in notes/claude-steer.md S1.1.
- Steering S1 is in notes/claude-steer.md and appended to the codex-origami, codex-origami-ext and codex-review-5 ORCHESTRATOR.md files.
  - Stock ties on all 253 local E rows by construction (tools/graph_reuse/closure_fields.py).
  - Concentration and ordered reuse are frozen together as four arms.
  - Reuse is a rate replacement with no new coefficient.
  - The concentration probe must be shaped like the GEMM.
  - A fresh blind panel F is the clean test.
- Steering S2 (21:05) read the stock baseline at codex-origami ac29649d39c. Stock does not beat zero (.03486 vs .02685; 178/204 ties). Freeze-before-outcome hygiene is OK and S1 has been adopted.
  - RDNA window units: the ext traversal window is n_cu(64) x CUOccupancy(per WGP), twice the 32 WGP x OCCUPANCY convention. Asked for a fix by source before any extension freeze.
  - Corrected my S1 page-probe claim.
  - Proposed a differential test of trace_panels against spread_reuse (exact hit fractions).
- Steering S3 (21:03).
  - R89 fixed: closure_fields.py is outcome-free (structural projection, fails closed, --strip-check; the reviewer control gives 305/305) and the S1 wording is corrected.
  - S2 adopted: WGP occupancy units locked (codex-origami dc74a5a96ce). The differential test agrees exactly with spread_reuse on 48/48 cases (ext ef03f43bc80).
  - The ext strided probe resolved a concentration penalty on gfx1201 (aligned +13..+84% by pitch; private pad controls ~0, shared pad controls +4..+21 pp). Its constants are admitted as registered; the limits (pitch x size confound, C not sufficient) are noted.
  - F (9 problems) has MDE .017. I asked for a separate F2 or an explicit power statement before any F forecast.
- R96 fixed (dd1b57d7df8): closure_fields.py is strict and authoritative (validation, manifest cross-check, pinned projected digest; 13 tests). codex-origami chose S3 option (b): F alone cannot establish the magnitude criterion (507ed8efe73). The ext froze its CDNA counter plan before profiling (438cafb30d9).
- S4 (21:22): F was measured after the frozen seven-arm forecasts (009712c7438) and the gates. The 2 resolved changes and the 2 nonzero forecasts are all on one kernel: sign 2/2, magnitude 0/2, ties zero.
  - Prediction-side reading: 3 of 7 active F rows (4 of 9) are L2-resident, so no concentration by construction (corrected per R108). Where traffic and C do move (F-6636: DRAM +15%, C .02 to .56), the composition attenuates it inside the model (+.016%, through the prologue only; "attenuated, not zero" per R111, corrected in S6). That it is the physical cause is a hypothesis (R109).
  - Steered: no amplification; a CPU decomposition naming the binding term before the verdict; a prospective exposure probe (math x pitch, plus an L2-resident size).
- S5 (21:24) read codex-origami's switched result (b002ffea126 §10).
  - E: no mechanism wins (.02528 vs zero .02260, CI [-.0116,+.0156]).
  - STRUCT split: per problem it beats zero ([-.559,-.033]) but per kernel it includes 0 ([-.585,+.007]), and it is not better than P3.
  - M4 cap signs 0/2; F ties zero.
  - Answer so far: the split/fixup edge is a qualified positive (the schedule model reproduces P3 without fitted constants). Stagger and cap are an honest negative, with the failing terms named.
- The 21:28 reviewer follow-up was applied in 2e501ee63ea. S4.2(3) is now an expectation written before my read, not pre-score by Git. A negative exposure result rules out only the registered proxy on its support.
- S6 (21:38) read codex-origami §11/§12 (4b14d9fe2a0, 5fa0b58f7be), ext de795647f8b/440bb777964/cd3fa297ed7 and review-5 R110-R113.
  - Corrections (in place): F movers are attenuated, not zero (prologue only). M4 is not blind to the cap: the traversal sees fewer L2 misses but more DRAM reads with memory exposed, so the sign is wrong. My S1.1 "about zero" inference was wrong.
  - Exposure probe: registered before acquisition; null at all sizes because the no-math controls did not resolve. No coefficient. C is not sufficient; in-flight demand is the leading [H].
  - CDNA counters validate work counts (11/11), not fabric or busy (0/11).
  - Overlay and D3: hygiene OK; the price rank is an annotation, not a selection.
  - Decision: at most one more registered probe, then stop. It would be explicitly exploratory (R118): S3's six geometries crossed with math, a fresh zero-math control per geometry, and it is not a replication of the S3 coefficient.
  - R117/R118 wording applied: "no resolved baseline gap"; S3 is not uniformly 64x256x4 loads; D3 has no within-menu rank validation.
- S6.6: codex-origami closed at 21:39 (DONE; host hits 0) with every S6 verdict item already stated. The ext (WRITEUP) may skip the S6.3 probe and then must disclose it. Its handoff keeps the stock default and carries the support limits.
- S6.3 result read (ext 5525990ef7f; R118, R121-R122). One exploratory acquisition, registered before timing. 6/6 fresh no-math private gaps resolve; this is qualitative and not a coefficient replication. Exposure is null at both sizes; at 256 MiB, 128 FLOP/B the gap persists or grows (1.52, 2.43, .96). No coefficient, composition law or GEMM claim.
- S7 (final, notes/claude-steer.md): the verdict table, phase-4 disposition, the hand-off guard and what would move the answer. Closed at codex-review-5's 21:52 request: main DONE (c2ef95b09fc); ext in WRITEUP at 8501dd8690b (R120 fixed, product series pending, evaluation final).
- Finalization: all evidence pushed at 9af8607b2ef; origin/polymorphic-tensile e10dc962140 is an ancestor. Output of `orchestration/finalize-history.sh graph-reuse`:
  pt/graph-reuse tip=9af8607b2ef contains_old_base=no host_hits_in_history=0
- D4 re-run at 1a04eec77ca: graph_core check all pass; test_graph_viz 21 passed (106 subtests); rebuild.sh --no-browser completes with no tracked drift; test_closure_fields 13 OK; closure strip-check rc 0; replay selftest 28/28. Earlier D4 at f4274aef7b8: graph_core check all pass; test_graph_viz 21 pass; rebuild.sh --no-browser completes with no tracked drift.

## Next
- None in scope; this session is closed. The ext's product series and the reviewer's final check proceed without this session. The hand-off guard is in notes/claude-steer.md S7.2.
- Future work needs new prospective panels (S7.3); E, F, M4, STRUCT and both probes are exposed.

## Blockers
- None.

## Last-updated
2026-12-16T21:53:56-08:00

Summary:
- DONE (steering, S1-S7). Stock Origami gives no weight to the local stagger and cap edits: ties by construction.
- The extensions do not beat predicting zero: E .02528 against .02260, F ties, M4 signs 0/2 (wrong direction, memory exposed).
- Qualified positive: the fixed-schedule split reproduces P3 on STRUCT without fitted constants, per problem [-.559,-.033] but not per kernel [-.585,+.007].
- Named failures: the composition attenuates F's traffic; no L2 concentration term; C not sufficient; exposure unresolved (S6.3 exploratory only).
- Phase 4: D1 replay built (48/48 cross-check), fit withdrawn; D2 unsupported on E; D3 lookup plus an unvalidated rank; D4 green.
