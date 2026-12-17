# Spec: graph-predict-7 - phase 7 of graph prediction (2026-12-17 06:00 PST)

Context: phase 6 (merged at 14c50db3e9f: pt/codex-splitcost, pt/codex-usotail, pt/graph-steer-6, pt/codex-review-7). Read
notes/claude-steer-6.md T16.3 (verdict) and T16.5 (what would move the answer next), notes/codex-splitcost.md, notes/codex-usotail.md
and notes/codex-review-7.md. Summary: split cost term did not establish gain over zero (H1 -.0452 [-.1387,+.0820], 25 MI300X UIDs;
66/73 signs, 1/73 sizes within floor). The quotient (1.38, 1.31) puts the relative error on the UNSPLIT UNDERFILLED BASE, not the split.
USO1 -> TIME stays unpriced: channel map failed 1,432/7,680 (errors start at 2 MiB / 24 MiB; hypothesis: physical page placement).
OFF never broke both determinism axes on 175 gated bodies. Local USO1 cost +6.62% (descriptive).

Phase 7 goal: PREDICTION stays job one. Act on T16.5 items 1-4, each with its own registration, fresh kernel-disjoint bodies for timing,
ledger 6 exclusions (plus all phase-6 C16/C21/U17 frames, giving ledger 7), and explicit APPROVED lines from steering:
1+2. Underfill cap (owner pt-codex-underfill). Probe unsplit incumbents at fixed K and body, T/S swept across underfill, kernels
   disjoint from C16; record per-dispatch busy cycles or time at a pinned clock in the same blocks so the verdict identifies which arm
   carries the absolute error. Fit ONE cap per arch on probe data only (minimal Origami extension: per-CU bandwidth share under underfill).
   Stop rule: stop if the cap does not shrink the probe quotient. Otherwise freeze stock/ext+cost/ext+cost+cap/zero on a new panel and
   test H1 once. gfx1201 descriptive replication on the local GPU in parallel (gpu-lock).
3. Channel phase (owner pt-codex-chanphase). Build a reader that measures each 2 MiB page's channel phase for the actual A, B, C
   allocations (or uses driver physical layout), checked with the zero-error falsifier on a fresh allocation. Only if it passes, resume
   the T13 decision tree: padded gates, 2x2 counter probe, freeze stock/ext/ext+alias/zero, one test on still-untimed bodies.
4. Determinism axis from the graph (owner pt-codex-detaxis). CPU-only falsifier first: derive each A6/K1/K8 body's StaggerUMapping driver
   axis from its own solution parameters (der:StaggerUMapping->K_START_SPREAD) and compare with the committed failing axis (retrospective).
   Then freeze per-body axis predictions on new bodies spanning both layouts and both driver axes (breaks the R8 #15 confound) and gate
   every launch bitwise. Only a passing test may add a row-only / driver-conditioned recovery pattern. Also run bitwise gates (and a
   frozen-forecast timing check) for the column-mode candidate pt/handoff-uso2-start-count on MI300X incumbents, and keep its handoff note current.
Run each remote transport DETACHED from the agent session; record clock brackets on both clocks. Keep the graph JSON schema stable.
Done criterion: a frozen, scored verdict per item, reviewer-verified, saying honestly whether graph + Origami(+terms) now beats zero on
split magnitude, whether the USO1 edge can be priced, and whether the preserved determinism axis is predictable from the graph.
