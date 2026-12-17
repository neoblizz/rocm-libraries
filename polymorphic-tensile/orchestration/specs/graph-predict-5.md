# Spec: graph-predict-5 - phase 5 of graph prediction (2026-12-16 22:00 PST)

Context: phase 4 (pt/codex-origami, pt/codex-origami-ext, pt/graph-reuse S7, pt/codex-review-5) gave an honest negative.
Graph + stock Origami and graph + minimal Origami extensions do not beat the zero predictor on E. Combined .02528 vs zero
.02260, 48/88 signs, 5/70 magnitudes. The split signal is the only promising piece: per-problem CI [-.559,-.033],
per-kernel CI [-.585,+.007]. Read notes/graph-origami.md sections 9-13, notes/codex-origami-ext.md and notes/claude-steer.md S7 first.

Phase 5 goal: the PREDICTION problem stays job one. Act on S7.3 "what would move the answer", items 1 and 4, prospectively:
A. Demand-aware concentration term with exposure-aware composition (S7.3.1). Register a demand x pitch x arithmetic-intensity
   probe with a physical arithmetic reference BEFORE timing. Take its constants from that probe and from specs only. The probe
   must be disjoint from every evaluation set. Then build a NEW prospective, kernel-disjoint panel. E, F, M4, STRUCT and both
   earlier probes are exposed and cannot be used as held-out data. Freeze the forecasts (stock, ext, ext+demand, zero), then
   measure and score.
B. Cross-kernel confirmation of the split signal (S7.3.4): a frozen, prospective panel with more distinct incumbent UIDs than
   problems per UID. Score it per kernel and per problem against zero.
C. Items S7.3.2 (L2 bank/concentration) and S7.3.3 (MALL policy/drift) stay gated. Work on them only if A's registered probe
   resolves an L2-resident gap or counters with MALL events exist. The steering session decides this.
Structural edges stay fixed. Origami (stock or extended behind a switch) is the only performance backend for edge weights.
It is never used to select kernels. Every edit's predicted delta = model(after) - model(before) on the same incumbent.
Success metric: rank correlation and median |log| error vs zero, plus the fraction resolved beyond the noise floor, on the
new panel only. An honest negative is an acceptable result if it is well identified.


## 2026-12-16 22:06 PST - targets and tracks (user)
- PRIMARY: MI300X (gfx942). pt-codex-demand (item A) runs its prospective held-out panel on MI300X incumbent kernels,
  measured on the allowed MI300X machines; counters only on remote machines.
- PARALLEL gfx1201 TRACK: pt-codex-splitx (item B) owns gfx1201 as well: keep its gfx1201 cross-kernel split panel (local
  timing under gpu-lock, Origami analytical gfx1201 path), AND run the same frozen split-panel design on MI300X incumbent
  UIDs as the primary result. Report gfx942 and gfx1201 separately.
- The phase-4 MI300X counter frame was refused by evidence validation (XCC8 in the serialized mapping vs XCC1 assumed from
  the kernel name), not by Slurm or policy. Use the actual serialized mapping/packet for launch identity.
