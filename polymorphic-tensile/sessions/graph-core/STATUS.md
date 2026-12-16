# STATUS: graph-core

Phase: DONE

## Done
- The graph is built and committed:
  - graph/graph-v2.json (80 nodes, 208 edges) and graph/schema-v2.md;
  - the edit algebra in tools/graph_core.py: forced closure, gates, live requires, the per-regime
    delta, compensation search, pattern lookup and 62 self-tests;
  - 1026 measured rows with file and row citations in graph/measurements.csv, every source byte
    pinned in graph/measurements.sources.json;
  - 10 native recovery patterns;
  - calibration in graph/constants-v2.json;
  - the held-out evaluation in graph/eval/ (LOCO, LOSO, closed menus, open-menu proposals, P3);
  - notes/graph-core.md.
- The P3 frozen forecast (880050e8a71) is scored with trusted snapshot digests enforced before scoring.
- Merged origin/polymorphic-tensile at 0b9ed7ad655 (the pt/uso-col-parity merge).
- Unpriced triggers propagate: compensate and pattern_lookup exclude a refused keep with its
  reason and never form a ratio against an undefined trigger (codex-review-2 09:53; self-test).
- Magnitude vs zero: scoreboard per family and pooled, LOSO tables, the evidence-gated
  edge-regime arm and its selective view (notes section 7.6).
- Guards read integer fields exactly. Malformed values fail; absent ones are unknown. The band
  guard rejects persistent launches. The E1g gaps text says the host patch is on
  polymorphic-tensile (identical blobs at 423a131c1c6 and 0b9ed7ad655). 62 self-tests pass.
- The scoreboard fails closed on a missing prediction and lists every arm below zero.
  predictions.csv stores 6-decimal prices, so rho is full precision (structure 0.549).
- Selective view from the gates' own activity flag (|term dlog| > 1e-6), not a display cut. The
  rows and problems it covers are reported, and n_problems is reported per gate.
- The scoreboard refuses corrupted input. It checks a MID join to measurements, the exact schema
  and finite prices. Guards share one missing-field test.
- predictions.csv is bound by the sha256 the eval writes (graph/eval/predictions.csv.sha256).
  The scoreboard refuses any other bytes, because flags cannot be recomputed from prices.

## Held-out scoreboard (orchestrator 09:52; tools/graph_core_scoreboard.py; LOCO, every usable row)
| family (LOCO) | n | rho structure | rho anchored | rho gated structure | rho gated anchored | med abs log structure | med abs log anchored | med abs log gated structure | med abs log gated anchored | med abs log zero | graph arms below zero |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| codegen_kring | 20 | -0.318 | -0.318 | 0.318 | 0.318 | 0.0081 | 0.0081 | 0.0125 | 0.0125 | 0.0112 | structure, anchored |
| col_stagger_cap | 16 | 0.887 | 0.887 | 0.887 | 0.887 | 0.0110 | 0.0110 | 0.0110 | 0.0110 | 0.0120 | structure, anchored, gated_structure, gated_anchored |
| column_mode | 135 | 0.521 | 0.521 | 0.475 | 0.475 | 0.0260 | 0.0260 | 0.0265 | 0.0265 | 0.0269 | structure, anchored, gated_structure, gated_anchored |
| kernel_substitution | 18 | 0.615 | 0.615 | 0.212 | 0.212 | 0.1937 | 0.1932 | 0.1318 | 0.1318 | 0.1396 | gated_structure, gated_anchored |
| layout_remap | 26 | 0.678 | 0.678 | 0.324 | 0.324 | 0.0135 | 0.0135 | 0.0135 | 0.0135 | 0.0133 | none (zero wins) |
| option_b | 12 | 0.598 | 0.721 | 0.598 | 0.598 | 0.2451 | 0.2333 | 0.3254 | 0.3254 | 0.3571 | structure, anchored, gated_structure, gated_anchored |
| streamk+ws | 61 | 0.512 | 0.549 | — | — | 0.1011 | 0.0774 | 0.0656 | 0.0656 | 0.0656 | none (zero wins) |
| stride_shift | 3 | -0.866 | -0.866 | — | — | 0.0556 | 0.0556 | 0.0556 | 0.0556 | 0.0556 | none (zero wins) |
| su_removal | 602 | 0.589 | 0.589 | — | — | 0.0295 | 0.0295 | 0.0246 | 0.0246 | 0.0246 | none (zero wins) |
| **pooled (rows)** | 893 | 0.549 | 0.552 | 0.241 | 0.241 | 0.0312 | 0.0309 | 0.0258 | 0.0258 | 0.0257 | none (zero wins) |
| **pooled (problems, n=208)** | 893 | | | | | 0.0315 | 0.0304 | 0.0219 | 0.0219 | 0.0225 | gated_structure, gated_anchored |

