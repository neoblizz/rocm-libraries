# Spec: graph-predict-6 - phase 6 of graph prediction (2026-12-17 04:00 PST)

Context: phase 5 (merged at 8acc3343dc4: pt/codex-demand, pt/codex-splitx, pt/codex-kstart, pt/graph-steer-5, pt/codex-review-6)
is read in notes/claude-steer-5.md T47 (final verdict, corrected in T48) and notes/codex-review-6.md R49-R53. Summary:
A (demand term): no demand weight; constants null; USO1 row+column bitwise 111/111 on MI300X FP16 incumbents.
B (split signal): P gfx942 20/25, all-minus-zero -.15175 [-.40385,-.07681], rho .932, 18/20 signs, but 0/20 magnitudes within
floor; every signed latency change underpredicted beyond its floor (median forecast < half the observed change; near stratum
g=2 +99.09% observed vs +31.20% forecast). Both g=4 underfill speedup forecasts failed (underpowered). gfx1201 L descriptive only.
kstart: 4-way tie, 0/10 resolved; edge unpriced.

Phase 6 goal: PREDICTION stays job one. The split edge has the right SIGN and RANK but the wrong MAGNITUDE. Fix the magnitude with
a mechanism term whose constants come from a registered microprobe only, and price one USO1 -> TIME edge from counters. Items:
1. Split cost term (T47 item 1, owner pt-codex-splitcost). Register a remote MI300X microprobe of the split's fixed and reduction
   costs on the incumbent kernels' own launch words: dense reduction payload (D2: 4gMN + 4gMN), the extra launch, the PostGSU pass.
   Fit constants on the probe only (never on P, L, A, K or any evaluation set). Add it as a minimal clean Origami extension term
   (graph edge weight backend). Freeze forecasts (stock, ext, ext+cost, zero) BEFORE measuring a NEW kernel-disjoint panel that
   includes a registered long-K g=4 underfill stratum (T47 item 2, qualified per R52 #42). Score rank, signed and absolute
   magnitude error vs zero, fraction resolved beyond floor, per kernel and per problem with CIs. No retuning; incumbent + split edit only.
   Replicate descriptively on the local gfx1201 GPU in parallel (gpu-lock, short batches) so the local GPU never idles.
2. USO1 FP16 tails (T47 item 3, owner pt-codex-usotail). Register a remote counter probe on bodies with the tails' K/DU structure
   (2048-class K, FP16): L2 channel and request balance, OFF vs USO1 on the same body. [hypothesis] aligned starts concentrate requests
   on fewer channels when K/DU is a power of two. Turn the result into one priced USO1 -> TIME edge (spec/microbenchmark constants),
   freeze, and test once on a new kernel-disjoint panel. Also do T47 item 4: promote USO1 -> row/column bitwise equivalence into the
   graph as a scoped determinism fact with receipts as provenance (gfx942 FP16 A6, BF16 TN static GSU1 K1/K8, USO1 at g=2,4).
   Local gfx1201 leg: replicate the OFF vs USO1 timing on matching K/DU bodies (no counters locally).
3. Recovery patterns and handoff: any result that changes a "remove X => add/modify Y" pattern updates the graph JSON (schema stable)
   and, if it touches a case-study fix, the matching pt/handoff-* note.
Exclusions (T47 item 6): screen against ledger 5, kstart K1/K5 frames (8 + 19 planned incl. the 9 not acquired), release aliases and
the splitx B20 crosswalk. Run each remote transport DETACHED from the agent session; record clock brackets on both clocks (T47 item 5).
Done criterion for the phase: a frozen, scored verdict per item, reviewer-verified, saying honestly whether graph + Origami(+terms)
now beats zero on magnitude for the split edge and whether the USO1 edge is priced.
