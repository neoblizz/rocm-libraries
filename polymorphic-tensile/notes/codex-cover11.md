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

## C3. X1 contract [S1, S2/D7 accepted; before exposed GPU work]

**Claim.** The unchanged graph can bind all four ordered 8-bit FNUZ
operand pairs and five outputs on static incumbents with scalar AB and,
for byte outputs, scalar CD. Only the serialized layout/argument binding
and data types change. `tools/cover11/releases.py:classify,groups`
find 47 non-CD files (50,892 solutions, 13,689,790 keys) and 32 CD files
(34,952 solutions, 9,316,625 keys), in 20 triples. This is a **target**:
109 source files, 107,445 solution entries, 29,136,463 keys including L.
Do not quote it as launch coverage. A converted-MFMA TN file is not in
the three-layout `TypeFBR` group. No model constants from this panel.

**Command.** From `polymorphic-tensile/` at the commit introducing C3
(`git log --format=%H -1 --diff-filter=A -- tools/cover11/releases.py`),
baseline `f504201acb3`, source tree `0fcb214f3758e4fe1e584658e7d6e1fac0dae742`:

```sh
tools/cover11/cpu.sh python3 -m cover11.releases --build --jobs 7
tools/cover11/cpu.sh python3 -m cover11.inventory --jobs 2
tools/cover11/cpu.sh python3 -m pytest -q tools/cover11
```

The first proof build used the identical recipe at five jobs (`TypeH`).
Both CLIs take `--only TypeH` to replay that release. Pool proof and
L3 commands will bind their exact code and input commits before use.
Untimed proof dispatches use `orchestration/ptpool.sh run` on GPUs 6–7
only, after checking HOLD, always under ten minutes per chunk.

**Done.** By 23:00 PST: built triples and failures by class, verified
source/ELF/packet/UID and four bitwise patterns per arm, pushed proof
identities available for exclusions before L3. By 45 minutes after
eval11's L3 registration: `ptq freeze` and push Fp/F0/F2/F2+GA3/zero,
including packet hashes. GA3 **Fp minus zero**, not Fp minus F0, is
primary per S2. Assert Fp == F0, including per endpoint. GA2 F2+GA3
minus F0 and zero, Spearman, resolution, direction, A/B/D, byte vs
wider output, layout, tile area and size are secondary. Require the
upper paired 95% endpoint below zero. No secondary changes that decision.
No live label access until all peer freezes. Any optional FP8 clock
microbenchmark needs a separate pre-measurement contract.

### Evaluator API and CPU evidence

Import `cover11.inventory` and `cover11.releases` with `PYTHONPATH=tools`
under the device mask. `inventory.tables(names)` takes a list of release
IDs. `releases.folder(name)` gives the generated device root. Use
`header, kernels, choices = inventory.load(job)` on the **shared, read-only**
session index; `inventory.schedule(kernel, blocked)` and
`inventory.candidate(shape, kernel, blocked)` return the L first reason
and `(reason, row)` respectively. Add `logic_file`, `macro_class`,
`stratum` and evaluator ID as in `tools/eval10/library.py:screen`.
The latter sets `cell.dtypeB`, `row.scale_ab` and `row.scale_cd` from the
kernel. Keep `cell.dtype` and `cell.dtypeB` separate (`fp8`, `bf8`), not
the source's combined enum. `cover11.wire` will expose `pack_input(frame)`,
`bind(frame, text)` and `command(row, ends, pairs)` with L2's packet TSV,
arm dictionary and token count. One transport token carries both inputs.

`TypeH` is available. `tools/cover11/inventory.py:index_table` and
`tools/split8/screen.py:exact_keys` checked four tables, 4,369 serialized
solutions, 2,089 ELF symbols across their images and 1,164,578 exact
key → index bindings. No shape eligibility or bitwise claim yet.