Reading:
- The graph beats zero on magnitude in col_stagger_cap, column_mode, option_b and
  codegen_kring.
- Zero wins pooled: 0.0312 structure and 0.0309 anchored against 0.0257, because of
  su_removal (602 rows) and streamk+ws.
- In sample, the graph beats zero: 0.0225 anchored against 0.0257 pooled, and 0.0217 against
  0.0246 on su_removal.
- Identification is one cause, not shown to be the only one. In the su_removal fold, every
  remaining training row is a Stream-K row, so camping is priced with its priors: kappa_camp
  1.0, rho0 2.0 and I0 64, against 0.321, 1.414 and 8192 in sample.
- Within the family (LOSO), su_removal ties zero across token bands (0.0244 against 0.0246).
  It loses across K bands (0.0262), fill bands (0.0255) and rho bands (0.0255).
- The structural attempt is the gated arm: edge regimes learned per fold from training rows
  only, with GATE_MIN 5 rows fixed in advance and no refitting. It was designed after this
  table was seen, so it is post hoc.
  - It abstains on 757 of 893 rows.
  - It loses to zero by a hair over rows (0.025800 against 0.025656) and wins over problems
    (0.021940 against 0.022456).
  - Pooled rho falls to 0.241.
  - On the 118 non-substitution rows it prices (20 problems), the ORDINARY graph beats zero
    (0.0452 against 0.0775), and gating makes it worse (0.0536).
  - Rho-band LOSO gates price nothing by construction.
  - 95 of 440 retained gates rest on fewer than five problems.
  - It is not a fix (notes section 7.6; `graph_core_scoreboard.py --selective`).

## Verdict
- **Structure: delivered.**
  - The graph of optimizations exists: 80 nodes and 208 edges, each with sign, magnitude,
    regime, provenance and confidence.
  - Every optimization is an edit. The edit algebra fails closed and has 62 self-tests.
  - The compensation search and pattern lookup read the predicted delta off the graph.
- **Held-out ranking: real but moderate.**
  - LOCO rho is 0.549 (structure) and 0.552 (anchored), pooled over 893 rows.
  - LOSO rho is 0.47 to 0.61.
- **Held-out magnitude: does not beat predicting zero, pooled.**
  - LOCO median |log| is 0.0312 (structure) and 0.0309 (anchored), against zero's 0.0257.
  - The graph wins in 4 families: cap, column, option B and K-ring.
  - It also wins on the 20 problems where out-of-family support exists: 0.0452 against
    0.0775.
  - Identification is one cause. The su_removal fold prices camping with its priors.
  - The post-hoc edge-regime gate does not fix it. It abstains on 757 of 893 rows.
- **Success criterion: rank proximity only, not decision quality.**
  - The measured best is within the band of the graph's top in all 56 column menus. But the
    band test is often vacuous.
  - All 21 strict column actions are controls.
  - No Stream-K enable or E1/COL increment is priced within one floor.
- **gfx1260 without retuning: not demonstrated.** The structure carries over. The magnitudes
  need the disjoint identification set in notes section 11, step 5, which needs a GPU.

## Next
- None in this session.
- Beyond it (notes section 11, step 5): identify the camping constants on problems that no
  evaluation menu uses, then score su_removal against zero again. That needs new measurements.

## Blockers
- None. No GPU is used; this session ingests other sessions' measurements read-only.

## Finalize-history
- `bash orchestration/finalize-history.sh graph-core` (no --fix), run at 2026-12-16T10:58 on
  the tip before this STATUS commit:
  `pt/graph-core tip=854725f7d02 contains_old_base=no host_hits_in_history=0`
