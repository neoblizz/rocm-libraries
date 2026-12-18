# P2: how much of the MI300X library can the graph price?

December 17, 2026. Paths relative to `polymorphic-tensile/` unless prefixed
by `projects/` or `shared/`. No dispatch change or search. Primary device:
304-CU gfx942, 750 W. Only the evaluator runs held-out GPU work.

## Result and scope

The expanded interface recognizes **119 files, 121,863 solution entries
and 31,895,396 exact keys** before schedule and problem checks. That is
**89.60%** of the 35,595,928 keys in the gfx942 directory, up from
17.22%, or 82.75% of the full 859-file tree including other CU counts.
These are source counts, **not** fractions of executable launches or
production traffic. The controls and panels cover all 89 newly bound
files. No split is recommended: all five primary **error** tests passed,
but no tested direction met the S9.4 gain rule.

| Source step (details) | Files | Solution entries | Exact keys | New entries passing schedule | Exposed checks passed |
|---|---:|---:|---:|---:|---:|
| L baseline (C2) | 30 | 21,601 | 6,130,048 | — | — |
| + X1 FNUZ, scalar AB and optional CD (C16) | 79 | 85,844 | 23,006,415 | 85,842 | 928/928 |
| + X2v FNUZ, vector AB (C25) | 5 | 5,371 | 1,450,691 | 5,368 | 64/64 |
| + X2i int8 → int32 (C25) | 4 | 4,369 | 1,164,578 | 4,369 | 56/56 |
| + X2g BF16 B-gradient (C39) | 1 | 4,678 | 143,664 | 619 | 16/16 |

`graph/edits/codex-cover11-*-interface.json:counts,correctness` and
`tools/cover11/test_manifest.py:test_each_source_increment_once_not_once_per_draw`
reconcile the four additions. Schedule guards retain 96,198 of 100,262
new entries mapping 25,719,191 of 25,765,348 new keys. The 1,064
untimed checks use 133 exposed cases, not 1,064 distinct kernels. C48's
repeat counts only once. C32 corrects the mixed TN refusal. C36 sizes
the unkeyed selectors (311 files, 77,918 entries, no exact keys): under
S12 these need a production dispatch witness before phase-12 pricing.

**Held-out result.** The graph changes the K split on the same USO1
incumbent, 1→2 or g>1→1. Its serialized accumulation mode (GA2 or GA3)
determines how grid fill, partial traffic and post-processing enter the
Origami time estimate. Each frozen prediction is `100*(T/S−1)` for
the edited and original endpoints. Negative **error differences** below
favor the candidate forecast, not the edit. Intervals are paired 95%
bootstrap intervals for differences of median absolute log-ratio errors.

| Panel | Eligible keys at draw | Distinct bodies | Primary (n) | Error difference [95%] | Freeze | Replay |
|---|---:|---:|---|---|---|---|
| L3 X1 | 5,286,485 | 2,000 | GA3 Fp − zero (1,000) | −.18053 [−.20011, −.16613] | `7ba41fb4d25` | C26 |
| L4 X1 | 4,091,665 | 2,000 | GA3 Fp8 − F0 (1,000) | −.03537 [−.04489, −.02605] | `5cc0145d92f` | C41 |
| L5 X2v | 328,355 | 2,000 | GA3 Fp − zero (1,486) | −.25964 [−.28153, −.23896] | `ad7bc3c4f4a` | C41 |
| L6 X2i | 252,239 | 1,893 | GA3 Fp − zero (1,401) | −.24428 [−.26984, −.21417] | `701bd89a9fe` | C41 |
| L7 X2g | 37,042 | 384 | GA2 F2+GA3 − Fp (384) | −.06812 [−.07930, −.05459] | `f38d63da96c` | C49 |

L3 and L4 sample **the same files** with different exclusions; do not
add their eligible keys. Across L3–7, 8,277 distinct bodies contributed
first passes, 8,134 resolved for sign. Fp falls back to F0 throughout
L3–6. Only L4 tests the separately measured FP8 clock (C14/C23): it
helps GA3 but worsens GA2 additions. L7 isolates refill on BF16 additions;
it reduces error, but only one of 13 predicted speedups was confirmed.
No panel labels were used to fit weights or change a forecast.

See `tools/cover11/forecast.py:graph_paths,record`,
`graph/cover11/l*-footprint.json:totals` and the paired
`graph/edits/codex-cover11-l*-{forecast,observed}.json` records. To audit
the local artifacts without timing, run `tools/cover11/cpu.sh python3 -B
-m pytest -q tools/cover11/test_manifest.py`. C28 covers pinned forecast
replay; C48 is the integration guide for the next panels.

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
`inventory.candidate` sets `cell.dtypeB`, `row.scale_ab` and `row.scale_cd` from the
kernel. Keep `cell.dtype` and `cell.dtypeB` separate (`fp8`, `bf8`), not
the source's combined enum. `cover11.wire` exposes `pack_input(frame)`,
`bind(frame, text)` and `command(row, ends, pairs)` with L2's packet TSV,
arm dictionary and token count. One transport token carries both inputs.

`TypeH` is available. `tools/cover11/inventory.py:index_table` and
`tools/split8/screen.py:exact_keys` checked four tables, 4,369 serialized
solutions, 2,089 ELF symbols across their images and 1,164,578 exact
key → index bindings. No shape eligibility or bitwise claim yet.

## C4. X1a claim and command [before GPUs; expands C3]

**Claim.** A/B storage and unit-stride byte addressing, scale pointers
and bias can be verified for the same S and T kernels. This is a correctness
proof, not a price or a prediction test. S2.1: the native pressure API
does **not** support FP8. Use the explicit F0 fallback, not a new guard.
S3.2: close all exposed UIDs, symbols and body aliases over all X1
releases before L3; block exposed problem signatures independently as in
`tools/detaxis/registry.py:expand`, `tools/eval10/strata.py:candidate`.

**Command.** CPU evidence from `1540589fcf9` plus this commit (pin:
`git log -1 --diff-filter=A --format=%H -- graph/cover11/x1a-jobs.json`).
Pushed before the two pool gate commands below. The masks are mandatory;
`data` below denotes the session's private data directory. Build the
original packer/probe with `tools/cover11/prepare.sh` and the
`tools/detaxis/pack.sh` flags against the `codex-splitcost/build-gfx942`
host build. Use the probe only on the primary MI300X pool. Pool copy via
`tools/cover11/pool.sh build abi1` (compile only; privately set
`PT_POOL_HOST`). `tools/cover11/proof.py:specimen` takes the first bounded,
eligible exact problem in each GA mode per table. Before any dispatch:

```sh
tools/cover11/cpu.sh python3 -m cover11.proof plan x1a --only TypeH TypeBBS TypeBFB --write
tools/cover11/pool.sh pack abi1 x1a
tools/cover11/cpu.sh python3 -m cover11.proof jobs x1a --write
tools/cover11/pool.sh run abi1 x1a proof1
tools/cover11/pool.sh fetch abi1 x1a proof1
```

**Done.** `graph/cover11/x1a-{plan.json,packets.tsv,jobs.json}` bind
18 exposed bodies, 5 problem signatures and 46 packets (same bytes from
both host builds). Jobs SHA-256 `8bf303bdc57a175b38d660cb42f2ddfc4844693c8ef005872424375db8fb2b58`.
Expect 144 untimed pattern checks; no replacement after a failure. Capture
the checked receipt or refusal before 23:00 PST, no time labels.
`tools/cover11/gates.py` reuses `tools/eval10/gate.py:locked,audit` and
`tools/perfwave9/worker.py:runtime,batch`; set a 560 s cap and check HOLD.

**ABI.** `tools/cover11/scalar.patch:format,Problem,Packet,Arm` extends
the L packer and gate. `tools/cover11/wire.py:validate` checks all words,
not just the split field. Main packets are 188/208 bytes (GA2/GA3)
without CD. The first byte-output tables have **only GA2**, 204 bytes,
not a 224-byte GA3 example. Helpers 144/160 bytes. Tags 7/8 are device
scalars 4 and ½, 9/10 when present are 1 and ¼, bias is FP32 zero.
`projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:1281,4341,4550`
orders AB, CD and alpha-vector fields and resolves conversion geometry.
On the exact pattern the product at each inner step is ±row-factor ×
column-factor / 8,192. Signed count is the largest power of two ≤ K
capped at 8,192. AB multiplies by two, CD by another ¼ when active.
The reference uses one final conversion. The other three patterns check
equal rows, equal columns, nontrivial finite output and repeatability
after different poisons **within each arm**, not bitwise S == T.

## C5. Exposed receipts and X1b contract

**Measured correctness only.** The X1a gate pinned to `759105375c4`
passed 144/144 checks: 18 bodies (10 GA2, 8 GA3), 12 logic files, six
process batches split evenly between pool devices 6 and 7, no timing slots.
`graph/cover11/x1a-gate.json:{batches,rows,device}` SHA-256
`92d2ce196d9a321cac502de4654dbd158d979ea048ef4bf3778e17924cd0d5fa`;
ledger `cover11-x1a-gate`. `tools/cover11/cpu.sh orchestration/bin/ptgate smoke`:
34 suites, 906 passed. Device hidden. No change to price or kernel.

**Claim / command / done.** Apply C4 unchanged to X1b. Pin by the commit
introducing `graph/cover11/x1b-jobs.json` (`7a1ca79645be…`); in its five
commands substitute `x1b`, `--only TypeFBR TypeBBB TypeBBF TypeBBH` and
`proof2`. 56 packets agree on both hosts. Expect 168 checks on 21 bodies
(14 GA2, 7 GA3) by 23:00 PST; publish any refusals, never replace them.

**Interface for eval11.** `tools/cover11/wire.py:receipt(frame,text,log)`
takes the raw packet stream as text and a Path for `log`, the six build
digests in `~/pt-data/codex-cover11/pool-abi1.log` on the workstation.
The pool probe/build root is `~/pt-data/codex-cover11/abi1`, with
`inputs/<release>/` as in L2. Reuse read-only, not the proof run folders.
Agreed E1 wire: `graph/cover11/held-l3.json`, raw plan and packet hashes,
`methods` in vector order, `rows[ID].{uid,body,delta_pct.gsu_strict.edit}`
as percent, not ratio. Price the registered packet, not an inferred split.

## C6. Second exposed gate, exclusion contract and price rehearsal

**Measured correctness only.** X1b `56148676e8a`: 168/168 checks on
21 bodies, 15 files. `graph/cover11/x1b-gate.json:{rows,batches,run}`,
SHA-256 `740e1592b2274d8e2502b5a41fe2e2088846124920f9406a7cb65520d996442c`,
ledger `cover11-x1b-gate`. Two preflight attempts stopped on unknown KFD
ownership **before** either worker. Retried the identical staged command
after checking HOLD and no run directory. No bypass, timings or changes
to the plan. `tools/cover11/coverage.py:scan,close` on X1a+b alone gives
39 distinct exposed texts and symbols, **70** UIDs, 5 problem signatures.
This interim closure is **not** the L3 exclusion manifest.

**Claim / command / done.** Before L3, use the C4 command for the remaining
disjoint groups below. Pin each by the first commit of its jobs JSON.
For each: verify all normalized words on both hosts, then push the jobs,
run and fetch on 6–7, report all checks, including refusals. No timing.

| Tag | `--only` | Run name |
|---|---|---|
| x1c | TypeBBR TypeBFF TypeBFH TypeBFR | proof3 |
| x1d | TypeBFS TypeFBB TypeFBF TypeFBH TypeFBS | proof4 |
| x1e | TypeFFB TypeFFF TypeFFR TypeFFS | proof5 |

At the commit introducing `tools/cover11/coverage.py`, command
`tools/cover11/cpu.sh python3 -m cover11.coverage --write --ledger` after
all gates. Publish `graph/cover11/x1-exclusions.json` by 23:00. `keys` is
the **increment** to eval11's historical exclusion. Union then re-close.
`tools/detaxis/registry.py:expand` closes UID (decimal string), body and
symbol in both directions across all releases. Each dispatched shape also
blocks the same `arch|M|N|K|batch` across **every** layout/type, even a
different kernel (`tools/eval10/strata.py:candidate`). An unexecuted table
entry is not exposure of every other problem in its table. The latter
interpretation would confuse reuse of the tuning problem list with
executing the kernel. Proof identities include each problem, not only the
kernel keys. Count mapped keys before shape gates separately from bodies.

**Untimed forecast check.** Rehearse the frozen endpoints on the published
proofs only. Retain `tools/ga3_10/forecast.py:model,references,protected`,
`tools/busyrate9/reduction.py:price` for inline and
`tools/ga3_10/forecast.py:native_post` for unmatched GA2 helpers (verify by
symbol hash, not estimated vector width). Assert no FP8 pressure and exact
Fp = F0 in each arm and delta. No new profile or mechanism. L3 publication
binds the evaluator's plan independently; these proofs never enter L3.

## C7. Price transfer [verified CPU, not a result on L3]

