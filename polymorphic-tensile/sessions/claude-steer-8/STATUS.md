# STATUS: claude-steer-8

Phase: BENCH

## Done
- Wave-1 audit (S0.1): five defects. Structural rule replay (S0.2): one start exact 712/712, preserved 1458/1458.
  Visibility layer fitted on exposed wave 1 (S0.3). Commit c791834ee50.
- Wave-2 freeze 5ec8ac6967c (10:29:02 PST), before launch. Amendment A1 (25 rows overlap the split8 frame) 774d43dae49,
  before decode. Raw records 7f5a3304f92 (1,445 rows, sha256 6bdeed3a), published before decode.
- Wave-2 result (notes S2; orchestration/libsample/wave2/score.json; ledger kind libsample_mi300x_wave2):
  - 1,442 rows gated ok; 3 incumbent mismatches, not scored.
  - Every frozen endpoint passes: preserved axes 1442/1442; one-start exact 597/597; f32-output multi-start driver
    breaks 310/313; determinate exact f16 262/272, bf16 273/285, f32 650/651; indeterminate log loss 0.604; USO1
    1442/1442.
  - Weakness: both tails of the visibility layer are miscalibrated (hold class: 9 broke vs 3.0 expected; break
    class: 14 held vs 2.7 expected).
- Graph edit record: graph/edits/claude-steer-8-determinism-regime.json. It resolves auto GSU into SU_eff, adds the
  VISIBLE_DIFFERENCE node, and records the measured counts.
- ORCHESTRATOR.md acknowledged:
  - review-9 10:12 (wave 1 exposed only) and 10:18 (S1 verified; 409600*16 bound adopted before the freeze).
  - review-9 10:29 (25-row split8 overlap), handled as amendment A1 before decode.
  - review-9 10:30 (bijection, identity, vacuous skips), done in tools/steer8/wave2_validate.py.
  - review-9 10:33 (independent replay identical, all rows and without A1).
- Steering: S1 (10:17) to all four targets; S2 (10:31) to split8 and review-9; S3 (10:38) to split8 (pool idle, ABBA
  may start); S2 (10:38) to gfx1201-axis (score both cross-arch scopes, classify the exact-set misses).

## Next
- Wave 3 (frozen in this commit, before launch): 560 kernel-disjoint at-risk 16-bit rows test the GSU-corrected,
  single-constant visibility layer (notes S3). Launch on the idle pool, publish raw records, then decode.
- Score the frozen cross-arch claim (gfx1201 f32-destination multi-start rows break >= 95%) when pt-codex-gfx1201-axis
  finishes. Interim: 193/193.
- Watch split8's locked ABBA (freeze a281a3b5082) and gfx1201-axis to completion. Post review-9 and poolbatch notes.
- Finalize: merge the current origin/polymorphic-tensile, run finalize-history.sh, then Phase DONE.

## Blockers
- None.

## Last-updated
2026-12-17T10:51:34-08:00

Summary:
Wave 2 (1,442 kernel-disjoint MI300X incumbents, frozen before launch): every frozen endpoint passes.
Preserved 1442/1442, one-start exact 597/597, f32 multi-start breaks 310/313, USO1 1442/1442, indet LL 0.604.
Weak spot: visibility tails off by output type; exposed refit shows GSU (rotation per split) explains it.
Wave 3 frozen (560 at-risk 16-bit rows; GSU-corrected one-constant layer vs the wave-2 layer); launching now.
Pending: wave-3 decode, gfx1201 cross-arch f32 claim (interim 239/239), finalize.
