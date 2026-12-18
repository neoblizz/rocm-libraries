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

## C2. Census [verified CPU, before serialization]

S1 reproduction: `tools/cover11/cpu.sh python3 -B -m eval10.census --jobs 3`
matched the tracked `graph/eval10/l-census.json` byte for byte (786,534 B,
SHA-256 `eae17b5b0b29272c542c3b98432d4c41208170c4fe94975b41b595d2287bbd55`).
`117f0c31d76` is the logic pin in `tools/eval10/census.py:PIN`, not a
requirement to check out an earlier worktree.

`tools/cover11/cpu.sh python3 -B -m cover11.census` reproduces
`graph/cover11/census.json` (`47396e4cc5b9…`), registered using
`--write --ledger` via `orchestration/bin/ptq ledger-add`, kind
`cover11-baseline`. `tools/cover11/census.py:census,sections,inspect,tiles`
checks the tree, all 859 SHA-256 digests and the full previous key ×
macro × size histogram. Includes 12 legacy list-form CU variants. The
denominator is **unweighted YAML entries**. Names, UIDs and binary
bodies need not be unique. No size or unseen incumbent is imputed.

| Population / first refusal | Files | Solutions | ExactLogic keys | File × cells |
|---|---:|---:|---:|---:|
| All aquavanjaram | 859 | 378,676 | 38,544,371 | 7,293 |
| Other CU count | 180 | 110,281 | 2,948,443 | 3,058 |
| gfx942 directory | 679 | 268,395 | 35,595,928 | 4,235 |
| FreeSize | 195 | 39,033 | 0 | 0 |
| StreamK | 100 | 35,373 | 0 | 0 |
| Experimental | 16 | 3,512 | 0 | 0 |
| GridBased + Equality | 368 | 190,477 | 35,595,928 | 4,235 |
| Not strided dense | 8 | 8 | 8 | 8 |
| Sparse or swizzled | 20 | 9,231 | 1,723,669 | 215 |
| Operand or output | 226 | 130,706 | 25,963,712 | 2,963 |
| Converted MFMA | 12 | 76 | 132 | 24 |
| Non-XFloat32 | 23 | 23,181 | 1,633,463 | 155 |
| Scale/aux/amax/gradient | 36 | 4,763 | 143,804 | 74 |
| Other epilogue | 13 | 911 | 1,092 | 167 |
| L source screen | 30 | 21,601 | 6,130,048 | 629 |

`screened.keys_by_stratum` also appears in the ledger: 496 distinct
A/B/D × layout × tile area × max(M,N)/K cells. `tools/eval10/census.py:macro_class`
and `tools/steer8/wave2_sample.py:size_class` use inclusive cutoffs
4,096/16,384 and 512/4,096. By area, the 21,601 solution entries split
5,033/5,160/11,408; NN/NT/TN/TT split 5,049/5,707/5,387/5,458.
`tools/cover11/census.py:axes` resolves the old joint FP8/BF8 type like
`projects/hipblaslt/tensilelite/tensilelite/Contractions.py:ProblemType.FromOriginalState`
without changing the historical first refusal. Four ambiguous keys stay
unassigned (`graph/eval10/l-census.json:files.*.first_exact`).

All 100 StreamK files report `ExperimentalStreamK`, all 35,373 solutions
have GSU=0, 34,881 **explicitly** say `SupportUserGSU: false` (not a claim
the rest are supported). `graph/cover11/census.json:files.*.{metric,gsu_zero,user_gsu_false}`.
No stale experimental kernel enters the proposed static panel.