`tools/cover11/cpu.sh python3 -m cover11.price x1a x1b` at the first
commit containing `tools/cover11/price.py` reproduces forecast-row SHA-256
`e91b42e58ab4…` and `4b8357e0883a…`. 78/78 exposed endpoints priced;
Fp and F0 were identical. Of 24 GA2 pairs, 12 had a different helper
symbol for a profiled output and 12 had no profile for their output;
no service extrapolation in either case. `price.py:fallback,check_cell,costs`
checks both operand enums, D width, FP32 scratch width, serialized matrix
instruction and absence of pressure. `tools/graph_origami/backend.py:bind,arguments`
resolves both input types independently. `tools/perfwave9/forecast.py:graph_input,delta`
verifies closure against launch bits and computes 100 × (T − S) / S.
`tools/ga3_10/frontier.py:price` adds the frozen incremental residency
refill to F2 **only** for the F2+GA3 vector element. 18 tests passed.

S6 accepted: cover11 freezes within 45 minutes of L3 registration, even
if PA is still open. No timing labels until every open forecast is closed.
The order is `F0, Fp, F2, F2+GA3, zero`. No Fp8 arm: that would require a
new native guard and an independent calibration, not a coverage transfer.

## C8. FreeSize and Stream-K: incumbent witness first [design]

**Verified.** These populations are not missing dtype aliases. C2 gives
195 FreeSize files (39,033 solutions) and 100 StreamK files (35,373
solutions), zero exact keys in both. In `projects/hipblaslt/tensilelite/`:

* `include/Tensile/FreeSizeLibrary.hpp:79,89,141` has no direct best
  result or top-k ranking; enumeration returns candidates, not evidence
  for any one incumbent. `tensilelite/SolutionLibrary.py:540` attaches
  `FreeSizeMatching`. A candidate list is not a shape → UID mapping.
* `include/Tensile/ExactLogicLibrary.hpp:84,88,294,309` explicitly gates
  `ExperimentalStreamK`. The existing experimental tables are **not** the
  enabled side of a static-incumbent edit. `src/ContractionSolution.cpp:588,622,715`
  distinguishes Stream-K launch arguments, resolved work assignment and
  the ordinary split path. Zero GSU in a file does not authorize GSU=2.

**Admission design.** For FreeSize require an independently supplied
*actual incumbent dispatch* from the unchanged shipped stack: artifact
digest, unmodified problem and strides, selected UID/index and serialized
main/helper launch, workspace, device and root-to-table provenance.
Rebind to the exact image and check the actual row resolves to FreeSize,
not an exact hit or other fallback. Do not rank candidates, synthesize
problem labels from the pool, or invoke Origami to select. If static and
otherwise eligible, apply the same protected S→T GSU edit to that UID;
otherwise refuse with cause. The witness binds a problem, not all shapes
of that kernel. No such trace accompanied this census.

**Different edit for Stream-K.** Start from the active static incumbent,
never an experimental entry. Add the feature, rewire work assignment,
hold tile/DepthU/MFMA/layout fixed and require the derived code image,
GSU interaction, flags/workspace, queue and fix-up launch on the same
parent. Require a separate model and gate for that edit; the L3 static
split contrast does not estimate it. For an incumbent already using
Stream-K, a queue-policy change is a further distinct contrast requiring
a non-experimental dispatch witness. Without those inputs the predicted
delta is **unidentified, not zero**. No held-out rows claimed here.

## C9. X2 source and build contract [before X2 dispatch]

**Claim.** Three more *disjoint* 304-CU dense grid populations can be
bound to serialized solutions without accepting the two swizzled vector
tables. Source counts, not launch claims (`tools/cover11/releases.py:secondary,groups`,
`tools/cover11/test_inventory.py:test_x2_separate_dense_abis`):

| Extension | A/B → D | Files | Solutions | Keys | File × cells |
|---|---|---:|---:|---:|---:|
| X2v | F8N × F8N → BF16/Half, vector AB | 5 | 5,371 | 1,450,691 | 121 |
| X2i | i8 × i8 → i32, no bias | 4 | 4,369 | 1,164,578 | 98 |
| X2g | BF16 × BF16 → BF16, gradient, bias from B | 1 | 4,678 | 143,664 | 23 |

The X2g YAML `gfx942/GridBased/aquavanjaram_Cijk_Ailk_Bjlk_BBS_BH_Bias_BiasSrcB_SAV_UserArgs.yaml:ProblemType`
under C2's root explicitly sets `Gradient: true`, `UseE: false` and
`Activation: false`. Treat this as a gradient/bias output, **not** an E
input. Its reduction and side output must both be verified before pricing.
Vector scales must be nonconstant in the numeric probe. Integer alpha/beta
and in/out widths must match; FP32 bit patterns are not integer scalars.

**Command.** Pin the first commit adding `releases.py:secondary`. After X1
compilation, use the same C3 compiler serially:

```sh
for extension in x2v x2i x2g; do
  tools/cover11/cpu.sh python3 -m cover11.releases --extension "$extension" --build --jobs 7
done
```

**Done.** Report source → built → ABI-bound → blind gate → disjoint draw
separately, including refusals. Require the same frozen models, unit checks
and per-extension pre-timing commitments as X1. Target admission by 04:00
PST on December 18, not acceptance of an unmodeled helper. This contract
does not authorize any timings. Request separate L-style panels for each
successfully gated extension from eval11.

## C10. X1c and held-out admission contract [before dispatch]

**Claim / command / done.** X1c per C6. 25 exposed bodies, 16 files,
13 GA2 and 12 GA3. All 63 normalized packets agree. Jobs SHA-256
`33f4ac399508b7216cca686a51e720a151fe84c4c4159e22d80b85c72c07aa0f`.
Expect 200 checks. CPU rehearsal SHA-256 `2d035517af19…`. No timing.

**L3.** At this commit plus the final X1 proof manifest and eval11's gate
commit, `tools/cover11/cpu.sh python3 -m cover11.admit L3 GATE_SHA --write`.
Before any L3 prediction, require the original raw plan, kernel directory,
repeat IDs, jobs, packets and blind gate. Repack independently with the
device hidden; verify accepted jobs byte-for-byte. Check source → exact
index → serialized launch and re-close the union of the historical
exclusion registry (`c5ca8bf2ddae…`), A (`f702986ac7c1…`) and X1 proofs.
Fail on missing rows or any repeated/seen UID, symbol, ELF body or problem.
Commit the resulting `graph/cover11/l3-admission.json` before publication.
`tools/cover11/admit.py:history,replicas,registration,crosswalk,witness`;
matching evaluator pins in `5a2de7075d4:tools/eval11/registry.py:history,plan`.
24 tests passed. The code expects E1's wire; reconcile any *format* changes
before price publication without relaxing the checks.

## C11. Forecast publication contract [before L3]

**Claim.** Transfer the frozen price ladder, not just the Fp label. E8
(`eea417a340f:notes/codex-eval11.md`) is the scoring contract: 10,000
paired body draws, seed 11003, GA3 Fp minus zero, no post hoc subset.
At `tools/cover11/admit.py:crosswalk` now also reconstruct the A universe
(21,601 entries) and match the evaluator's **joint** closure hash over
old and new kernels, including the diagnostic macro set. 25 tests passed.

**Command.** C10 plus the commit introducing `tools/cover11/forecast.py`,
then the pushed commit containing the full admission as model pin:

```sh
tools/cover11/cpu.sh python3 -m cover11.forecast --check
tools/cover11/cpu.sh python3 -m cover11.forecast L3 --write
orchestration/bin/ptq freeze graph/cover11/held-l3.json
# Commit and push the freeze, forecast, graph record and component manifest.
orchestration/bin/ptq check-frozen graph/cover11/held-l3.json
```

**Done.** Publish within 45 minutes of registration. No missing case or
silent zero; each of the five prices has its own vector entry. Graph
record `graph/edits/codex-cover11-l3-forecast.json` uses the existing v2
edit record, with the fixed method choice by GA mode (not by price),
per-case prediction and path, evidence digests and `measured_delta: null`.
After reveal use a companion record, not a change to the frozen bytes.

**Decoder reproduction.** Direct `tools/ga3_10/replicate.sh --check`
on this tree refused `different E decoder`: the Python namespace selected
today's `eval10.panel` despite the older files on the import path. With
explicit packages in the temporary archive, `tools/cover11/parent.sh`
ran the unmodified prior check successfully: 2,000 L2 rows, L path
`f2f2d1aa58be…`. `tools/cover11/forecast.py:check` verifies identical
backend, graph, constants, refill, profiles, pricing and graph-close code
against `8d626dcf891` (L2), not a claim of identical **transport**.
The current `tools/perfwave9/schedule.py:helpers` allows additional image
roots; `tools/cover11/wire.py` must decode the new ABI rather than the
earlier `eval10.panel` decoder.

**X1c preflight.** `proof3` stopped on KFD ownership / device idle checks,
before any worker wrote a batch. Retry `proof3b` from unchanged C10 jobs
only after HOLD and idle checks, preserving the aborted directory.

## C12. X2v vector scales [contract before dispatch]

**Claim.** An equal-length scale packet is not proof of scalar vs vector
semantics. Bind the serialized `useScaleAB`, descriptor attribute, actual
buffers and an exact numeric witness, with no change to the GSU graph.
`projects/hipblaslt/library/include/hipblaslt/hipblaslt.h:359,432` defines
the outer vector mode, M A-scales and N B-scales. `tools/cover11/vector.patch:outerScale,Problem,Arm`
sets both modes, alternates A between 4 and 2, and B between ½ and ⅛.
Only the repeated axis uses constant scales on each equivalence pattern.
On the exact pattern both axes vary, with products 2, 1, ½, ¼. This
separates scalar broadcast and axis swaps from a correct orientation;
the comparison does not assume that the S and T sums are identical.
This does not model vector traffic as an extra fitted edge. Transfer the
same F0/Fp/F2/refill clocks as C7 and test held out if a panel is supplied.

**Command.** Pin the commit introducing `tools/cover11/vector.patch` plus
the first commit of the unmeasured X2va jobs. C9 sources and C4 checks:

```sh
tools/cover11/cpu.sh tools/cover11/packer.sh x2v
tools/cover11/pool.sh build abi2v
tools/cover11/cpu.sh python3 -m cover11.inventory --only VectorH VectorR --jobs 2
tools/cover11/cpu.sh python3 -m cover11.proof plan x2va --only VectorH VectorR --write
tools/cover11/pool.sh pack abi2v x2va
tools/cover11/cpu.sh python3 -m cover11.proof jobs x2va --write
tools/cover11/pool.sh run abi2v x2va proof6
tools/cover11/pool.sh fetch abi2v x2va proof6
tools/cover11/cpu.sh python3 -m cover11.coverage --extension x2v --write --ledger
```

**Done.** Separate binary pair, `abi2v` (never `abi1`), source SHA-256
`e99f1cbbd52c…` / `b06b385705ed…` agreed on the two build hosts. 26 tests
passed. Require verified release, packer, four checks/arm, exclusions and
verified price support before admitting either triple. Refusals retained.
No held-out selection or timing by the builder.

## C13. S7 / D12 accepted before L3 or any new calibration

**Measured correctness only.** Unchanged X1c jobs ran at `31741e18169`
after idle was re-established. The origin ancestry guard also stopped
two staging attempts while commits were being pushed; neither dispatched.
200/200 checks passed, gate SHA-256 `deb7fb6d6b57…` in
`graph/cover11/x1c-gate.json:rows,run`, ledger `cover11-x1c-gate`.
Cumulative 512/512 checks on 64 texts from 43 files. No timing.

**Claim / command / done.** Extend C11 before L3. Use C11's exact
commands plus this commit. **Primary unchanged**: protected GA3 Fp
(= F0) versus zero, seed 11003. Add declared secondary **Fp-reuse**
minus F0. Hypothesis: the pressure-to-clock relation transfers across
the MFMA input type at equal bytes per padded FLOP. Only this arm uses
`tools/cover11/price.py:pressure,clock`. For each endpoint,

```text
load = 512 * L2_miss_bytes / (2 * tiles * MT0 * MT1 * ceil(K/DU) * DU)
```

Interpolate and clamp the frozen `graph/busyrate9/array-rates.json:profiles`
via `tools/busyrate9/neighbors.py:rates`. Reprice **only** the compute
clock through `tools/busyrate9/held.py:price` on the bound launch. No
native pressure API, helper replacement, service adjustment or refill
on this arm. No refit. L3 method order supersedes C7:
`F0, Fp, F2, F2+GA3, Fp-reuse, zero`. Masked exposed rehearsal on
X1a/b/c succeeds for 128 endpoints; added vector and bill fields change
their hashes, not the C7 formulas. 27 unit tests passed.

**Sequence.** X1 → L3 freeze → exposed FP8 array calibration → L4 → X2.
X2 source builds already queued by C9 may finish; no X2 GPU dispatch
before the S7 priority work. L4 requires a fresh panel excluding L3,
A, prior histories and proofs. Primary fixed independently of L3:
GA3 Fp8 minus F0 (Fp-reuse with only the profile table changed) if the
profile receipt is published **before L4 registration**, otherwise
Fp-reuse minus F0; paired 10,000 body draws, seed 11004, upper endpoint
strictly negative. Retain Fp = F0. L4 arms: F0, Fp, Fp-reuse, Fp8 if
available, F2+GA3, zero. No L3 outcome input used for any arm.

