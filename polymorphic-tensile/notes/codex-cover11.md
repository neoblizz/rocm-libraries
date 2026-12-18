# P2: how much of the MI300X library can the graph price?

December 17, 2026. Paths relative to `polymorphic-tensile/` unless prefixed
by `projects/` or `shared/`. No dispatch change or search. Primary device:
304-CU gfx942, 750 W. Only the evaluator runs held-out GPU work.

## C1. Proposed claim and command, before the first forecast

* Count **files, YAML solution entries and ExactLogic keys separately**.
  The first gate in `tools/eval10/census.py:reason` is a source screen,
  not execution coverage. Baseline `graph/eval10/l-census.json:files`
  gives 30 files, 21,601 solutions and 6,130,048 keys; the input/output
  gate rejects 226 files, 130,706 solutions and 25,963,712 keys. The next
  scale/auxiliary bucket (36 files) is not the complement of a type-only
  change: the FNUZ files themselves can require scale arguments.
* First target: FNUZ scalar ScaleAB, starting with FP8 × FP8 → half in
  all four layouts. CPU build `TypeH` in the session data directory,
  generated from the `GridBased` `*_F8NHS_BH_BiasSH_HAS_SAB_SAV_UserArgs.yaml`
  files with `tools/steer8/build_libs.sh`'s build recipe. Proposed split:
  cover11 provides the release, typed pack/probe and adapter; eval11
  registers L-style panels, gates, times, commits labels and scores. Keep
  L's serialized ST launch and `cell.dtype`/`cell.dtypeB` binding; use
  `fp8`/`bf8` as in `tools/graph_origami/panel.py:TOKENS`, not aliases
  inferred from symbol names. No local GPU, including during builds.
* Hypothesis: strict GSU edits on the same launch (auto g → 1, else 1 → 2)
  can be priced beyond L by changing representation, not the graph or its
  weights. Keep F0 and Fp on GA3, F2+GA3 on GA2, and zero. In particular
  `tools/busyrate9/reduction.py:pressure` returns `None` outside f16/bf16;
  literal frozen Fp then **ties** F0 by construction. Do not interpret
  those rows as an independent pressure-clock test or silently extrapolate.
  Score paired median absolute log error differences, 10,000 body draws,
  rank and resolution as in `notes/codex-eval10.md:E23,E28`. No gain gate
  from a pooled price. Release only after `orchestration/bin/ptq freeze`
  and a pushed, checked forecast bound to the evaluator registration.
* FreeSize without an incumbent witness and StreamK without a legal
  static GSU pair require explicit disposition, not a substitute.
