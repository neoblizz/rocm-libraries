# STATUS: graph-core

Phase: BUILD

## Done
- The graph is built and committed:
  - graph/graph-v2.json (80 nodes, 208 edges) and graph/schema-v2.md;
  - the edit algebra in tools/graph_core.py: forced closure, gates, live requires, the per-regime
    delta, compensation search, pattern lookup and 60 self-tests;
  - 1026 measured rows with file and row citations in graph/measurements.csv, every source byte
    pinned in graph/measurements.sources.json;
  - 10 native recovery patterns;
  - calibration in graph/constants-v2.json;
  - the held-out evaluation in graph/eval/ (LOCO, LOSO, closed menus, open-menu proposals, P3);
  - notes/graph-core.md.
- The P3 frozen forecast (880050e8a71) is scored with trusted snapshot digests enforced before scoring.
- Merged origin/polymorphic-tensile at 0b9ed7ad655 (the pt/uso-col-parity merge).

## Held-out scoreboard (orchestrator 09:52; tools/graph_core_scoreboard.py; LOCO, every usable row)
| family (LOCO) | n | rho structure | med abs log structure | rho anchored | med abs log anchored | med abs log zero | magnitude winner |
|---|---:|---:|---:|---:|---:|---:|---|
| codegen_kring | 20 | -0.318 | 0.0081 | -0.318 | 0.0081 | 0.0112 | graph |
| col_stagger_cap | 16 | 0.887 | 0.0110 | 0.887 | 0.0110 | 0.0120 | graph |
| column_mode | 135 | 0.521 | 0.0260 | 0.521 | 0.0260 | 0.0269 | graph |
| kernel_substitution | 18 | 0.615 | 0.1937 | 0.615 | 0.1932 | 0.1396 | zero |
| layout_remap | 26 | 0.678 | 0.0135 | 0.678 | 0.0135 | 0.0133 | zero |
| option_b | 12 | 0.598 | 0.2451 | 0.721 | 0.2333 | 0.3571 | graph |
| streamk+ws | 61 | 0.512 | 0.1011 | 0.549 | 0.0774 | 0.0656 | zero |
| stride_shift | 3 | -0.866 | 0.0556 | -0.866 | 0.0556 | 0.0556 | zero |
| su_removal | 602 | 0.587 | 0.0295 | 0.587 | 0.0295 | 0.0246 | zero |
| **pooled (rows)** | 893 | 0.551 | 0.0312 | 0.553 | 0.0309 | 0.0257 | zero |
| **pooled (problems, n=208)** | 893 | | 0.0315 | | 0.0304 | 0.0225 | zero |

Reading: the graph beats zero on magnitude in col_stagger_cap, column_mode, option_b and
codegen_kring. Zero wins pooled (0.0312 structure / 0.0309 anchored vs 0.0257) because of
su_removal (602 rows) and streamk+ws. In-sample, the graph beats zero pooled (0.0225 vs 0.0257) and
on su_removal (0.0217 vs 0.0246). The held-out loss is therefore a transfer failure: the
su_removal fold trains on only 61 rows after purging, and its priors over-price stagger removal
at t16 and on fp8/bf8 cells.

## Next
- Magnitude vs zero (orchestrator 09:52, top priority): evidence-gated edge regimes learned from
  training rows only (per fold, via term-level cuts), evaluated held-out as a separate arm.
  Coefficients are not refit to evaluation folds.

## Blockers
- None. No GPU is used; this session ingests other sessions' measurements read-only.

## ORCHESTRATOR.md acknowledgements
- 06:29 patterns, lookup, handoff inventory, held-out proposals: done (notes sections 7.4, 9).
- 06:33 historical baselines: legacy-labelled (notes section 7).
- 07:06–07:38 Codex and codex-review-2 passes (closure probes, endpoints, leakage, raw replays,
  compositional counterexamples, success denominators, paired regimes): done in earlier commits.
- 07:53 orchestrator (new base, held-out cases): done; the cap path is reported as a model error.
- 07:53 / 07:58 / 08:01 / 08:04 / 08:05 / 08:09 / 08:11 / 08:13 codex-review-2 and Codex items: done
  (notes section 10).
- 08:14 / 08:17 / 08:21 / 08:25 / 08:40 / 08:42 / 08:45 / 08:55 / 08:57: done (notes section 10).
- 08:59 Codex (rank gap vs price error, null_failed credit, family tag, no-prepack menu, cap
  trigger COL): done.
- 09:00 fold audit and prior transfer: labelled.
- 09:03 trusted digests: enforced in score-p3.
- 09:05 codex-review-2 and Codex (guards, derived placeholders, E1 note, evidence basis, signs):
  done.
- 09:07 / 09:09 / 09:10 / 09:11: done or stated (F/A is calibration data).
- 09:15 null_failed training: excluded.
- 09:16 atomic uniformity: fixed.
- 09:18 / 09:20 / 09:21 / 09:23 Stream-K transitions, live requires, candidate-local failures:
  fixed with self-tests.
- 09:24 retrospective retrieval and rank proximity only: done.
- 09:27 gate sidecar binding and the absent manifest: done.
- 09:28 / 09:29 zeros, floor kinds, band vacuity: done.
- 09:31 sign violations beyond the zeros: recorded as a model limit.
- 09:33 negative ws_probe fits: the claim is made conditional.
- 09:40 LOSO regime scope: recorded.
- 09:42 derived placeholders and mapping 1: fixed. Derived values are always computed, and the E1
  guard needs mapping 1.
- 09:45 priceable vs demonstrated proposals: distinguished.
- 09:46 E1g cites the complete handoff tip 423a131c1c6.
- 09:48 records grouped by concrete action, with ops on every MID.
- 09:49 command name: noted.
- 09:50 Codex: active vs controls reported, synthetic keeps named, guards three-valued, E1g rejects
  explicit fused A2A, persistent and multi-summation launches, band guard enforces SU 32, shift 2
  and mapping 1, costs ≤8 steps.
- 09:52 orchestrator: merged 0b9ed7ad655; the scoreboard is above; the magnitude work is in progress.
- 09:48 URGENT cluster rule: acknowledged. This session uses no remote hosts and no GPU.

## Last-updated
2026-12-16T10:04:34-08:00

Summary:
- Phase BUILD (checkpoint): the graph, algebra, 1026 pinned measurements, patterns and held-out eval are committed; base merged at 0b9ed7ad655.
- Held-out LOCO: rho 0.551 pooled; magnitude LOSES to zero pooled (0.0312 vs 0.0257), wins in 4 families (cap, column, option B, K-ring).
- Success is rank proximity only: all 21 strict column actions are controls; no Stream-K enable or E1/COL increment is priced within one floor.
- P3 (frozen, trusted digests enforced): anchored rho 0.641, |log| 0.101 vs zero 0.106; S/Q loses to zero.
- Next: evidence-gated edge regimes learned per fold from training rows, scored held-out against zero.