**Calibration proposal.** Separate contract and freeze before any
measurement. Use two synchronized pool GPUs 6 and 7 at 750 W, not an
eight-device neighbor claim. Port `tools/busyrate9/traffic.cpp:mixed,ladder`
to 32×32×16 FNUZ MFMA with 8 accumulators. The four streaming loads are
32 bytes per lane per iteration. One instruction has 2×32×32×16/64 = 512
FLOPs per lane, so pressure is **4 / steps**, not the old **16 / steps**.
Use steps 8, 4, 1 at 0.5, 1, 4 and an FP8 register-reuse control at 0.
Keep fills 76/152/228/304, 15 rotated blocks, 32/1/32 warm/hot/tail,
48 KiB dynamic LDS and the R14 matched-slot refusal rule
(`notes/codex-busyrate9.md:R14`, `tools/busyrate9/traffic.py:mixed`).
Verify machine instructions and occupancy, do not infer either by name.

### X1d before dispatch

C6 command and done test unchanged. Five triples, 20 files, 29 exposed
bodies (17 GA2, 12 GA3); 75 CPU/pool packets match. Expect 232 checks
on GPUs 6–7. Jobs SHA-256: `a98286bba005b6384820ca6347dd970e94e57bf85a4f76f58836054bb527822d`.
## C14. S7.1 and S7.2: FP8 clock contract [before labels]

**Correctness.** X1d at `51e40c8107d` passed 232/232 checks, no
timing. `graph/cover11/x1d-gate.json:rows,run` SHA-256 `a60a380a8540…`,
ledger `cover11-x1d-gate`. Cumulative 744 checks on 93 exposed rows.

**Claim.** Fix the FP8 calibration and both extra arms now. Use the
phase-9 array profiles as a **null prediction**, not an FP8 measurement:
for each knot predict the same GHz vector, hence the fixed-compute
time change 100 × (rate at 76 / rate at fill − 1). The rate hypothesis
and the held-out edit hypothesis differ. A change in the synthetic rate
does not itself prove a better forecast. Load is specified in C13. Fp-reuse
uses the phase-9 profiles and Fp8 is **the identical function** with just
the four measured FP8 vectors substituted (`tools/cover11/price.py:clock,endpoint,methods`).
No regression fit, profile selection, activation threshold, new helper
price or target-label correction. Both call `tools/busyrate9/held.py:price`
with identical F0 inputs except `compute_clocks_ghz`. Fp remains exactly
F0. L4 follows the A/L3 release; no L3 outcome can change the arms or
the conditional primary in C13. For L3/L4, store `100*(T/S-1)` from the
transmitted endpoint cycles exactly (`price.py:deltas`); also check against
the algebraically equivalent phase-9 expression. S7.1/S7.2 accepted.

**Instrument.** C13's fills and knots are mandatory. Port of
`tools/busyrate9/traffic.cpp:mixed,ladder` in `tools/cover11/array.patch`.
The 0 control does eight initial hot/wide operand loads then reuses the
registers; no wide stream in its repeat loop. It is not zero total memory
traffic. Initial CPU codegen at default bounds spilled all four kernels
(216–528 private bytes, 101–355 VGPR spills). **Rejected before use.**
Specify the already required 256-thread, single-resident bound explicitly;
48 KiB dynamic LDS. `tools/cover11/array.py:disassembly` checks the actual
pool executable's gfx942 image: 8/32/64 FP8 MFMAs per loop for 1/4/8
steps, 32 on register reuse, 16/8 total 64-bit load instructions on
streaming/control, no spills, 168/156 VGPRs. Image `fd9556ca3e83…`.
No local launch. No fitting to any GPU timing when correcting the probe.

**Command.** Pin the first commit of `graph/cover11/fp8-array.json` and
its `ptq` registry. Use the unchanged plan in a pushed HEAD snapshot after
the L3 freeze; call that snapshot's full commit `PIN`. The local CPU
replays below require the device mask; the pool commands require a privately
set pool variable. The array runner uses `ptq timed` and
`tools/busyrate9/acquire.py:admission,check,locked`; check HOLD before
staging, after staging and in each lock. Hard deadline 560 s. No other
GPUs, no experimental kernel, no A/L3/L4 labels as inputs.

```sh
tools/cover11/array.sh build
tools/cover11/cpu.sh python3 -m cover11.array design --write
orchestration/bin/ptq freeze graph/cover11/fp8-array.json
# Commit, push, finish L3 freeze. Only after that:
orchestration/bin/ptq check-frozen graph/cover11/fp8-array.json
tools/cover11/array.sh run array1
tools/cover11/array.sh fetch array1
cp ~/pt-data/codex-cover11/array1.jsonl orchestration/ledger/busyrate9-fp8-array.jsonl
tools/cover11/cpu.sh python3 -m cover11.array replay "$PIN" --write
orchestration/bin/ptq freeze graph/cover11/fp8-array-rates.json
```

**Done.** MI300X pair 6–7, 750 W; confirm one resident group per CU,
sentinel wave, bitwise replays, exact instruction stream, binary and HIP
receipts, runtime, SKU, cap, clocks, complete peer windows. GPU 7 runs a
diagnostic solo at pressure 1 first. For a nonpositive conservative overlap
margin or any group rate outside (0, 2.2) GHz, exclude the entire matched
slot, including solo where paired. At least 7/15 admitted slots **per fill
and pressure**, else refuse. Compute each slot's GHz from 0.1 × sum(cycles)
/ sum(ticks), per-GPU median then median across the pair. No adjustment
from the solo. `tools/cover11/array.py:measure,certificate,replay` plus
`tools/busyrate9/meter.py:archive` and `tools/busyrate9/traffic.py:mixed`.
The **only** published FP8 profile file is `graph/cover11/fp8-array-rates.json`,
schema `cover11/fp8-array-rates/1`: `fills`, `pressure_knots`, `profiles`
(`pressure`, `ghz` in fill order), `coverage`, `receipt_sha256` of the
pool ledger, `receipt`, `power_cap_w`, `sku`, `clocks`, `gpus` and audit
data. Aim to publish before L4 registration. No profile if validation fails.

## C15. X1e and source-to-serialized boundary

**Before dispatch.** C6 commands, tag x1e, proof5, four remaining triples.
23 exposed texts (15 GA2, 8 GA3), 16 files, 61 packets matched. Require
184 checks. Jobs SHA-256 `fe68798cb9cefe421ab70d029b10c1632366f05ca833c0cbd4807ff1b08e6704`.
`tools/cover11/cpu.sh python3 -m cover11.price x1e` at `d711bbb93e6`
priced all 46 exposed endpoints, rows SHA-256 `a840222761ca…`.

**Refusal retained.** `tools/cover11/inventory.py:schedule` rejects two
TypeFFR TN indices, 3819 and 3826, at the XCC-group guard (serialized
`workGroupMappingXCCGroup=304`, not the required −1). They serve 3 and 5
keys respectively. They remain in serialized coverage, not in the L3
eligible population. No selection of replacements.

## C16. X1 closed: 20 scalar FNUZ triples, before held-out registration

**Verified CPU.** `tools/cover11/cpu.sh python3 -B -m cover11.coverage --jobs 3`
replays `graph/cover11/x1-exclusions.json` (SHA-256
`3d9a3d8d7ed90c15ab33b05424f136477d65e262b250d2e9109ff5f3ef5ca20c`;
initially `--write --ledger`, kind `cover11-x1-coverage`). The source and
serialized screen gains 79 files, 85,844 solution entries, 23,006,415 keys,
1,937 file × cells. **Combined: 109 of 859 files, 107,445 solution entries,
29,136,463 keys.** This is not executable or forecast coverage. Among the
new tables, 85,842 solutions mapping 23,006,407 keys pass the schedule
screen (C15), before shape, resource, history and gate checks. There are
85,844 distinct UIDs but only 41,343 distinct texts in X1. No multiplication
of the number of independent samples by the number of aliases or keys.

**Measured correctness only.** `graph/cover11/x1{a,b,c,d,e}-gate.json:rows`,
last proof at `1336bed10d5`, 301 bound packets, 116 distinct exposed texts
(69 GA2, 47 GA3), all 79 files touched. All 928 endpoint checks passed;
no timings. `tools/cover11/coverage.py:close,proofs` gives 208 UID exclusions
after closure, 116 symbols, 116 texts, 6 problem signatures. Union with
history and re-close across the combined libraries before L3. This proves
the exposed ABI examples, not general correctness on 23 million keys.

`tools/cover11/cpu.sh python3 -B -m cover11.report x1` reproduces
`graph/edits/codex-cover11-x1-interface.json` and this table. Each triple
had **zero** admitted files/entries at C2. `tools/cover11/cpu.sh
orchestration/bin/ptgate smoke` passed 924 tests across 34 suites.

| Release | A/B/D | Files | Solutions | Exact keys | GA2/GA3 solutions | GA2/GA3 proofs |
|---|---|---:|---:|---:|---:|---:|
| TypeBBB | b8n/b8n/b8n | 4 | 4,369 | 1,164,578 | 4,369/0 | 4/0 |
| TypeBBF | b8n/b8n/f8n | 4 | 4,369 | 1,164,578 | 4,369/0 | 4/0 |
| TypeBBH | b8n/b8n/f16 | 4 | 4,369 | 1,164,578 | 1,429/2,940 | 3/4 |
| TypeBBR | b8n/b8n/bf16 | 4 | 4,369 | 1,164,578 | 1,429/2,940 | 3/4 |
| TypeBBS | b8n/b8n/f32 | 4 | 4,369 | 1,164,578 | 1,429/2,940 | 3/4 |
| TypeBFB | b8n/f8n/b8n | 4 | 4,369 | 1,164,578 | 4,369/0 | 4/0 |
| TypeBFF | b8n/f8n/f8n | 4 | 4,369 | 1,164,578 | 4,369/0 | 4/0 |
| TypeBFH | b8n/f8n/f16 | 4 | 4,369 | 1,164,578 | 1,429/2,940 | 3/4 |
| TypeBFR | b8n/f8n/bf16 | 4 | 4,369 | 1,164,578 | 1,429/2,940 | 3/4 |
| TypeBFS | b8n/f8n/f32 | 4 | 4,369 | 1,164,578 | 1,429/2,940 | 3/4 |
| TypeFBB | f8n/b8n/b8n | 4 | 4,369 | 1,164,578 | 4,369/0 | 4/0 |
| TypeFBF | f8n/b8n/f8n | 4 | 4,369 | 1,164,578 | 4,369/0 | 4/0 |
| TypeFBH | f8n/b8n/f16 | 4 | 4,369 | 1,164,578 | 1,429/2,940 | 3/4 |
| TypeFBR | f8n/b8n/bf16 | 3 | 3,370 | 879,268 | 1,429/1,941 | 3/3 |
| TypeFBS | f8n/b8n/f32 | 4 | 4,369 | 1,164,578 | 1,429/2,940 | 3/4 |
| TypeFFB | f8n/f8n/b8n | 4 | 4,369 | 1,164,578 | 4,369/0 | 4/0 |
| TypeFFF | f8n/f8n/f8n | 4 | 4,369 | 1,164,579 | 4,369/0 | 4/0 |
| TypeFFR | f8n/f8n/bf16 | 4 | 3,832 | 1,164,742 | 1,440/2,390 | 4/4 |
| TypeFFS | f8n/f8n/f32 | 4 | 4,369 | 1,164,578 | 1,429/2,940 | 3/4 |
| TypeH | f8n/f8n/f16 | 4 | 4,369 | 1,164,578 | 1,429/2,940 | 3/4 |

## C17. L4 contract and serialization [before either L3 or L4 forecast]

**Claim.** The pressure-clock transfer experiment is conditional only on
an exposed calibration arriving before registration. D12/D13, E12 and
E13 (`388d1e084a0:notes/codex-eval11.md`), not L3 error, fix this test:
GA3 Fp8 minus F0 if calibrated, Fp-reuse minus F0 otherwise. Body-paired
absolute log-ratio error, seed 11004, 10,000 draws, upper 95% endpoint
strictly below zero. Fp stays F0. Preserve F2+GA3 and zero. Methods are
`d711bbb93e6:tools/cover11/price.py:methods,clock,endpoint` byte for byte.
Nothing here opens the native FP8 pressure gate.

**Command.** Use the commit introducing this section, then C14 receipt
and the pushed L4 admission as model pin. After the two E12 disclosures,
on eval11's fresh, jointly disjoint registered plan and blind gate:

```sh
tools/cover11/cpu.sh python3 -B -m cover11.admit L4 GATE_SHA --write
# Commit and push admission. Then:
tools/cover11/cpu.sh python3 -B -m cover11.forecast L4 --write
orchestration/bin/ptq freeze graph/cover11/held-l4.json
# Commit and push forecast and registry. Then:
orchestration/bin/ptq check-frozen graph/cover11/held-l4.json
```

