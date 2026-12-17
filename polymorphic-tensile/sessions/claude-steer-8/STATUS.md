# STATUS: claude-steer-8

Phase: WRITEUP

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
  may start); S2 (10:38) to gfx1201-axis (score both cross-arch scopes, classify the exact-set misses); S3 (10:44) to
  review-9 and S2 (10:44) to poolbatch (results; no action, both DONE); S4 (10:52) to split8 (wave-3 launch notice,
  then end notice).
- Wave 3 (notes S4): frozen 15531118e81 before launch; raw cac1e071fd5 before decode. 560/560 ok.
  - Passes: G1 and G2 560/560; P1 per-type calibration (f16 138 in [132,156], bf16 146 in [129,153]).
  - Fails: P2 pooled hold tail (6/80 vs bound 5); P3 log loss vs the wave-2 model (-0.025, interval [-0.067, +0.016]).
  - Per the frozen rule, the graph edit keeps the wave-2 constants and records the failure.
- Cross-arch (notes S5): gfx1201 f32 multi-start driver breaks 391/391 (383/383 unpublished at freeze). Pass.
- Ledger: libsample_mi300x_wave2, libsample_mi300x_wave3, determinism_cross_arch_gfx1201.

## Next
- Final steering check of split8 (ABBA collected; scoring pending). Then merge origin/polymorphic-tensile if it
  moved, run finalize-history.sh, record the output here, and set Phase DONE.

## Blockers
- None.

## Last-updated
2026-12-17T10:56:58-08:00

Summary:
Structural regime (min(SU_eff, driver tiles), auto GSU resolved): 0 protected breaks in 2,002 kernel-disjoint MI300X rows.
One-start exact 597/597; USO1 1442/1442 and 560/560; f32 at-risk axis breaks 310/313 (MI300X), 391/391 (gfx1201).
16-bit visibility layer passed wave-2 criteria (det >=95%/type, LL 0.604) but its tails stay off (~7% hold breaks).
Wave 3 GSU-corrected constant: P1 pass, P2 and P3 fail; wave-2 constants kept per frozen rule. Finalizing next.
Targets: poolbatch, gfx1201-axis, review-9 DONE; split8 ABBA collected, its scoring pending.