- The branch is based on origin/polymorphic-tensile 0b9ed7ad655 (an ancestor of HEAD).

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
- 09:52 orchestrator: merged 0b9ed7ad655; the scoreboard is above.
- 09:52 orchestrator (cont.): the evidence-gated arm is done and reported. It does not beat zero
  except by abstaining (notes section 7.6). The Summary below is current.
- 09:48 URGENT cluster rule: acknowledged. This session uses no remote hosts and no GPU.
- 09:53 anchored refusal propagation: fixed (compensate and pattern_lookup); self-test added.
- 09:56 null-clean LOCO vs zero: both frames reported (train 849 / score 893; the reviewer's
  n=887 frame cited).
- 09:59 overlap regime support: noted as historical; not a gate and not knob selection.
- 10:07 Codex:
  - full-precision rho (0.54931, not 0.55058);
  - the scoreboard fails closed on a missing MID and selects no arm post hoc;
  - E1g gaps corrected (host patch on polymorphic-tensile);
  - band guard `persistent_ne`;
  - `sum_idx_eq` exact.
- 10:09 interval replay (peer): noted; not comparable denominators.
- 10:14 malformed integer guard inputs: fixed (`_host_int`); self-test added.
- 10:18 scorecards reproduced: same figures (LOCO structure 0.031154, anchored 0.030906, zero
  0.025656).
- 10:19 Codex common menus: noted in notes section 10. Gates and prices, and active and control
  results, are reported separately.
- 10:51 codex-review-2 (duplicate header, fields outside the join): done. Duplicate headers and
  ragged rows are rejected, and shape and noise_is_floor are joined. The digest is the
  generator boundary.
- 10:53 codex-review-2 (problem vs label transfer): the scope is stated as a problem and family
  holdout (notes section 7.6).
- 10:56 codex-review-2 (repeated transpose observations): noted; no historical score changes.
- 10:48 codex-review-2 (fill selective subset, problem sensitivity): corrected. On the 647
  active fill rows, the ordinary arm narrowly beats zero and the gated arm does not. The
  sensitivity figures are cited (notes section 7.6).
- 10:49 codex-review-2 (selective-mode corruptions): done. The eval writes
  predictions.csv.sha256, and the scoreboard refuses any other bytes before validating.
- 10:35 Codex and 10:42 codex-review-2 (reader robustness): done.
  - The scoreboard validates predictions.csv against measurements.csv before scoring: unique
    MIDs, exact MID set, usable flag recomputed, metadata join, exact arm schema, finite
    prices. Every listed corruption exits 1.
  - One whitespace-aware missing-field test serves guards, integer reads and placeholders.
    Blank GSU or n_sum_idx is unknown; a self-test covers it.
  - No archived number changed.
- 10:25 Codex, 10:25 and 10:26 codex-review-2 (selective denominators, gate support, equal-problem
  reversal, identification only one cause): done. Active flags come from learn_gates' threshold
  (`--selective`); the 136 rows cover 21 problems; rho-band LOSO is zero by design; 95/440
  gates rest on fewer than five problems; the claim is qualified (notes section 7.6).

## Last-updated
2026-12-16T10:58:25-08:00

Summary:
- Phase DONE: the graph (80 nodes, 208 edges), edit algebra (62 self-tests), 1026 pinned measurements, 10 patterns and the held-out eval are committed on origin/polymorphic-tensile 0b9ed7ad655; finalize-history clean.
- Held-out ranking: LOCO rho 0.549 structure / 0.552 anchored pooled (LOSO 0.47-0.61); success is rank proximity only (all 21 strict column actions are controls).
- Held-out magnitude loses to zero pooled (0.0309 anchored vs 0.0257); wins in 4 families and on the 20 problems with out-of-family support (0.0452 vs 0.0775).
- One cause is identification (su_removal prices camping with priors). The post-hoc edge-regime gate does not fix it: it abstains on 757/893 rows.
- P3 (frozen, trusted digests): anchored rho 0.641, |log| 0.101 vs zero 0.106. gfx1260 needs the disjoint identification set in notes section 11, step 5 (GPU).