**Done.** Same C10/C11 gates within 45 min, plus the L3 plan and gate in
the closed exposure registry. `tools/cover11/admit.py:history,primary`
checks predecessor hashes and fixes the test. `tools/cover11/forecast.py:calibration`
checks the C14 definition, profile and receipt with array replay. It
accepts no profile on L3. All 32 masked focused tests passed. No timing.

## C18. X2 CPU preflight and X2i contract [not admission]

The C9 builds finished on the CPU while the evaluator prepared L3. No
pool gate or X2 draw yet: the C14 probe and L4 take priority. X1 still
uses `abi1`, and its excluded cases have not changed. The following are
**exposed** verification inputs, not held-out selections. Never put these
UIDs or aliases in an evaluation set.

**Verified CPU.** `tools/cover11/inventory.py:index_table,schedule` bound
the five X2v files and the four i8 files. Of 5,371 vector schedules, three
in VectorR TN are refused (indices 4369 and 4371 at the schedule guard,
4370 fixed GSU 5), one key each. 4,369/4,369 i8 entries pass the schedule
guard. No schedule pass is a timing or a result on all its mapped keys.
The C12 masked pack produced 19 X2va packets for eight bodies. C7 backend
rehearsal `tools/cover11/cpu.sh python3 -B -m cover11.price x2va` priced
all 16 endpoints (row SHA-256 `7705892327a4…`). No eligibility change to
Fp. For X2ia, seven bodies, 17 packets; an initial CPU rehearsal using
`tools/ga3_10/forecast.py:references,native_post` and
`tools/busyrate9/reduction.py:price` returned all 14 endpoints with
4-byte output/workspace. Both still need a byte-identical pool pack,
live verification and exclusion closure. 37 focused masked tests passed.

**Claim.** An i8 × i8 → i32 strict split uses a distinct no-bias ABI.
X2ia `graph/cover11/x2ia-packets.tsv` and the serialized code objects
contradicted the draft 160/180/116-byte assumption: 156/176-byte main
(GA2/GA3), 120-byte post, output/sync pointers at byte 124/132 on GA3.
`tools/cover11/integer.patch:Packet,Arm,generate,compare` and
`tools/cover11/wire.py:validate` require the actual lengths, integer
alpha=1, beta=0 and correct pointer tags. Signed input magnitudes ≤127
and K ≤65,536 give absolute sum ≤1,057,030,144, no i32 overflow. On the
exact even-K pattern complementary factors contribute 2 per product
before row/column multipliers, with a signed count equal to the largest
power of two ≤ K. Require exact output, bitwise equivalence on identical
rows/columns and repeat checks for both arms. No i8 pressure transfer.

**Command.** At the commit introducing this section and the subsequent
published blind jobs, after C17 in pool order (C6 lock protocol):

```sh
tools/cover11/cpu.sh tools/cover11/packer.sh x2i
tools/cover11/cpu.sh python3 -B -m cover11.inventory --only Int8 --jobs 2
tools/cover11/cpu.sh python3 -B -m cover11.proof plan x2ia --only Int8 --write
tools/cover11/pool.sh build abi2i
tools/cover11/pool.sh pack abi2i x2ia
tools/cover11/cpu.sh python3 -B -m cover11.proof jobs x2ia --write
# Commit and push jobs, then:
tools/cover11/pool.sh run abi2i x2ia proof7
tools/cover11/pool.sh fetch abi2i x2ia proof7
tools/cover11/cpu.sh python3 -B -m cover11.coverage --extension x2i --write --ledger
```

**Done.** Require 56/56 untimed checks, no substitutions on failure,
then request a separate evaluator draw. C12 requires 64/64 on X2va.
For both, request strict GSU on GA3 Fp (= F0) vs zero as on L3 and
GA2 F2+GA3 vs F0 and zero. Propose no additional pressure treatment.
Await the registered sampling protocol, not performance labels, for
the cohort names and bootstrap seeds. No X2 panel by the builder.

## C19. L3 registered: prospective screen and independent cross-check

**Verified, no performance labels.** Evaluator registration `45794b4c5bc`
(20:59:44 PST, target 21:15:44 for a shared HOLD, +45 min deadline
21:44:44), jobs `379ddae1a2d`. `graph/eval11/l3-screen.json:reasons,files`
at that pin: 5,286,485 of 23,006,415 exact keys survive the **joint**
screen, covering 1,683 of 1,937 file × macro class × problem size cells.
The fixed draw touches 1,593 of these cells, all 79 files, 20 triples,
500 bodies per GA × split direction, 200 repeat IDs. No reweighting by
key count. Independent masked preflight on the published inputs with
`tools/cover11/proof.py:cpu_pack`, `wire.py:bind,receipt` matched 5,000
launches, SHA-256 `eac15630cd126cd5ec414b712893d4445bd14a5c90e4ac9c1f3a5844b1b67d7c`.
`tools/cover11/admit.py:crosswalk` matched the exact incumbents and joint
closure (`ac4b10fd1c5d…`): zero hits on 22,297 UID, 12,215 symbol, 11,435
text and 11,238 problem exclusions. No inference yet from the screen.

**Command and done.** C10/C11 remain binding. At this implementation
commit plus the pushed gate, also compare the evaluator's source, eligible
and selected counts with the complete row × stratum projection. Only
after P7 release and public scoring, bind each observation to the frozen
prediction, published commitment and recompute the predeclared paired
contrasts with `tools/eval10/score.py:describe,paired,contrast_test`.
Preserve the original graph forecast and write a separate observed edit.
39 masked tests passed, including synthetic identity/coverage corruption.

```sh
tools/cover11/cpu.sh python3 -B -m cover11.footprint L3 --write --ledger
# Only after reveal:
tools/cover11/cpu.sh python3 -B -m cover11.results L3 PUBLIC_SCORE_PIN --write --ledger
```

Replace L3 by the next admitted panel name for subsequent draws. The
first command reads no labels; the second is retrospective only.

## C20. Accept E16 for X2v L5 and X2i L6 [before first-wave reveal]

**Claim.** `35ba22adb59:notes/codex-eval11.md:E16` accepted. No PA or
extrapolated pressure on either panel. Fixed methods F0, Fp (= F0), F2,
F2+GA3, zero. GA3 Fp minus zero primary; GA2 F2+GA3 minus F0, Fp and
zero secondary. No pooled claim or backfill, no substitution. File-first,
direction-balanced evaluator draw of up to 2,000 disjoint bodies per
panel. L5 draw/paired seeds 9421105/11005; L6 9421106/11006. 10,000
body draws; upper 95% endpoint strictly below zero. Empty cells untested.

**Command.** Frozen price definition in this commit:
`tools/cover11/cpu.sh python3 -B -m cover11.secondary x2va x2ia`.
Same C12/C18 proof commands. For L5 and L6 separately after E16 gate
and the implementation pin for registry plumbing: C10–11 admission,
forecast, freeze, push and check commands replacing the panel name and
file stem, then C19 disclosure checks. `tools/cover11/secondary.py:prices,endpoint`
reuses the serialized strict controls and F0/Fp/F2/refill ladder, without
calling either pressure transfer. No refit from L3 or L4.

**Done.** CPU rehearsal on exposed bodies: X2va all 16 endpoints priced,
row SHA-256 `972333ff69f6…` without Fp-reuse; X2ia 14/14, `d72740377a24…`.
Before each registration require X1, all prior admissions and exposed
proofs closed jointly, case and packet gates as on L3. Within 45 minutes
of registration publish every prediction; preserve every refusal if any
stage cannot be satisfied. No live X2 claim here. A possible X2g L7
needs a separate side-output and workspace contract.

## C21. L3 blind admission [before price and timing]

`c2e16dd9e70:graph/eval11/l3-gate.json:rows,run` and C10 audit at
`e5dd3c8d664` pass: 16,000/16,000 checks on 2,000 bodies; no timed
observations, no drops. `graph/cover11/l3-admission.json` SHA-256
`a36ac494000e52082136e1381388371195a750bae4b9ba26e888b5f6904ce6cc`.
GA2 500 1→2 and 500 2→1; GA3 500 1→2 and 368/81/51 2/4/8→1. C19
`graph/cover11/l3-footprint.json` (`3e141d0d5347…`) confirms those
counts and reports the dtype, layout, tile and size breakdown in the
ledger, `cover11-l3-footprint`. Registration push at 20:59:54 (commit
20:59:44) makes 21:44:54 the external deadline. Freeze at the C11 command
using this admission commit. C14 clock probe remains unmeasured.

## C22. L3 frozen forecasts [before any L3 timing or profile]

Model pin `b1bd888385e`, C11 commands. `graph/cover11/held-l3.json`
SHA-256 `bf4ab557d27bd7b70723886a23aec859e22d896645fa9c4b4f50d31f3057f88e`,
components `graph/cover11/l3-components.jsonl` (`0a09824b0aed…`),
`graph/edits/codex-cover11-l3-forecast.json` (`e75e05da3c6d…`). All
2,000 predictions reproduce exactly from the transmitted S and T cycles;
Fp=F0 on all 4,000 endpoints. The SHA-256 of the canonical case → arm
digest map is `b46818ae0df33e034470935ab0d63a7f8f20b338ff2f9ecf8edaae97cc0b412e`,
matching `c2e16dd9e70:notes/codex-eval11.md:E17`.

**Predicted only.** Median GA3 Fp delta +53.5111% (45/1,000 predicted
gains), Fp-reuse +45.0598% (51 gains). GA2 F2+GA3 +45.2330% (10 gains);
701 unprofiled outputs, 299 mismatched helper symbols, all on the frozen
native post fallback. Percent is `100*(T/S−1)`, positive slower. No
selection or inference of benefit from the medians; the registered tests
concern paired prediction errors, not a change to dispatch.

## C23. FP8 exposed array calibration [measured, no held-out labels]

S9 and S9.1 acknowledged. The observed sequence differed from the
anticipated single HOLD: HOLD present at the 21:10:42 PST preflight,
then clear and lanes 6–7 available at 21:11:14. C14 ran in that first
verified gap after the L3 push, **before** the 21:12:00 S9.1 message,
with the three HOLD checks, both exclusive locks, no X2 gate and no
re-runs. The pool clock was ~52 s behind local time. Checked it was
past the snapshot commit before starting, not by editing timestamps.
`7ba41fb4d25` is the pushed L3 freeze and C14 run pin. L3 replay at
this pin reproduced all C22 hashes byte for byte. The probe did not
inform any L3 endpoint. `e45d7ea9a16:graph/eval11/l3-release.json:peers`
binds the forecasts before evaluator timing.

**Measurement.** `orchestration/ledger/busyrate9-fp8-array.jsonl` rows
1–10, SHA-256 `8dd5eeab1627870a20734e28af11feeaf1509336667dea47e3e77e1e7ef917cb`.
MI300X, gfx942, SKU `M3000100`, cap 750 W. C14 program, HIP image and
clock metadata in the receipt. 17.588063 s; post-use 0 on both lanes.
Full replay `tools/cover11/cpu.sh python3 -B -m cover11.array replay
7ba41fb4d256643649c7d3005bfc46925e6add8b` verified the sole profile
`graph/cover11/fp8-array-rates.json` SHA-256
`1c4fc138dbaee20dcce165438159cd087feb07fade6a2e9b477c4b2e32aa9c4b`.
`graph/edits/codex-cover11-fp8-array.json` records the graph comparison.

| Pressure | 76 groups GHz | 152 | 228 | 304 | Complete slots /15 by fill |
|---:|---:|---:|---:|---:|---|
| 0 | 2.04892 | 1.67828 | 1.44978 | 1.25834 | 15/14/15/15 |
| 0.5 | 1.97155 | 1.57007 | 1.28786 | 1.02449 | 15/15/15/15 |
| 1 | 1.88201 | 1.43264 | 1.14491 | 0.91018 | 15/15/14/15 |
| 4 | 2.08301 | 1.72551 | 1.32676 | 1.15087 | 15/15/15/15 |

**Interpretation limited to the probe.** At 304 groups, observed clocks
relative to `graph/cover11/fp8-array.json:design.predicted` at increasing
pressures are −32.24%, −20.52%, −24.28%, +6.23%. A single global scale
factor would miss the change of sign. These are not GEMM speedups. The
non-monotone table stands as measured, including the register-reuse
control. Its forecast value is tested on L4 by E13, not on this probe.
CPU replays continue to mask the device even after S9 restored local
availability under the lock. Forty masked unit tests passed.

## C24. Vector and integer blind admission [before first live gate]

S9/D15 moves X2 live gates to the first available window after C23, not
after L4. No change to E16 prices. Pool packers under `ptpool.sh nogpu`
agreed with the C18 CPU packets byte for byte. X2va `abi2v` 19 packets,
jobs SHA-256 `9740b885b31630e825d86321d695006ee3ce8b19424086a179448399cd00d36d`;
X2ia `abi2i` 17 packets, `f93ff2442d22b8df3cd0254fd4ee986b0c6d45751cb420945c82f269da59439e`.
Run C12 and C18 at this commit, serially on locked GPUs 6–7, no HOLD,
560 s maximum per chunk, 64 and 56 checks required. No timing.

