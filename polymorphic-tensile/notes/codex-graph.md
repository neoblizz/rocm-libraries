# Independent graph-edit back-test

## Protocol fixed before the peer comparison

This is a **retrospective** test of an analytical model on evidence already in
`4c9fb1784e3`. I have read the experiments, including their outcomes. Holding out
labels during calibration does not make the choice of mechanisms prospective.
No new GPU runs, no kernel search. All paths below are relative to
`polymorphic-tensile/` unless noted.

* **Unit:** one experiment × reference → edit × regime, not one repeat or
  candidate-library entry. Reconstruct comparisons from retained rows, including
  negative results, controls, rechecks and rejected timings with explicit status.
  `100*(T_edit/T_ref-1)` is **latency percent** (negative is faster). Invert
  opposite comparisons by reciprocating the ratio, not negating the percent.
* **Hypothesis:** an edit changes a finite set of service costs. The ratio of two
  paths is the prediction. On RDNA, estimate address collisions over a CU-sized
  cohort, discounted by reuse on the opposite tile axis. Charge reduction,
  packing and layout costs separately. On CDNA, compare parallel critical paths,
  split work, intermediate stores/reads and ticket traffic. Price stealing
  without an unobserved service skew; a queue win is not a stealing win.
* **Distinguish mechanisms:** one-axis mapping fixes, already-safe flips,
  exact no-ops and both-axis repairs are different tests. Never substitute a
  kernel. Keep historical DepthU/MacroTile0 **selection** results as a separate
  diagnostic, not evidence of an isolated parameter edit. See
  `notes/decisions.md:32`, `notes/su0-retune.md:618` and
  `notes/graph-delta.md:658` for the rejected substitution and false split.
* **No outcome features:** use launch descriptors, shape, geometry, arch and
  edit only. No elapsed time, measured grid surprise, prior estimated delta,
  lookup by solution/shape ID or fitted stratum table. Allow at most one
  training-only spread scale; also report the zero-fit prediction. Only the
  pinned clamp panel can calibrate it. Purge held-out problem geometries across
  all edits, dtypes, pins and repetitions before fitting, not just row IDs.
* **Holdouts:** edit family (including Stream-K and stealing together), and
  separately occupancy, K depth and token band. Score Spearman with midranks
  (undefined for constant vectors), median absolute log time-ratio error,
  fraction within source noise, and a fixed one-percentage-point sensitivity.
  Report sample counts and zero-delta skill. Do not compare the candidate-time
  rank in `notes/graph-edit-procedure.md:164` directly to a pooled delta rank.
* **Decision test:** rank only matched menus with common reference and
  admissible edits; count losses, unresolved cells and failures of the point
  prediction as well as wins. A correct ranking is not a calibrated prediction
  or a license to enable. Report mandatory uniformity separately from optional
  enable/keep. Use no thresholds derived from the held-out arm's timings to
  choose the winner.