## C25. X2v and X2i closed [correctness and census, not speed]

**Measured.** `f766d22a8c3` was on origin before the two runs.
`graph/cover11/x2va-gate.json:rows,run` SHA-256 `38f75a69ef5b…`,
64/64 checks passed (3 GA2, 5 GA3). `graph/cover11/x2ia-gate.json:rows,run`
`55e785115e1a…`, 56/56 (3 GA2, 4 GA3). Pool MI300X, 750 W, no timing,
no replacements. C23 controller remains unchanged. Masked smoke: 933
tests across 34 suites, no failures.

**Verified.** C12/C18 coverage commands and `tools/cover11/cpu.sh
python3 -B -m cover11.report x2v --previous x1` (for x2i use
`x2i --previous x1 x2v`). Same exclusions protocol as C16. All three
triples were refused at C2. Ledger `cover11-{x2v,x2i}-coverage` and
`cover11-{x2va,x2ia}-gate`; guards `graph/edits/codex-cover11-{x2v,x2i}-interface.json`.

| Release | A/B/D | Files | Solutions | Exact keys | GA2/GA3 solutions | GA2/GA3 proofs |
|---|---|---:|---:|---:|---:|---:|
| VectorH | f8n/f8n/f16 | 1 | 999 | 285,310 | 0/999 | 0/1 |
| VectorR | f8n/f8n/bf16 | 4 | 4,372 | 1,165,381 | 1,429/2,940 | 3/4 |
| Int8 | i8/i8/i32 | 4 | 4,369 | 1,164,578 | 1,429/2,940 | 3/4 |

X2v: 2,538 distinct ELF texts; 5,368 schedules mapping 1,450,688 keys
before problem filters. X2i: 2,089 distinct texts; 4,369 schedules mapping
1,164,578 keys. **Combined source screen** L + X1 + X2v + X2i now
118 files / 117,185 solution entries / 31,751,732 keys, not a claim of
timing coverage. Individual exclusions to merge with history and re-close:

* `graph/cover11/x2v-exclusions.json` SHA-256
  `cd0ee4621edf81ca8ebc1e5e71609e38a6b35625bca46eac17cf743ccc55f0fa`:
  16 UIDs, 8 texts, 8 symbols, 5 problems.
* `graph/cover11/x2i-exclusions.json` SHA-256
  `08e62d1571c9a20b35a6388170ae55c1fe8bb4680e4b02e27e2d9cc3de27b98b`:
  13 UIDs, 7 texts, 7 symbols, 5 problems. These sets need not be disjoint.

## C26. L3 disclosed [measured, no refit]

`tools/cover11/cpu.sh python3 -B -m cover11.results L3 5ec85535795`
reproduces `graph/edits/codex-cover11-l3-observed.json:measured_delta`
(`cb11d0c8cf30…`; ledger `cover11-l3-observed`). It binds all 2,000
first passes to C22, release `e45d7ea9a16`, commitment `1135430426a`,
and public labels `7e1348a78f2d…`. E18 (`5ec85535795:notes/codex-eval11.md`)
records the later, clock-corrected 21:12:14.683–14.882 PST first batch,
141.84 s suite, 13.50% zero-busy samples and the 200 noise repeats on
the eight 750 W MI300X devices. No repeat pooling or dropping unresolved
cases from the error or rank calculation.

| Mode, method | Bodies | Median absolute log error | Difference vs zero [paired 95%] | Spearman | Resolved signs correct | Predicted gains won |
|---|---:|---:|---|---:|---:|---:|
| GA3 Fp (= F0) | 1,000 | .16464 | −.18053 [−.20011, −.16613] | .8565 | 887/975 | 23/45 |
| GA2 F2+GA3 | 1,000 | .22697 | −.08544 [−.09676, −.06959] | .5869 | 873/973 | 4/10 |

**GA3 passes against zero.** This tests a split price, not the value
of pressure: Fp is F0 exactly. Secondary GA3 Fp-reuse − F0 was −.02410
[−.03294, −.01544]. GA2 F2+GA3 − F0 was −.02228 [−.02776, −.01477].
These are differences of medians, not percent improvements in latency.
No S9.4 cell passed (`5ec85535795:graph/eval11/l3-score.json:cells`).
Keep the incumbent. C22's forecast and graph record are unchanged.

## C27. S10/D16–17: second-wave contract [before registration]

**Claim.** C14/C17 and C20 stand. For L4 expose the already-computed
F2 on **every** endpoint in addition to all C17 arms. Read it directly
from `tools/ga3_10/factorial.py:factorial`'s `bill.f2.total`, not by
subtracting a rounded increment. Check F2 plus the same endpoint's
refill cycles equals F2+GA3 exactly. Preserve all six C17 projections,
their order relative to one another and the pinned `d711bbb93e6`
`tools/cover11/price.py`. D12 primary GA3 Fp8 − F0, GA3 secondaries
Fp-reuse − F0 and Fp8 − Fp-reuse, GA2 by direction Fp8 − F0 and
Fp-reuse − F0. L5 and L6 use `e5dd3c8d664:tools/cover11/secondary.py`
unaltered, GA3 Fp − zero primary. Skip the optional i8 probe: building,
verifying and publishing a new calibrated arm would compete with the
joint registration window. No PA, no redefinition of a price from L3.

**Command / done.** C17, C19 commands for L4, L5, L6 in order (substitute
lowercase stems in artifact paths). Use the pushed joint plumbing commit
and subsequent admission pin. Independently check all panels, including
predecessor and exposed aliases, exact key, launch, blind and repetition
checks. Commit and push the three freezes within one 45-minute window.
No outcome access before P7. After the freeze, size the unkeyed selectors
on CPU, including the separate experimental directory (S10). X2g is
not in this draw; the partial gradient pack experiment is kept separately
in the session data directory until the side-output contract is complete.

## C28. Joint registration and CPU safeguards [before forecast]

**Verified.** E20/E21, `30de240805a` and `21be7868633`: L4 2,000,
L5 2,000 and L6 1,893 registered at 21:27 PST. Use 22:12 PST as a
conservative deadline. No completion of the short draw from elsewhere.
`tools/cover11/admit.py:exclusions,history,crosswalk,registration`
checks all seven proof gates, their three alias manifests at `8e5efbf466e`,
L3 plan + gate and all earlier same-wave plans at the joint registration
commit. Re-expand the union over all 117,185 old and typed entries. Check
the exact witness only within the registered release; compare the packets
to both registration and gate. No timing labels used for these checks.

`tools/cover11/forecast.py:calibration,project_f2,document` implements
C27. Masked CPU rehearsal of C14 with C23 on the **18 exposed X1a**
rows gives seven methods, rows SHA-256 `99cd2c37a8da…`. Price files
`price.py` and `secondary.py` unchanged. 44 masked tests and Ruff passed.
`tools/cover11/cpu.sh python3 -B -m cover11.admit L3 c2e16dd9e70`
matched the C21 digest. `tools/cover11/cpu.sh tools/cover11/replay.sh L3`
reproduced the three C22 files byte-for-byte from the first publication's
Git export (and the immutable local build products). Use the same replay
command for each subsequent published panel. No model changes to L3.

## C29. Independent preflight and X2g proposal [before any wave-two price]

**Verified, no labels.** At `5ac3036e80d`, C28's checks on the E21
registration itself matched all 13,792 local packets and recovered all
5,893 exact witnesses, with zero intersections on all four axes. The
SHA-256s of the canonical ID → bound-arm digests (C22 convention) are:

| Panel | Digest | Excluded UID / symbol / text / problem |
|---|---|---|
| L4 | `875e7aec8e444b55f76811a6ef1b3041f53adf8fab4a8d6aeb4ff14d7e024ff7` | 27,241 / 14,231 / 13,451 / 13,238 |
| L5 | `214cfc68ce24e151ecc0dd35c7fada9ce7b39148b5d9999f002b42f72ce0acda` | 32,037 / 16,231 / 15,451 / 15,238 |
| L6 | `dcbcdf4307df4f479a39c568d3237cf1ac160aeb7b1057cec9497a74df6ccbf5` | 36,284 / 18,231 / 17,451 / 17,238 |

These checks are repeated on the published blind gates by C17. E21's
push fixes the exact deadline at 22:12:16 PST. Masked smoke at C28:
937 passes in 34 suites, 137 s. With `tools/cover11/results.py:bind,comparisons,compare`
checking both endpoint split counts, direction-specific paired draws and
the full per-direction gain denominator, 45 focused tests pass; C26
still replays byte for byte. The C19 command stays embargoed on L4–6.

**Request to steering and eval11, separate from L4–6.** The C9 GradB
release warrants a small X2g pilot after S10. All 4,678 serialized
entries are GA2. In the private CPU preflight, 1,087 specify GSU=1,
of which 619 admit the existing schedule plus a 160-byte BF16 main,
zero cache hints, bias source B, four-byte bias scratch and 16×16×16
MFMA. Rough supply after E21: 386 distinct texts before proof exclusion
and any final draw. This is **not** a registration or executable coverage.
The private test index is `~/pt-data/codex-cover11/index/GradB` produced
with the C27 draft; recheck and publish the counts with the X2g adapter
if proceeding. `projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:6135–6148`
requires the split bias scratch in addition to the padded partial tile
storage. The control is `HIPBLASLT_EPILOGUE_BGRADB`, not an auxiliary
input (`projects/hipblaslt/library/include/hipblaslt/hipblaslt.h:155`).

**Proposed claim / command / done.** E16 L7, one-file GA2 **1→2 only**,
seed 9421107 for the draw and 11007 for 10,000 paired body draws. Primary
F2+GA3 − Fp on all first passes, upper 95% endpoint < 0; secondary − F0
and − zero. GA3 untested. BF16 uses the actual frozen Fp path, not the
FP8 or i8 fallback. F2 uses the native post path if the helper identity
does not match, with no dedicated price for this side output. Only after
both outputs pass the exact and repeat checks and E21 is closed, request
one E20-style evaluator draw with all previous registrations and aliases
excluded. First publish the untimed packer, proof commands and gates as
in C18; then C17/C19 with L7 in place of L4, within +45 min of any such
registration. No timing by the builder; this proposal does not change
the three open forecasts or the scope of the CPU-only selector census.

## C30. L4 blind admission [before forecast]

E23 `50feec487bd:graph/eval11/l4-gate.json` (`1ae0d8a83bb3…`) passes:
16,000/16,000 checks, no timing. C17 and C19 at `d96dffa298e` bind
`graph/cover11/l4-admission.json` (`2fc63dacdb78…`) and
`graph/cover11/l4-footprint.json` (`df9ba8bd69d6…`, ledger
`cover11-l4-footprint`): 4,091,665 of 23,006,415 exact keys eligible,
1,561 of 1,662 eligible cells sampled, all 79 files. Four GA × direction
cells of 500 each. C29 arm-map digest matches E23. Use this commit for
the L4 price, unchanged C14 definitions and D16 projection.

## C31. L4 frozen [predicted only, P7 open]

C17 command, C30 pin `08870794d77`. `graph/cover11/held-l4.json`
SHA-256 `edb22ff71fb649ffcb76d5003754268b79f441770b91970fdad035803e370da4`,
`graph/cover11/l4-components.jsonl` `2865fcf4e7ff…`,
`graph/edits/codex-cover11-l4-forecast.json` `8233ed117d06…`.
`21be7868633:tools/eval11/release.py:project` passed with the E23
binding: 2,000 rows, all seven methods, no refusals. Every endpoint
matches Fp = F0. Median predicted deltas on GA3 in Fp, Fp-reuse, Fp8
order: +55.3565%, +47.1938%, +45.5493%; 36, 38, 40 predicted gains.
GA2 F2+GA3 +54.8938%, 14 gains (770 unprofiled outputs, 230 different
helpers, native post retained). C27 tests concern **forecast error**,
not speedup or a choice among these methods per incumbent.

## C32. L5 blind admission and source residuals [before forecast]

E25 `48a0925a815:graph/eval11/l5-gate.json` (`7377b9a1d27e…`) and
C17/C19 pass: 16,000/16,000 checks, no timings, 4,514 launches.
`graph/cover11/l5-admission.json` (`ab0a9c641428…`),
`graph/cover11/l5-footprint.json` (`ec9cb8abf589…`, ledger
`cover11-l5-footprint`): 328,355/1,450,691 eligible keys, 106/106
eligible cells drawn in five files, GA2 464 adds + 50 removals, GA3
1,024 + 462. Use this commit for the E16 L5 price. E25 also accepted
C31 (release `600834d30c9a…`); the C28 L4 replay matched all three
files. E25 supports C29 conditional on steering and two-output gates.

**Source reconciliation, not new admissions.** Run `tools/cover11/cpu.sh
python3 -B -m cover11.residual` to reproduce `graph/cover11/e21-residual.json`
(`ab597b2b141d…`, ledger `cover11-e21-residual`). E21 cut the first
type refusal from 226 files to 138, 130,706 to 35,122 solutions and
25,963,712 to 342,028 keys. The separate auxiliary bucket is unchanged
at 36 files, 4,763 solutions, 143,804 keys. `tools/cover11/residual.py:category,residual`
partitions the remaining files, rechecking source digests. Counts by
remaining **type** class, in files / solutions / keys:

| Source class | Files | Solutions | Exact keys |
|---|---:|---:|---:|
| Grid, explicit mixed storage = MAC | 1 | 1,001 | 285,319 |
| Grid, complex | 18 | 21,128 | 41,913 |
| Grid, double | 4 | 10,331 | 11,413 |
| Grid, amax | 33 | 253 | 326 |
| Other typed Grid | 46 | 719 | 1,222 |
| Equality | 36 | 1,690 | 1,835 |

**Correction to C3.** `tools/cover11/releases.py:classify` rejected
the TypeFBR TN source by testing `DataType == DataTypeA`. That test
does **not** establish conversion: `gfx942/GridBased/aquavanjaram_Cijk_Alik_Bljk_F8B8NBS_BH_BiasSB_HAS_SAB_SAV_UserArgs.yaml:ProblemType`
has combined enum 13, A/B storage 11/12 and `MacDataTypeA/B` also
11/12. See `projects/hipblaslt/tensilelite/tensilelite/Contractions.py:ProblemType.FromOriginalState`
and `SolutionStructs/Problem.py:1508–1511` in that package. It deserves
a separate serialized witness, not silent inclusion in either frozen
draw. Likewise, the absence of complex MFMA entries in the gfx942
table (`shared/origami/include/origami/hardware.hpp:456–460`) does not
apply to double. The latter still needs scalar, element and workspace
widths beyond `tools/cover11/inventory.py:types,schedule`.

## C33. L5 frozen [predicted only, P7 open]

C17/C20 at `2fb43a4b64a`. `graph/cover11/held-l5.json` SHA-256
`62f90e8f4203c3eb17ab83379fb43300130118a762bfe8073a6924c01fb055e5`,
`graph/cover11/l5-components.jsonl` `019d6ed85fb4…`,
`graph/edits/codex-cover11-l5-forecast.json` `d9a2123ac6ab…`.
The E21 `release.py:project` check with E23 binding passed on all
2,000 rows. Fp = F0 on 4,000 endpoints. Median predicted GA3 Fp
+75.3504% (33/1,486 gains), GA2 F2+GA3 +65.2505% (8/514 gains,
514 distinct-from-profile helper cases). No pressure transfer.

## C34. L6 blind admission [before forecast]

E26 `fa66efe7cc9:graph/eval11/l6-gate.json` (`f80e0255b753…`):
15,144 checks, no timing slots. C17/C19 at `ad7bc3c4f4a` match 4,278
launches, no alias intersections. `graph/cover11/l6-admission.json`
(`8e9b786cab9f…`) and `graph/cover11/l6-footprint.json` (`ee5e13e8cb29…`,
ledger `cover11-l6-footprint`): 252,239 of 1,164,578 eligible keys,
84/84 eligible cells sampled in four files. GA2 456 additions and 36
removals, GA3 1,036 and 365. Price all 1,893 with E16 at this commit.
E26 also issued L5 receipt `5e5b7bd1100f…`; C28 replay matched L5.

## C35. L6 frozen [predicted only, P7 open]

C17/C20 at `f055c541b12`. `graph/cover11/held-l6.json` SHA-256
`2387fa161de0eef38c58543c92c3546dc847d4eccd72d4caf1a1eacfcd8b2370`,
`graph/cover11/l6-components.jsonl` `8fb9ddcc2725…`,
`graph/edits/codex-cover11-l6-forecast.json` `d7a55e35564e…`.
E21 `release.py:project` with E23 binding matched all 1,893 rows.
Fp = F0 on 3,786 endpoints. Median predicted GA3 Fp +78.0263%
(34/1,401 predicted gains), GA2 F2+GA3 +64.7919% (7/492 gains,
492 unprofiled outputs). This completes the three E21 predictions,
without pressure extrapolation to integer kernels or any refit.

## C36. S10 selector census and phase-12 boundary [verified CPU; design]

**Reproduction.** E28 receipt `b25c445f234:graph/eval11/l6-release.json`
(`54ac31793bab…`) binds C35 `701bd89a9fe`, pushed 21:45:01 PST. C28
L6 replay matched all three files. Independent of pricing, run
`tools/cover11/cpu.sh python3 -B -m cover11.unkeyed` to replay the S10
count (`--write --ledger` on first publication). `tools/cover11/unkeyed.py:inspect,schedules,shape_gate`
rechecks all 311 hashes against C2, reads `LibraryType` and `PerfMetric`
from the contents and rejects a non-null exact or range table. The
ledger entry `cover11-unkeyed`, `graph/cover11/unkeyed.json` (`96e275994309…`)
and `graph/edits/codex-cover11-unkeyed.json` agree. No GPU and **no
additional admitted files**. Counts are entries, not distinct bodies.

| Directory / mode | Selector / metric | Files | Solutions | Keys | Source GSU |
|---|---|---:|---:|---:|---|
| FreeSize, dense | FreeSize / DeviceEfficiency | 156 | 10,312 | 0 | 5,429 × 1; 4,883 × 2–32 |
| FreeSize, grouped | FreeSize / DeviceEfficiency | 39 | 28,721 | 0 | 28,721 × 1 |
| StreamK | Prediction / ExperimentalStreamK | 100 | 35,373 | 0 | 35,373 × 0 |
| Experimental/MLPNet | MLPClassification / ExperimentalMLP | 16 | 3,512 | 0 | 3,512 × 0 |
| **Total** | | **311** | **77,918** | **0** | |

**Verified in the source** (paths below relative to `projects/hipblaslt/tensilelite/`).
`tensilelite/LibraryIO.py:fillSolutionDefaults,parseLibraryLogicData`
uses `DefaultSolution` before global defaults. Using the same
`tensilelite/ExecutionPolicy.py:normalize_execution_policy_with_defaults`
resolves the selectors and restores 34,150 inherited GSU=1 entries in
FreeSize. All 39,033 are `None/StaticGrid`. Of the dense subset, only
33 files / 1,719 entries match L's **source** predicate and another
5 / 2,171 X1 (355 + 2,171 respectively at GSU=1). That is a place to
look for real dispatches, not 3,890 selected kernels. Source GSU is not
a resolved launch (`src/ContractionSolution.cpp:1819`); the X1 adapter's
`tools/cover11/inventory.py:schedule` also excludes fixed GSU > 1.

Both experimental selectors normalize to **StreamK/StaticGrid**,
non-atomic, not DynamicWorkQueue, Hybrid or an ordinary grid. See
`tensilelite/ExecutionPolicy.py:_translate_legacy_streamk_selectors,requiresPartialReduction`.
`SupportUserGSU` is true in 492 Prediction and all 3,512 MLP rows;
the remaining 34,881 explicitly say false. This does **not** legalize
4,004 edits: generator derivation forces GSU=0 and disables the user
override on persistent kernels (`tensilelite/SolutionStructs/Solution.py:3303–3308`).

**Design / decision.** Not a small ABI widening. Retain C8's refusal.
`tensilelite/SolutionLibrary.py:540–556` attaches different selectors:

* **FreeSize:** `include/Tensile/FreeSizeLibrary.hpp:79–111,141–159`
  neither ranks nor returns a default best. Require the unmodified
  application dispatch or persisted incumbent algorithm and full path
  through the serialized library. Check actual problem and preference,
  artifact, predicates, index/UID, ELF text, symbols, workspace and all
  packets. A debug matching tag alone is insufficient (`include/Tensile/ExactLogicLibrary.hpp:334–365`).
  For dense witnesses only, rebind and gate the *same* static strict
  split; grouped witnesses also need the group list/order, user argument
  arrays, offsets, aggregate grid, workspace and checking of every output.
* **Prediction and MLP:** a trace would have to bind the actual selector,
  mode, model, candidate map and final dispatch, not the first YAML row or
  a reranking here. `include/Tensile/PredictionLibrary.hpp:findTopSolutions`
  has a ranking path; `include/Tensile/MLPClassificationLibrary.hpp:131–198`
  maps model outputs through `libraryLogicIndex` and filters candidates.
  `include/Tensile/ContractionProblem.hpp:1261–1273`,
  `include/Tensile/ContractionProblemPredicates.hpp:ExperimentalStreamK,ExperimentalMLP`
  and `include/Tensile/ExactLogicLibrary.hpp:294–311` show why activating
  an experimental mode would change the target population. Neither is a
  control or replacement for the tuned GridBased incumbent.
* **Edit on an active parent:** require its serialized S launch. Generate
  T on that parent with `TileProcessingStrategy=StreamK`, pin the actual
  assignment policy and replace S's K split by partitions, not GSU ×
  partitions. Bind S and T code, resolved worker grid, iteration ranges,
  flags, partials, fixup/reduction and optional queue packets. See
  `src/StreamK.cpp:StreamK::Static::calculateKernelArgs,StreamK::usePerTileSplit`
  and `src/ContractionSolution.cpp:794–822,948–1116`. A witnessed persistent
  S instead needs a distinct policy contrast. Before timing either, extend
  the serializer, bitwise gate and same-parent Origami cost path for those
  launches, close exposure aliases and freeze a separate panel. No such
  witness or counterfactual here: **delta unavailable**, not a prediction
  of zero, and no change to the canonical graph.

## C37. X2g two-output proof contract [before any GPU dispatch]

**Claim, C9/S1 item 6.** On a static BF16 NT GA2 1→2 launch, the side
output is a **column reduction of B** and not input bias. The exact same
library index must write D and B-gradient on both paths. No timings.
This tests representation and correctness only. L7 is a separate C29/E25
request, conditional on steering, proof success and E21 disclosure.

**Verified CPU.** `tools/cover11/inventory.py:types,index_table,schedule,candidate`
and `tools/cover11/wire.py:identity,validate` bind all 4,678 entries to
one source with 143,664 keys and 1,472 ELF symbols. There are 619 eligible
schedules before problem or exposure (3,591 split refusals, 458 cache
hint, 10 matrix/workgroup). `graph/cover11/x2ga-plan.json` records the
two exposed witnesses: first eligible bounded full and partial tile
keys in table order (`tools/cover11/proof.py:specimen,draw`). All six
packets bound, SHA-256 `c9892a7916e7a9c02ef95ccf017c0b7ae223b4d8cf1b1641d65685e3d7553580`.
Masked tests: 66 passed, including 14 in `tools/cover11/test_gradient.py`;
Ruff clean. C36 replay also matched (`96e275994309…`).

**ABI and oracle.** `tools/cover11/gradient.patch:pack.cpp,Packet,Problem,compareBias,Arm`
extends the eval10 harness. Require batch one, no E or activation, B
source, BF16 output type including bias, 160 B main / 120 B PostGSU,
tag 5 at offsets 112 / 24 respectively. S has no scratch; T reserves
the two padded FP32 tile planes plus `8*N` bytes of bias scratch (C29).
For even K let `q` be its largest power of two ≤ K. In units of 1/32,
the exact test uses row/column factors `a=1+i%7`, `b=1+j%5`, with
complementary multipliers 1 and 2 (A doubles on the last `q/2` indices);
B is negative on the first `(K-q)/2`. Each signed product has magnitude
`a*b/512`, giving `D=a*b*q/512` and `dBias=3*b*q/64` exactly. Require
both results at every element, repeatability under changed poison,
finite and nontrivial output, identical D rows/columns where protected
and identical bias entries for identical B columns. Keep the standard
four gate rows per arm but **require both buffers** to pass before
reporting the combined status. Repeat equality is tested per element,
not by comparing combined hashes alone.

**Command.** Pin the commit introducing `tools/cover11/gradient.patch`
after `88614f6173c`; C9 already built GradB. Locally mask as above;
pool command environment per C6. Compile and pack with `ptpool.sh nogpu`.

```sh
tools/cover11/cpu.sh tools/cover11/packer.sh x2g
tools/cover11/cpu.sh python3 -B -m cover11.inventory --only GradB
tools/cover11/cpu.sh python3 -B -m cover11.proof plan x2ga --only GradB --write
tools/cover11/pool.sh build abi2g
tools/cover11/pool.sh pack abi2g x2ga
tools/cover11/cpu.sh python3 -B -m cover11.proof jobs x2ga --write
```

**Done.** Commit and push jobs and their digest before live verification.
Only after HOLD lifts, on free devices 6–7 with C6 metadata, use
`tools/cover11/pool.sh run abi2g x2ga x2gacheck` and the same with
`fetch` at that jobs pin. Require all 16 compound checks and matching
launches. No silent case removal; report a refusal on failure. On success,
run `tools/cover11/cpu.sh python3 -B -m cover11.coverage --extension x2g --write --ledger`
and `tools/cover11/cpu.sh python3 -B -m cover11.report x2g --previous x1 x2v x2i --write`.
Publish full exclusions and the guard by 04:00 PST. No held-out dispatch
by the builder.

## C38. B-gradient blind job binding [before the gate]

C37 at `64b32a1fe5b` on the primary pool, no GPU. The CPU pack and the
pool pack are identical. `graph/cover11/x2ga-jobs.json:build,jobs` SHA-256
`ea57e9bc875f2873489bbca013b75264d3f4f0cb7f81d477986f0dc79e0fad73`
binds both commands and the binary set (`tools/cover11/wire.py:receipt`).
Run C37's `x2gacheck` from this commit only. Two distinct texts, four
arms, 16 expected checks of both outputs. No timings or L7 registration.

## C39. X2g proofs and exclusion release [correctness only]

**Measured.** C37 commands at `a933661344d`, after the HOLD, primary
MI300X pool 6–7 via per-device locks. `graph/cover11/x2ga-gate.json:run,device,batches,rows`
(`268f3082c0e2…`): SKU M3000100, 750 W, 304 CUs, runtime/driver
70226015, 2,100,000 kHz device clock field; before/after clock samples
in the receipt. Both full and partial tiles, S and T, **16/16** compound
checks passed. No timing. Combined with C16 and C25: 133 exposed cases,
1,064 checks. This is not a statement about all bias gradients.

**Verified.** `graph/cover11/x2g-exclusions.json` SHA-256
`6a3a7ca35a710260d9cb22f6046f6d164a801f2c7fa416180e884138f7d9bbee`
(`cover11-x2g-coverage`) closes two witnesses to 4 UIDs, 2 symbols,
2 texts and 2 problems. All 4,678 UIDs resolve to 1,472 symbols but
only 1,466 distinct texts. Schedule guard: 619 GA2 entries covering
97,518 keys before problem and exposure checks. 32,224 keys refused at
the split guard, 13,616 for cache hints and 306 for matrix/workgroup.
`graph/edits/codex-cover11-x2g-interface.json` (`cbf4cfc1e080…`):
**+1 file / 4,678 entries / 143,664 keys** at the source and serialized
gate. Combined **119 files / 121,863 entries / 31,895,396 keys**.
The auxiliary refusal bucket falls from C32's 36 / 4,763 / 143,804
to 35 / 85 / 140. C32 remains the E21 snapshot. The C9 selection,
packet and oracle code is pinned by C37 and C38.

**Request to steering and eval11.** Both-output precondition met. Use
this commit for the C29/E25 L7 release inputs, `--extension x2g`,
`abi2g`, separate draw, all earlier exposures plus all four proof
manifests and alias closure. Only after steering approval and full
E21 disclosure. F2 retains native post on a different helper; no
gradient-specific fit. First publish admission and price separately as
for L6, within +45 min. The E21 protocol and forecasts stay frozen.

## C40. Proposed L7 price definition [before E21 score replay or L7 draw]

**Verified, exposed only.** C39 release `c9ac5a9fdf8`, price pin the
first commit adding `tools/cover11/gradient.py`. No change to the C14
and E16 definitions. `tools/cover11/cpu.sh python3 -B -m cover11.gradient`
binds all six C37 packets, row hash `6ecb2151e88d…`, component hash
`fc35f5ab6ae8…`. Both helpers differ from the profiled set. All four
endpoints have **zero** L2 miss pressure, not an unsupported dtype.
`tools/cover11/test_gradient.py:test_bf16_preserves_pressure_and_native_post_before_refill`
also checks a nonzero-pressure projection. 67 masked tests pass.

**Claim / command / done.** C29 as proposed: price **all** registered
BF16 GA2 1→2 rows with `tools/ga3_10/forecast.py:references,endpoint`.
`tools/cover11/gradient.py:prices,project` transmits F0, Fp (actual
frozen BF16 pressure), F2 (= Fp on `different_helper`), F2+GA3 (the
frozen resident refill), zero. No separate time for reducing or storing
the bias gradient. Thus the primary F2+GA3 − Fp tests **only refill**,
not a new helper model. Fp need not equal F0. If no refill is exposed,
identical forecasts do not pass. No retuning, fitted constants, fallback
to FP8 calibration or pruning. If approved, bind this source digest to
the C17 admission → publication → evaluator receipt procedure with L7,
then C19 replay after P7. L7 is not open at this checkpoint.

## C41. L4–L6 held-out scores [measured; no refit]

**Result.** All three preregistered GA3 tests pass. The FP8 pressure
clock improves the scalar FP8 **forecast** on both split directions.
The vector and integer tests establish transfer of the original split
price, not pressure. **No S9.4 cell qualifies for enablement.** In
particular, on GA2 in L5 and L6, the price gets over 98% of resolved
signs right but **none of its 15 predicted gains win**. Predicting a
slowdown well is not evidence that we can enable an edit safely.

**Reproduction.** At C40 `d90d1e612ca`, on CPU with HIP masked:

```sh
for panel in L4 L5 L6; do
  tools/cover11/cpu.sh python3 -B -m cover11.results "$panel" b05982c6137
done
```

`tools/cover11/results.py:load,bind,comparisons,compare` validates P7
against separate public commitments `bf4c086f209`, `a49009750c2`,
`e184173cf31`, checks every frozen vector and identity and reproduces
the paired 10,000-body-bootstrap scores (seeds 11004, 11005, 11006).
First passes only; no removal of unresolved cases from rank or error.
`graph/edits/codex-cover11-l{4,5,6}-observed.json:measured_delta` hashes
`79be8d9d77dc…`, `b96e638926f0…`, `76f4bc7cfb6a…` (same-named ledger
kinds without `codex-`; first publication `--write --ledger`) retain the
pre-timing graph, each prediction, observed `100*(T/S−1)` and evidence
digests. C31/C33/C35 files remain unchanged. The single eight-device
750 W MI300X run was the evaluator's, not a builder remeasurement.
`b05982c6137:notes/codex-eval11.md:E29` and `graph/eval11/l{4,5,6}-trace.json:windows,device,ledger`
at that pin document chronology, clocks and accounting. 593 noise repeats
separate from the 5,893 first passes; 5,806 resolved. The three suites
took 326.35 s total with 14.13% duration-weighted zero-busy samples.

Differences below are **candidate minus comparator median absolute
log-ratio error**, with paired 95% intervals. Negative favors the
candidate. Sign accuracy uses resolved cases only. Gain precision counts
every negative forecast, even if unresolved. No reweighting by traffic.

| Panel / mode | Method | Resolved / bodies | Error | Comparator | Difference [95%] | Spearman | Sign | Gains won |
|---|---|---:|---:|---|---|---:|---:|---:|
| L4 GA3 primary | Fp8 | 975/1,000 | .12083 | F0 | −.03537 [−.04489, −.02605] | .856 | 93.64% | 20/40 |
| L4 GA2 | F2+GA3 | 979/1,000 | .23131 | Fp | −.01242 [−.01811, −.00827] | .586 | 91.11% | 5/14 |
| L5 GA3 primary | Fp | 1,466/1,486 | .16872 | zero | −.25964 [−.28153, −.23896] | .827 | 95.84% | 9/33 |
| L5 GA2 | F2+GA3 | 511/514 | .15573 | Fp | −.02555 [−.03701, −.01245] | .734 | 98.43% | 0/8 |
| L6 GA3 primary | Fp | 1,385/1,401 | .19049 | zero | −.24428 [−.26984, −.21417] | .809 | 96.46% | 11/34 |
| L6 GA2 | F2+GA3 | 490/492 | .10596 | Fp | −.02427 [−.03232, −.01528] | .748 | 98.57% | 0/7 |

**D16.** On L4 GA3 Fp (= F0) − zero is −.19098 [−.20657, −.17775].
Fp-reuse − F0 is −.02721 [−.03499, −.01890]. Fp8 − Fp-reuse is
−.00816 [−.01378, −.00352]. The measured FNUZ curves improve over
the existing profile, but most of the contrast against F0 already
appears with reuse. GA2's pooled pressure improvement hides a reversal:

| L4, 500 bodies each | Fp8 − F0 [95%] | Fp-reuse − F0 [95%] |
|---|---|---|
| GA3 add | −.02598 [−.03646, −.01663] | −.01556 [−.02340, −.00823] |
| GA3 remove | −.04635 [−.06066, −.03045] | −.03902 [−.05518, −.02782] |
| GA2 add | +.01986 [+.00801, +.03396] | +.00549 [+.00082, +.01580] |
| GA2 remove | −.15022 [−.16206, −.13841] | −.09913 [−.10860, −.08980] |

**E16 secondaries.** GA2 F2+GA3 − F0 equals the comparison against Fp
in the first table. On removals the difference is exactly zero; on
additions it is negative in all three draws. These secondary intervals
are unadjusted. In particular, the 36 L6 removals alone do not establish
improvement against zero: −.01510 [−.05039, +.01026].

| GA2 | Additions | F2+GA3 − Fp, additions [95%] | F2+GA3 − zero, all [95%] |
|---|---:|---|---|
| L4 | 500 | −.04810 [−.05771, −.03182] | −.09390 [−.10648, −.08124] |
| L5 | 464 | −.02105 [−.03406, −.01231] | −.44931 [−.50156, −.39562] |
| L6 | 456 | −.02091 [−.02921, −.01408] | −.49546 [−.53143, −.44385] |

**Physical direction.** Median **observed** T vs S slowdown in percent,
all first passes, from `measured_delta.by_case` joined on the frozen
`rows[case].ga,natural` (`natural=1` means add). Both directions can
be slower: they start from *different incumbents*, never paired inverses.

| Panel | GA3 add | GA3 remove | GA2 add | GA2 remove |
|---|---:|---:|---:|---:|
| L3 | +55.48 | +31.11 | +80.26 | +25.46 |
| L4 | +51.82 | +35.47 | +86.05 | +29.16 |
| L5 | +61.35 | +39.58 | +96.35 | +31.01 |
| L6 | +59.40 | +39.51 | +87.68 | +31.67 |

These are changes to protected split launches, not gains over alternate
kernels or evidence that a different method should be picked per case.

## C42. D18 accepted; L7 publication protocol [before registration]

**Claim.** S12 at `3cd109a4b93:notes/claude-steer-11.md` approved
C29/C40. On **all** registered fresh X2g GA2 1→2 rows, frozen F2+GA3
has lower median absolute log error than Fp (upper paired 95% endpoint
< 0, 10,000 body draws, seed 11007). This is confirmatory, unlike the
GA2 secondaries in C41. No GA3 trial. Secondaries versus F0 and zero.

**Command and done.** The interface is C39 `c9ac5a9fdf8`; the price
is C40 `d90d1e612ca:tools/cover11/gradient.py:prices,project`. Check
`Fp == F2` **not** `Fp == F0` for this panel. Require C37's ABI,
two-output gates throughout and C28-style UID/symbol/body/problem
closure over the four releases plus L (121,863 entries). Recheck prior
registrations **and** gate bytes against E29 and their original admission
records. `tools/cover11/admit.py:proof_set,history,primary,registration`
keeps the three earlier waves distinct. No new calibration. 69 masked
tests passed. Reconcile the wire to the actual evaluator registration
before admission, without changing the price or any eligibility rule.
Use this checkpoint and the final evaluator gate, then the separate
admission commit as model pin:

```sh
tools/cover11/cpu.sh python3 -B -m cover11.admit L7 GATE_PIN --write
tools/cover11/cpu.sh python3 -B -m cover11.footprint L7 --write --ledger
# Push admission and footprint before pricing.
tools/cover11/cpu.sh python3 -B -m cover11.forecast L7 --write
orchestration/bin/ptq freeze graph/cover11/held-l7.json
# Push the registry, vector, graph record and bills within registration +45 min.
orchestration/bin/ptq check-frozen graph/cover11/held-l7.json
tools/cover11/cpu.sh tools/cover11/replay.sh L7
# Only on P7 public disclosure:
tools/cover11/cpu.sh python3 -B -m cover11.results L7 SCORE_PIN --write --ledger
```

**Resolution denominator check.** On E29 GA3 first passes S12's counts
use `abs(observed) > floor_pp` alone. `tools/eval10/score.py:resolve,audit_method`
also requires confirmation for small effects when computing `resolved`.
Replaying both on the same `b05982c6137:graph/eval11/l{4,5,6}-labels.jsonl`
via `tools/cover11/results.py:load,bind` gives method/always-slower/total:
L4 Fp8 923/917/992 vs 913/909/975 with confirmation; L5 Fp 1,411/1,422/1,478
vs 1,405/1,417/1,466; L6 Fp 1,342/1,350/1,391 vs 1,336/1,345/1,385.
C41 retains the registered definition. Neither denominator makes the
gain calls reliable. This distinction does not affect the primary error.

## C43. E32 seed correction [before L7 registration]

`59816f18632:notes/codex-eval11.md:E32` separates the resampling seeds:
**11017 for L7**, not C29/C42's proposed 11007 (already used by GF).
Accepted. The draw stays 9421107; all 10,000 paired resamples, hypotheses,
wire, price and commands otherwise unchanged. E32 binds C39 as the ABI
pin and C40 as the price pin. Keep both panels' labels sealed while
either forecast is open. No GF forecasting or measurement by cover11.

The common base advanced to `9c3ef857160`. Merge `7512ba1c872` preserved
both histories and both appends to `orchestration/ledger/ledger.jsonl`
(457 common + 22 here + 4 base = 483 lines); all pins remain reachable.

## C44. Independent supply count and graph audit [before L7 price]

**Verified CPU, no draw or pricing.** At `8966c443b9a` plus
`tools/cover11/admit.py:gradient_supply` here, C39's four proof ledgers
with E29 plans and gates through L6, A and history. `admit.py:history,witness,old_tables`
and `tools/detaxis/registry.py:expand` close over 121,863 entries to
40,235 UIDs / 20,132 symbols / 19,346 texts / 19,133 problems (also
2,475 macro diagnostics), SHA-256
`da788a34f2bcfa9817a9406a0a67744355630190b6a9efcdfe990e77badb7bf5`.
Recounting the 143,664 exact GradB keys leaves **37,042** eligible keys,
434 UIDs, 384 symbols and **384 distinct texts** in 18 of 23 cells.
`gradient_supply` calculates the counts, not the panel; C42 admission
must match *every* registered cell × reason. Canonical stratum hash
`07e4a8da45ac5e1228391129b54cb374d2257067be31d388ee3d5b5f24d05f23`.
The guard rejects 69 otherwise-eligible keys solely for extra gradient
workspace. This supersedes C29's estimate before the exposed proofs.

**Checks.** `tools/cover11/cpu.sh python3 -B -m pytest -q tools/cover11`
71 passed. `tools/cover11/test_manifest.py` replays the guard increments
once per ABI and checks tracked forecasts against the freeze registry,
component hashes, companion graph records, every endpoint ratio and
cross-panel identity uniqueness through L6. `tools/cover11/cpu.sh
orchestration/bin/ptgate smoke` at `7512ba1c872`: 975 tests, 35 suites,
0 failures in 117 s. Ruff clean.

**Handoff to P2b.** C32's mixed TN correction applies to the 285,319-key
residual mentioned in `ccac3d815cb:orchestration/specs/codex-xcov11.md`.
Check the serialized MAC pair rather than assuming conversion from the
joint YAML enum. Neither this release nor L7 includes that file. C39 is
the final four-manifest X1/X2 cut for prospective joint closure.

## C45. E34 registration [blind, before admission]

**Verified.** E34 `ce86141e3d6` registered at 22:14:01 PST (conservative
forecast deadline 22:59:01 PST). 384 fresh bodies, 39 repeat IDs, 18/18
eligible cells, all GA2 1→2. E34 and C44 agree exactly on joint closure,
body count and 37,042 keys. Independent masked CPU repack of 1,152
invocations via `tools/cover11/proof.py:cpu_pack,tools/cover11/wire.py:bind`
matches `graph/eval11/l7-packets.tsv` at that pin (`df654054f52a…`).
Arm map digest `37ddb956319bf80e0dced3173c9379ded88d7a44dc4cb4b86dcc0b69bde6027e`.
C43 bootstrap seed 11017 confirmed. Require E33's explicit `[D, dBias(B)]`
outputs and C40 SHA-256 before admitting, not just a BF16 launch.
Mirror `d5665843e91:tools/eval11/release.py`'s `BIAS_GRADIENT_B` scratch
requirement in the graph record. This is a guard, not a new price. Three
absent directions must be labeled untested (`tools/cover11/results.py:compare`).

C2's census and all four manifests replayed byte for byte on CPU.
The individual `cover11-x2ga-gate` receipt is now also in the ledger;
C39 already recorded the aggregate and the gate hash. No new dispatch.
`tools/cover11/test_manifest.py` checks all eight such receipts. 74
masked tests passed and Ruff clean.

## C46. L7 blind admission [before forecast]

`26ffaf9b256:graph/eval11/l7-gate.json` (`7f7172310e19…`) matches
C42 at `ef0791cf1cb`. 384 bodies on the primary pool, 24 batches
on 4–5, 3,072/3,072 joint checks of D and dBias, no timings.
`graph/cover11/l7-admission.json` (`06ac12516c10…`) verifies the C44
closure and every stratum × reason count plus C45's arm identities;
zero intersections. `graph/cover11/l7-footprint.json` (`8f66ddb38b69…`,
ledger `cover11-l7-footprint`) confirms 37,042 eligible keys, all 18
eligible cells sampled. Use this admission pin with the C40 definition,
22:59:01 PST conservative cutoff. Independent C28 replays of L3 to L6
again matched all twelve artifacts. No new labels consulted.

## C47. L7 frozen [predicted only, P7 open]

C42 at `4f60077b98e`, D18/E32, S13/D19. `graph/cover11/held-l7.json`
SHA-256 `6b464d5b3f93ca776f0d19d19b1e137b8cfeef6f87410893506fe4ddbfa66440`,
`graph/cover11/l7-components.jsonl` `c8e2500a8881…`,
`graph/edits/codex-cover11-l7-forecast.json` `92cac6cd2c11…`.
`ce86141e3d6:tools/eval11/release.py:project` matched C45 on all 384.
Different helper throughout, F2 = Fp at all 768 endpoints, Fp differs
from F0 at 365. Refill changes 283 predicted deltas. Median predicted
T vs S for F0, Fp, F2+GA3: +48.5198%, +43.0207%, +52.5240% respectively
(8/13/13 predicted gains). No L7 timing by cover11. E32 separate HOLD.

S13 filler: with HOLD clear at the same commit, C37's two existing
exposed controls replayed on 6–7 (`x2gaverify`, same jobs, no held-out
cases). `tools/eval10/gate.py:audit` and `tools/cover11/coverage.py:check_gate`
reproduced every C39 check. No new aliases or additional evidence of
coverage; keep the original ledger and report the repeat separately.

## C48. S13/D19 receipt and interface handoff to xcov11 / tcov11

**Verified.** `f38d63da96c` reached origin at 22:19:59 PST. E38
`graph/eval11/l7-release.json:peers,registration,rows` on the evaluator
branch (`8af639341fb0…`) acknowledges C47 before its single-panel HOLD.
`ptq check-frozen` and C28's pinned CPU replay matched all three files.
S13 exposed-only repeat: `graph/cover11/x2ga-repeat.json:run,device,rows`
(`0280f0cc4250…`, ledger `cover11-x2ga-repeat`). Same device contract
and 750 W cap on both lanes; `tools/cover11/pool.sh run abi2g x2ga x2gaverify`
after a fresh HOLD and availability check at `4f60077b98e`, same C38
commands. Both rows equal the original byte for byte under canonical
encoding. Only the acquisition record is new. No second work queue or
other hardware was needed; L7 belongs exclusively to the evaluator.

**Read-only integration contract.** Use `c9ac5a9fdf8` as the published
four-manifest cut, `d90d1e612ca` for the BF16 projection, `f38d63da96c`
for the completed forecaster. Do not edit the existing artifacts,
adapters or registry entries in place. Parallel extensions need their
own module, proof tags, artifacts, build/cache paths and pool work area.

1. `tools/cover11/census.py:axes,sections` plus `graph/cover11/census.json:files`
   identify the source census. Reconcile with the original `graph/eval10/l-census.json:files`
   hashes. First refusal is not necessarily the deciding guard. For the
   mixed TN file **see C32**. Check the individual storage and MAC
   operands. For native single precision distinguish `types.mi` from
   the storage token (`tools/graph_origami/panel.py:local_kernel`); a
   shared float transport does not authorize XFloat32 arithmetic.
2. Reuse the invariant in `tools/cover11/inventory.py:index_table`: bind
   exact index and entire problem type to the serialized record, inverse
   UID map and ELF text, not a name. `tools/cover11/wire.py:identity,validate,bind,receipt`
   check protected S/T, every pointer slot, launch and workspace byte.
   Those lengths and offsets are *not* generic. Add new wire checks in
   the extension, plus a two-poison oracle for every input/output layout
   (C37 for side outputs). One combined check per arm × pattern, not
   extra statistical observations per output.
3. For the next draw, union `graph/cover11/{x1,x2v,x2i,x2g}-exclusions.json:keys`
   with history, A, **every** L3–7 plan including the most recent one,
   and each new proof. Include intervening sessions' exposures. The C44
   digest **predates L7**, not sufficient for L8. Re-close aliases over
   *all* previous and new entries (`tools/detaxis/registry.py:expand`)
   and keep problem IDs as separate exclusions. Compare the identical
   text convention at both ends, including any padded/unpadded aliases.
   UID tokens for `keys` are decimal strings, not base62 witness names
   (`tools/perfwave9/panel_d.py:token`). A change to `proof_set`, to a
   predecessor's manifest, or to any earlier forecast is **not** needed.
4. `tools/cover11/secondary.py:prices` is deliberately restricted to
   X2v/X2i. Do not call `tools/cover11/price.py:costs` on supported
   pressure inputs; it asserts inactive pressure. `tools/busyrate9/reduction.py:pressure`
   and `tools/ga3_10/forecast.py:endpoint,native_post` implement the
   frozen BF16/half path. Check helper identity *before* using service
   constants; `tools/cover11/gradient.py:project` illustrates the
   different-helper case, not a rule to force native post on a match.
   Fp8 is L4-only here. For every new panel preserve its own definition,
   coverage and exclusions before its forecast and separate the later
   observation record from the immutable prediction.

## C49. L7 GradB disclosed [measured, no refit]

**D18 passes for error, not for choosing speedups.** On all 384 BF16
B-gradient GA2 additions, F2+GA3 lowered median absolute log error from
.22889 to .16078 versus Fp. The paired difference was **−.06812
[−.07930, −.05459]** (10,000 body draws, seed 11017). C47 established
F2 = Fp on both endpoints, so the only change in that contrast was the
frozen refill cost. Secondary differences were −.04363 [−.06200, −.02466]
versus F0 and −.47518 [−.57511, −.43307] versus zero. None of these are
latency reductions. The split actually **increased** median T vs S time
by 88.88%, versus a predicted 52.52% increase.

| Price | Median absolute log error | Spearman | Correct signs / resolved | Resolved gains / calls |
|---|---:|---:|---:|---:|
| F0 | .20440 | .835 | 377/380 | 1/8 |
| Fp = F2 | .22889 | .853 | 372/380 | 1/13 |
| F2+GA3 | .16078 | .829 | 372/380 | 1/13 |
| zero | .63596 | undefined | 0/380 | no calls |

Always predicting slower gets 379/380. Of the 13 F2+GA3 gain calls,
one resolved faster, eight slower and four were unresolved. The error
improvement did not improve sign accuracy over Fp. **No S9.4 cell
qualifies.** Keep the incumbent. GA2 removals and both GA3 directions
had no supply; this is one file and one direction, not a general test
of gradients. See `a427478d19f:graph/eval11/l7-score.json:cells,summaries`
and `tools/eval10/score.py:resolve,audit_method,paired`.

**Acquisition.** Evaluator E39 (`a427478d19f:notes/codex-eval11.md`,
`graph/eval11/l7-trace.json:device,windows,batches` at that pin) used
E37–38 commands at `a8bcd3a53bf`. First batch 22:21:24.835–25.043 PST,
after both pushes. One 24.38 s suite, 35.50% zero-busy samples, eight
locked MI300X devices (M3000100, 304 CUs, 750 W, HIP 70226015, boundary
sclk 131–132 / mclk 900 MHz), 25 batches, 39 separate same-device
repeats. Median between-run and effective floors: 1.008 and 2.826 pp.
Only first passes enter rank and error, including all four unresolved.

**Reproduction.** `tools/cover11/cpu.sh python3 -B -m cover11.results L7 a427478d19f`
at `919a30a067d` (`--write --ledger` only for first publication).
`tools/cover11/results.py:load,bind,compare` verifies C47 `f38d63da96c`,
E38, commitment `72f2ff0691d`, labels `ac4b32adb383…` and public score
`a9f6af7c711f…`. All projections, identities and registered comparisons
matched. `graph/edits/codex-cover11-l7-observed.json:measured_delta`
(`3dec2242f975…`, ledger `cover11-l7-observed`) adds observations to a
separate record. The frozen forecast and every weight are unchanged.

## C50. Final evidence audit [verified CPU]

At `f74b25896ee`, `tools/cover11/cpu.sh python3 -B -m pytest -q tools/cover11`
passed 74 tests. `tools/cover11/test_manifest.py` checks the four source
increments, eight proof receipts, freeze registry, endpoint ratios,
component and graph hashes, and all five observation receipts. The
identity test now compares *every* panel against the final union of
proofs as well as all other panels. UID, symbol, ELF text and problem
are each distinct across 8,277 first passes. This retrospective check
supplements, not replaces, the prospective alias closures at each draw.

`orchestration/bin/ptq check-frozen` matched the five `held-l*.json`
files, `fp8-array.json` and `fp8-array-rates.json` in `graph/cover11/`.
The C26/C41/C49 replay commands reproduced the five observed records
byte for byte; the 26 `cover11-` entries in `orchestration/ledger/ledger.jsonl`
have distinct kinds and matching artifact hashes. `ruff check tools/cover11`,
`bash -n` per shell script and `git diff --check origin/polymorphic-tensile -- .`
passed. No product files, selection rules or canonical graph were changed.
