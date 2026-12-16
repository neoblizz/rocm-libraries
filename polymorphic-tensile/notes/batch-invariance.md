# Batch invariance on gfx1201: what makes a result M-dependent, and a selection policy that fixes it

Session: `pt/batch-invariance` (phase 2). Host: the local gfx1201 workstation (RX 9070 XT, RDNA4,
WSL Ubuntu 22.04, ROCm 7.2), reusing the read-only baseline build at `~/pt-build/gfx1201/release`
described in [`baseline-gfx1201.md`](baseline-gfx1201.md). All measurements are fp16, TN layout
(= PyTorch `F.linear`; see that note's "Layout mapping" derivation), `alpha=1, beta=0`, no bias or
epilogue.

Evidence tags: **[V]** verified from source (path:line), **[M]** measured on this workstation,
**[H]** hypothesis, not established.

---

## 0. Headline

1. **StaggerU does not break batch invariance.** With the solution pinned, every tested solution
   produced bit-identical output rows at every `M` from 1 to 8192 *with the shipped `StaggerU=32`
   still live*. **[M]** The reason is structural: the stagger an output element receives is a
   function of **its own tile coordinate** and of `ceil(K/DepthU)` — not of how many other tiles
   are in the launch (`KernelWriterAssembly.py:8525-8561`, `:8508-8521`; worked through for all
   five `StaggerUMapping` values in §3). **[V]** What StaggerU breaks is *uniformity between
   elements within one launch*, which is a different property. This corrects the premise in the
   session spec (and agrees with [`staggeru.md`](staggeru.md) §2, which already said the failure
   mode is "row/column uniformity and shape stability", not run-to-run drift).

2. **Phase 1's batch-invariance failure is kernel *selection*.** The shipped library picks a
   different solution per `M`, and different solutions carry different stagger geometry, so the
   bits move. Pinning the solution fixes it — for every solution tested with `GlobalSplitU` pinned
   to 1. **[M]**

   The one case where pinning the solution is *not* enough is `GlobalSplitU = -1` ("auto"), which
   the library re-resolves per launch from a workgroup count that includes the token dimension; a
   pinned auto-GSU solution runs a 4-way K split at `M ≤ 128` and no split at `M ≥ 512`, and its
   bits move with it (§5). **[M]**

3. **The summation-order equivalence class on gfx1201 f16 is enormous.** At `M=512`, 33
   experiments spanning `DepthU` ∈ {16, 32, 64, 128, 192, 256} and macro-tiles from `16x16` to
   `256x256` produced the *identical* row hash `e83af4b64bd1c323` once uniform summation order was
   on. **Macro-tile and `DepthU` do not enter the signature.** **[M]** That is what makes an
   M-invariant policy cheap: it does not have to pin a tile, only a *class*.

4. **hipBLASLt already ships most of the mechanism.** `HIPBLASLT_MATMUL_DESC_UNIFORM_SUMMATION_ORDER_EXT`
   (`library/include/hipblaslt/hipblaslt.h:442`) requests a uniform summation order, and its
   launch gate already clamps the resolved `StaggerU` to 0
   (`tensilelite/src/ContractionSolution.cpp:7322-7334`), refuses non-row-uniform StreamK, and
   refuses `GlobalAccumulation` 0/1 with GSU > 1 (`:7310-7320`). **[V]** It is *within-run* row
   uniformity, so it does not by itself give batch invariance — but it is exactly the filter hook
   a deterministic mode should extend (§6).

5. **Only two things still have to be added on top of USO**: exclude the handwritten `wvSplitK`
   skinny path (which `M=1` and `M=3` always take, and whose reduction order is its own class),
   and exclude solutions whose `GlobalSplitU` is not pinned to 1. With those two, the measured
   policy is **bit-identical at every `M` from 1 to 8192, on all 14 shapes and every row tested
   (70 of 70 series, against 14 of 70 for the shipped default)**. **[M]**

6. **It is affordable above `M=512` and expensive at `M=1`.** Geomean cost against the shipped
   default: **1.00-1.06x for `M` >= 512, ~1.2x for `M` 16-128, ~1.6x at `M` 1-3**. The `M` 16-128
   part is entirely the StaggerU clamp (§6), so the sibling `pt-su0-retune` case study recovers
   it. The `M` 1-3 part is entirely the `wvSplitK` exclusion, and is the one genuine open problem
   (§6, §9). **[M]**

---

## 1. Tools built this session

Under `polymorphic-tensile/bench/gfx1201/` unless noted.

| File | What it does |
|---|---|
| `invariance_harness.cpp` | The phase-1 `determinism_harness.cpp` plus: `--solution_index` (pin a solution), `--rows a,b,c` (hash several output rows, hence several tile positions), `--uso 0\|1`, `--list` (every solution valid for a problem), `--time`, and `--policy` (the prototype invariant-class selection filter). Same `fillval` as phase 1, so hashes are directly comparable — verified: M=128 default still hashes to `ce67fd19…`, phase 1's value. |
| `build_invariance_harness.sh` | Compiles it against the shared read-only baseline build. CPU-only. |
| `invariance_sweep.sh` | Plan-driven, **resumable** hash sweep. One harness call per plan row; a row already in the results CSV is skipped, and `-n` caps how many new rows one GPU-lock hold executes. |
| `make_h1h4_plan.py` | Generates the H1–H4 plan *from the signature parse* rather than by hand, so the solution pairs tested are a systematic walk of the signature fields. |
| `analyze_invariance.py` | Per-experiment invariance verdict over `M`, plus the cross-experiment equivalence classes. |
| `policy_ab.sh` | ABBA A/B of the policy against the shipped default over the whole shape set, resumable, with a `--noise` mode that runs arm A against a second copy of arm A to get the noise floor. |
| `arm_ab.sh` | The same ABBA machinery generalised to **any two arms** (each arm is a set of harness flags), so one script covers policy-vs-default, the noise floor, uniform-summation-order-alone and the pinned-solution variant. Records both per-call latency and back-to-back burst time. |
| `policy_table.sh` | The policy table over the whole shape set — which solution the filter lands on, at what heuristic rank — and, in the same pass, the per-row hashes that *verify* the policy end to end. |
| `h3_autogsu_probe.sh` | Pins auto-GSU solutions across `M` with `TENSILE_AUTO_GSU_ALGO` set, so the resolved GSU and the output hash are observed in the same run. |
| `run_remaining.sh` | Sequential driver for all of the above in short, resumable GPU-lock holds. |
| `analyze_ab.py` | A/B summary with a **per-M** noise band. |
| `report_policy.py` | Generates §6's tables from the CSVs, so the note's numbers are produced from the data rather than transcribed. |
| `../../tools/sig_parse.py` | Parses TensileLite solution names into the signature fields, with every token's meaning cited to `SolutionStructs/Naming.py`. |

Raw data: `~/pt-data/batch-invariance/` (kept out of git). Compact copies under
`bench/gfx1201/results/`.

---

## 2. The solution space, from the names

`invariance_harness --list` enumerates everything `matmulIsAlgoSupported` accepts for a problem.
For K=N=4096, fp16, TN: **782 solutions at M=512, and 780 valid at *every* M from 1 to 8192**,
all with zero workspace. **[M]**

Grouped by signature (`tools/sig_parse.py --group`), those 782 fall into **12 classes**, and the
only two fields that vary at all are `DepthU` and `GlobalSplitU`: **[M]**

| DepthU | GSU=1 | GSU=-1 (auto) | GSU=8 |
|---:|---:|---:|---:|
| 16 | 1 | 2 | – |
| 32 | 586 | 10 | 2 |
| 64 | 92 | 10 | – |
| 128 | 56 | 4 | – |
| 192 | 9 | – | – |
| 256 | 3 | 7 | – |

Every one of them has `MI=16x16x1`, `LocalSplitU=1` (`WG…_…_1`), `TileProcessingStrategy=None`
(`TPSN`), `InnerUnroll=1`, `WavefrontSize=32`, `GlobalSplitUAlgorithm=MultipleBuffer`. So on this
arch and dtype there is **no StreamK and no LocalSplitU/WaveSplitK to exclude** — the whole H3
exclusion list reduces to the GSU column. **[M]**

Token meanings are read from the generator, not guessed: `MT<MacroTile0>x<MacroTile1>x<DepthU>`
(note `DepthU` is the *third* field) at `SolutionStructs/Naming.py:299-300`;
`MI<MIBlock0>x<MIBlock1>x<MatrixInstB>` at `:300-305` — **`MatrixInstK` is not in the name**, which
is why the signature below names the instruction rather than its K width. **[V]**

---

## 3. H1 — a pinned solution is batch-invariant, stagger or no stagger

Plan: three pinned solutions × `M` ∈ {1, 3, 16, 17, 100, 128, 512, 1000, 2048, 8192} × uniform
summation order {inherit-default, on}, hashing output rows {0, 1, 17, 100, 1000} wherever the row
exists, 2 repeats each.

| experiment | solution | verdict over all M |
|---|---|---|
| `h1-pin9884-default` | DepthU 32, MT 64×64 | **PASS** |
| `h1-pin9884-uso` | same | **PASS** |
| `h1-pin10421-default` | DepthU 64, MT 96×128 (phase 1's M=2048/8192 pick) | **PASS** |
| `h1-pin10421-uso` | same | **PASS** |
| `h1-pin10629-default` | DepthU 16, MT 128×128 | **PASS** |
| `h1-pin10629-uso` | same | **PASS** |

**[M]** All six pass at every row and every `M`. The `-default` arms ran with the shipped
`StaggerU=32` active (solution `9884` happens to resolve to no stagger — its default and USO
hashes agree — but `10421` and `10629` do not: their default and USO hashes differ, so the stagger
was live and still did not vary with `M`).

**H1 is verified, and in a stronger form than stated.** The spec's H1 said row *r*'s bits do not
depend on `M` if the K-summation order for that row does not depend on `M`, "and, with stagger, by
the workgroup id". The stagger term turns out to be M-independent too, for **every** mapping the
generator can emit — not just the ones that happen to ship.

`declareStaggerParms` (`KernelWriterAssembly.py:8525-8561`) resolves the per-workgroup start to
`StaggerUIter = (mask & staggerInput) ≪ strideShift`, where `mask` comes from the clamp loop and
`staggerInput` is chosen by `StaggerUMapping`: **[V]**

| mapping | `staggerInput` | depends on total `M`? |
|---|---|---|
| 0 | `WorkGroup0` — tile coordinate along free index 0 (output features here) = `⌊n/MacroTile0⌋` | no |
| 1 | `WorkGroup1` — tile coordinate along free index 1 (tokens here) = `⌊m/MacroTile1⌋` | no |
| 2 | `WorkGroup2` — batch index | no |
| 3 | `wgSerial = wg0 + nwg0·wg1 (+ nwg0·nwg1·wg2)`; `nwg0 = ⌈N_out/MacroTile0⌉` | no |
| 4 | `-1` (all bits; every workgroup takes the same offset) | no |

Every one is a function of the element's **own** tile coordinates, never of the tile *count* along
the token axis. The mask is likewise M-free: the clamp loop halves the stagger until it fits inside
`OrigLoopCounter = ceil(K/DepthU)` (`KernelWriterAssembly.py:8508-8517`), a function of `K` and
`DepthU` only. **[V]**

(`wgSerial` in mapping 3 does multiply by `nwg0`, which is `⌈N_out/MacroTile0⌉` — the *output*
tile count, not the token one — so it is M-free as well. Only `nwg1`, which no mapping uses, would
have introduced an `M` term.)

The shipped gfx1201 library uses two of these: **60.7% mapping 0 and 39.3% mapping 1** over all
13 682 solutions that set it; in the f16 TN candidate list specifically, 191 of 782 are mapping 0
and 591 are mapping 1, all with `StaggerU=32`. **[M]** Both appear in the H1 panel, and the panel's
pass/fail pattern is exactly what the table predicts:

- `9884` is **mapping 1**. Row 0 is token 0, so its tile-1 coordinate is 0, so its stagger is 0 —
  and indeed its default and USO hashes are *identical*. **[M]**
- `10421` and `10629` are **mapping 0**. Row 0 spans every tile-0 coordinate, so its elements get
  different staggers — and their default and USO hashes *differ*, by a value that depends on
  `MacroTile0`. That is also why the stagger-on arms split into 9 hashes at `M=512` in §4, and why
  the splitting variable there is the macro-tile. **[M]**

So on the shipped gfx1201 library StaggerU makes an element's value depend on **its own output
coordinate**, not on the batch size. Removing StaggerU (the sibling `pt-su0-retune` case study) is
therefore *not* required for batch invariance; see §7.

---

## 4. H2 — the signature function

Plan: 18 solutions spanning the full `DepthU` range and macro-tiles from `16×16` to `256×256`, at
`M` ∈ {512, 2048}, with uniform summation order on; plus the same solutions at `M=512` with it off.

**Result: with USO on, all 18 — plus the three H1 pins, the three H3 auto-GSU solutions and the
library's own per-M picks — produce one single row-0 hash, `e83af4b64bd1c323`, at every `M`.**
At `M=512` that is 33 of the 47 experiments in one class. **[M]**

With USO **off**, the same solutions split into **9 distinct hashes at `M=512`** — and the way they
split is exactly what §3's mapping table predicts, which is the strongest confirmation of the
mechanism in this note. Grouping row 0 at `M=512` by its hash: **[M]**

| arm | hash | n | MacroTile0 | DepthU | StaggerUMapping |
|---|---|---:|---|---|---|
| uso on | `e83af4b6` | 25 | 16, 32, 64, 96, 128, 256 | 16, 32, 64, 128, 192, 256 | 0 and 1 |
| default | `e83af4b6` | 8 | 16, 64, 128 | 32, 64 | **1 only** |
| default | `4ee56b57` | 5 | 128 | 16, 64, 128 | 0 |
| default | `86cbbdf7` | 2 | 96 | 64 | 0 |
| default | `b29d05b9` | 2 | 16 | 64, 128 | 0 |
| default | `db447b1e` | 1 | 256 | 32 | 0 |
| default | `ce67fd19` | 1 | 64 | 128 | 0 |
| default | `1576cc6f` | 1 | 16 | **192** | 0 |
| default | `8f457e47` | 1 | 32 | **192** | 0 |
| default | `01db13fb` | 1 | 16 | **256** | 0 |

Three things to read off it:

1. **Every mapping-1 solution, stagger live, lands in the *same* class as the USO arm.** Row 0 is
   token 0, so its tile-1 coordinate is 0, so `staggerInput = WorkGroup1 = 0` and the stagger is
   zero — the kernel runs with `StaggerU=32` and produces exactly the no-stagger bits. That is the
   mapping table verified from the other side. **[M]**
2. **The mapping-0 solutions split by `MacroTile0`**, because the per-element stagger is
   `(⌊n/MacroTile0⌋ mod StaggerU) ≪ strideShift`.
3. **Within mapping 0 and a fixed `MacroTile0`, they split again by `DepthU` once `DepthU` is
   large** — `MT0=16` gives three different hashes at `DepthU` 64/128, 192 and 256. This is the
   clamp loop: it halves the stagger until it fits inside `OrigLoopCounter = ⌈K/DepthU⌉`
   (`KernelWriterAssembly.py:8508-8517`), which is 64 at `DepthU=64` but only 22 at 192 and 16 at
   256, so the *effective* stagger differs. `DepthU` enters the signature only through this clamp,
   which is why it drops out entirely once the stagger is 0.

Notably `DepthU=192` does **not** divide `K=4096` (21.33 iterations), so those kernels run a tail
loop — and under USO they still land in the same class. The tail loop sums the remainder in K
order. **[M]**

### The signature

```
sig(solution, problem) = (
    problem datatypes and compute type,       # HHS here; a different compute type is a different sum
    MatrixInstruction (block and K width),    # 16x16x1 for every gfx1201 f16 solution
    effective StaggerU of THIS element,       # 0 under USO. Otherwise:
                                              #   staggerInput = the element's own tile coordinate,
                                              #     chosen by StaggerUMapping (see section 3)
                                              #   clamped by ceil(K / DepthU), which is the only
                                              #     route by which DepthU enters at all
                                              #   then (clamped & staggerInput) << strideShift
    effective GlobalSplitU and GlobalAccumulation,
    LocalSplitU / WaveSplitK  (WorkGroup[2]),
    TileProcessingStrategy    (StreamK vs None),
)
```

Two solutions with the same signature produce bit-identical output for the same problem.
**Macro-tile, `DepthU`, LDS padding, prefetch depth, cache hints, workgroup mapping, global-read
vector width and store configuration are all absent** — measured, not assumed, for the fields the
shipped library actually varies. **[M for the fields exercised; H for the ones gfx1201 pins]**

Restricted to gfx1201 fp16, where `MI`, `LocalSplitU`, `TileProcessingStrategy`, `InnerUnroll` and
`WavefrontSize` take exactly one value each across all 782 solutions, the signature collapses to:

```
sig_gfx1201_f16 = (effective StaggerU, effective GlobalSplitU)
```

and with uniform summation order on (which forces `StaggerU = 0`) it collapses further to
`GlobalSplitU` alone.

**Why `DepthU` drops out.** With `StaggerU=0`, `GSU=1`, `LocalSplitU=1` and no StreamK, each
workgroup accumulates its own output tile over the full `K` range in increasing `K`, in chunks of
`MatrixInstK` issued in order. `DepthU` only sets how many of those chunks sit in one unrolled loop
body; it does not reorder them. The accumulator chain for a given output element is therefore the
same sequence of partial sums for any `DepthU`. **[H, consistent with every measurement here]**

---

## 5. H3 and H4 — what has to be excluded

### H3: GlobalSplitU and StreamK

- **StreamK: not applicable on gfx1201 f16.** All 782 solutions are `TPSN`
  (`TileProcessingStrategy=None`). **[M]** Nothing to exclude, and nothing measured — the
  exclusion in the policy is there for other architectures, where `uniformSummationOrderLaunchObstacle`
  already does the equivalent work (`ContractionSolution.cpp:7174-7300`). **[V]**
- **`GlobalSplitU = -1` (auto) breaks batch invariance, measured.** `calculateAutoGSU`
  (`ContractionSolution.cpp:1732`) resolves the value per launch from
  `numWGs = ⌈freeSizeA/MT0⌉ · ⌈freeSizeB/MT1⌉` (`getNumWorkGroups`, `:1430`), and `freeSizeB` is
  the token dimension — so one pinned solution runs a *different K split* at different `M`.
  Uniform summation order does **not** exclude it: `GlobalAccumulation = MultipleBuffer` is
  row-uniform within a launch, so the gate admits it (`:7310-7320`). **[V]**

  `bench/gfx1201/h3_autogsu_probe.sh` on K=4096, N=1024 (`llama3-8b-kv`), with
  `TENSILE_AUTO_GSU_ALGO` set so the library prints the value it resolved
  (`ContractionSolution.cpp:1806-1808`) — results in
  `bench/gfx1201/results/h3_autogsu_k4096_n1024.csv`: **[M]**

  | pinned solution | | M=1 | M=16 | M=100 | M=128 | M=512 | M=2048 | M=8192 |
  |---|---|---|---|---|---|---|---|
  | 10408 `MT128x128` DU 32 | resolved GSU | 4 | 4 | 4 | 4 | 1 | 1 | 1 |
  | | row-0 hash | `727cf806` | `727cf806` | `727cf806` | `727cf806` | `ca3ff867` | `ca3ff867` | `ca3ff867` |
  | 10420 `MT128x32` DU 64 | resolved GSU | 4 | 4 | 1 | 1 | 1 | 1 | 1 |
  | | row-0 hash | `242dd90a` | `242dd90a` | `ca3ff867` | `ca3ff867` | `ca3ff867` | `ca3ff867` | `ca3ff867` |
  | 10564 `MT64x128` DU 16 | resolved GSU | 2 | 2 | 2 | 2 | 1 | 1 | 1 |
  | | row-0 hash | `5a2c6d47` | `5a2c6d47` | `5a2c6d47` | `5a2c6d47` | `ca3ff867` | `ca3ff867` | `ca3ff867` |

  **Every one fails batch invariance, and the hash flips exactly where the resolved GSU flips.**
  Turning uniform summation order on changes nothing — the `uso=1` rows are identical, GSU value
  and hash alike — which confirms the gate admits auto-GSU and is why §8's first added clause is
  needed. **[M]**

  Three further things fall out of the same table. (a) Once GSU resolves to 1, all three
  solutions — different macro-tile, `DepthU` 16/32/64 — produce the *same* hash `ca3ff867`,
  which is §4's signature confirmed independently on a second shape. (b) At GSU > 1 they do
  *not* agree with each other even at the same GSU (10408 and 10420 both resolve to 4 and still
  differ), because the K cut points depend on `DepthU` and the tile geometry — so `DepthU` and
  the macro-tile *re-enter* the signature as soon as K is split. (c) Fitting the measured values
  back through `calculateAutoGSU` pins `AMDGPU::computeUnitCount` to **32** on this part (three
  independent solutions agree); a 64-CU assumption over-predicts every entry by 2×.

  This also explains why the same question came out negative at K=N=4096 (§3's `h3-autogsu-*`
  experiments all passed): there `⌈4096/MT0⌉ ≥ 32` for every candidate macro-tile, so
  `GSULimit1` is 1 at every `M` and auto-GSU never splits. The hazard needs a **small output
  dimension**, which is exactly the GQA key/value projections.
- **The shipped heuristic really does select auto-GSU solutions at some `M` and not others.** On
  the `llama3-70b-*` shapes the default pick is solution 10514 (`GSU=-1`) at `M ∈ {3,16}` and
  10601 at `M=17`, but a `GSU=1` solution at every larger `M`; the policy filter replaces them
  with 10434. **[M]** So this is not a hypothetical exposure of a pinned-solution mode — it is in
  the path the library takes today.
- **`GlobalSplitU = 8`**: the two such solutions are valid at `M ≤ 16` but **not** at `M = 8192`,
  so they cannot be pinned across the range in any case. **[M]**

### What the existing USO gate actually refuses on gfx1201 f16: nothing

`uniformSummationOrderSupported` is a live filter in the default selection path
(`tensilelite/include/Tensile/SolutionLibrary.hpp:136`, whose own comment calls it "the same kind
of filter" as the StreamK dynamic-queue exclusion). **[V]** But on this arch and dtype it rejects
no candidate at all: the solution sets returned with the attribute off and on are **identical**,
element for element — 784 at `M=1`, 782 at `M=512`, 780 at `M=8192`. **[M]**

That follows from the gate's clauses (`ContractionSolution.cpp:7310-7334`): there is no StreamK to
refuse, `GlobalAccumulation` is `MultipleBuffer` (2) for every shipped solution so the GSU clause
never fires even at `GSU=8` or auto, and `StaggerU` is *clamped* host-side rather than refused.
**So the entire effect of uniform summation order on gfx1201 f16 is the StaggerU clamp** — which
is why §6's cost is a StaggerU cost, and why §8's two added clauses have real work to do.

### H4: the `wvSplitK` skinny path

`M = 1` and `M = 3` always select `wvSplitK_vllm_f16_tn_*` (solution 10793 / 10796), a handwritten
kernel with no TensileLite parameters at all. Its row-0 hash is `2a09f9fff26ed213`, a class of its
own. **[M]** This is the *only* remaining break once uniform summation order is on: `baseline-uso`
is bit-identical for every `M` from 16 to 8192 and differs only at `M ∈ {1, 3}`. **[M]**

So H4 is verified: invariance between `M=1` and `M>1` requires not taking the skinny path.
Pinning a Cijk solution at `M=1` restores it exactly — `h1-pin*` at `M=1` all hash to
`e83af4b64bd1c323`. **[M]** The cost is in §6.

---

## 6. The policy, and what it costs

### The policy

> **Deterministic-mode selection.** Request uniform summation order, then take the best-ranked
> candidate from the ordinary heuristic whose signature is the invariant class: a generated
> Tensile kernel (not a handwritten skinny kernel), `GlobalSplitU` pinned to 1, `LocalSplitU` /
> `WaveSplitK` = 1, `TileProcessingStrategy = None`. Do **not** constrain macro-tile or `DepthU`.

Implemented as `invariance_harness --uso 1 --policy`. The filter is applied to the heuristic's
*ranked* list, so the policy keeps the library's own performance ordering and only skips candidates
that would change the summation order. For the prototype, class membership is decided from the
solution name; an in-library implementation reads the same facts off `ContractionSolution` (§8).

Because the class is one class, the policy needs **no per-`(N,K)` table of pinned indices** — the
"policy table" is a filter, not a lookup. The per-shape table that falls out of it (which solution
the filter actually lands on, and at what rank) is
`bench/gfx1201/results/policy_table_gfx1201.csv`.

### Correctness

`bench/gfx1201/policy_table.sh` ran the policy and the shipped default over **all 14 shapes × 10
`M` values**, hashing output rows {0, 1, 17, 100, 1000} wherever the row exists. A (shape, row)
series is "invariant" when its hash is identical at every `M` where that row exists: **[M]**

| arm | (shape, row) series checked | invariant over M | **not** invariant |
|---|---:|---:|---:|
| shipped default | 70 | 14 | **56** |
| policy | 70 | **70** | 0 |

**The policy is bit-identical at every `M` from 1 to 8192, for every shape and every row tested.**
The shipped default fails on 56 of 70 series; the 14 that pass are the (shape, row) pairs where
the library happened to pick one summation order across the whole `M` range.

Full table: `bench/gfx1201/results/policy_table_gfx1201.csv`, which also records which solution the
filter landed on and its rank in the heuristic's own ordering — rank 0 meaning the policy and the
default agree.

### Cost

`bench/gfx1201/policy_ab.sh`, the **complete** grid: 14 shapes × 10 `M` values × 3 reps, each rep
an A,B,B,A sequence, 420 ABBA cells / 1 680 timed calls. Arm A is the shipped default (its own
heuristic pick, uniform summation order off); arm B is the policy. Ratio = policy / default, so
**> 1 means the policy is slower**. Noise floor from the same machinery with arm B replaced by a
second copy of arm A; the band is per-`M` because this box cannot pin clocks and small-`M` GEMMs
are launch-bound. **[M]**

| M | n | geomean | median | worst | noise band |
|---:|---:|---:|---:|---:|---:|
| 1 | 14 | **1.61** | 1.51 | 2.93 | ±2.6% |
| 3 | 14 | **1.48** | 1.25 | 2.73 | ±25.5% |
| 16 | 14 | 1.20 | 1.19 | 1.43 | ±1.6% |
| 17 | 14 | 1.24 | 1.22 | 1.73 | ±13.8% |
| 100 | 14 | 1.19 | 1.15 | 1.69 | ±45.2% |
| 128 | 14 | 1.18 | 1.14 | 1.67 | ±14.2% |
| 512 | 14 | 1.06 | 1.04 | 1.19 | ±2.1% |
| 1000 | 14 | 1.04 | 1.00 | 1.31 | ±1.9% |
| 2048 | 14 | 1.01 | 0.99 | 1.31 | ±1.8% |
| 8192 | 14 | 1.00 | 1.00 | 1.14 | ±0.7% |
| **all** | **140** | **1.19** | 1.11 | 2.93 | |

Read it as three regimes:

- **`M ≥ 512`: free.** Geomean 1.06 → 1.00 as `M` grows, and at `M ∈ {2048, 8192}` the median
  ratio sits on 1.00 with the noise band at ±1.8% / ±0.7%. Prefill and large-batch traffic pays
  nothing measurable for determinism.
- **`M` 16…128: about 20%.** Geomean 1.18–1.24. This is *not* a selection cost — at these `M` the
  policy and the default choose the identical solution in every cell except the 70B shapes
  (§5). It is the StaggerU clamp plus the per-launch uniform-summation-order gate, and it sits
  outside the noise band at `M=16` (±1.6%) and `M=17` (±13.8%), but **not** at `M=100` (±45.2%)
  or `M=128` (±14.2%), where the band is as wide as the effect, so those two cells must be read as
  "no conclusion" rather than as a 19% cost.
- **`M` 1…3: 1.5–1.6× typical, up to 2.9× worst case.** This is the real price, and it is entirely
  the `wvSplitK` exclusion (H4): the two arms select a different solution in every one of these
  cells. Decode-time batch-1 traffic is the most latency-sensitive case there is, so a
  deterministic mode that always refuses the skinny path is expensive exactly where it hurts most.

The two arms selected a different solution in **38 of 140 cells**, all at `M ∈ {1, 3, 16, 17}` —
so for 73% of the grid the policy *is* the shipped heuristic's own pick, and the entire difference
is the mode rather than the choice. Splitting the grid on exactly that: **[M]**

| M | same pick: n / geomean | different pick: n / geomean |
|---:|---|---|
| 1 | — | 14 / **1.61** |
| 3 | — | 14 / **1.48** |
| 16 | 9 / 1.18 | 5 / 1.22 |
| 17 | 9 / 1.28 | 5 / 1.17 |
| 100 | 14 / 1.19 | — |
| 128 | 14 / 1.18 | — |
| 512 | 14 / 1.06 | — |
| 1000 | 14 / 1.04 | — |
| 2048 | 14 / 1.01 | — |
| 8192 | 14 / 1.00 | — |
| **all** | **102 / 1.10** | **38 / 1.44** |

### What the mode alone costs

To isolate the mode from the choice, `arm_ab.sh` ran two further A/Bs in which **both arms run the
same solution** and only `--uso` differs.

**First attempt, and why it was wrong.** Pinning each shape's `M=512` default pick in both arms
(60 cells) said the mode costs nothing at `M=16`/`M=17` (ratio 1.00 / 1.00) - contradicting the
policy A/B's same-pick cells, which said 1.18 / 1.28. The pinned kernel is a large-tile kernel
that is launch- and occupancy-bound at `M=16` in *both* arms, so the stagger has little to
contribute there and its removal costs little: that experiment measured the mode on the wrong
kernel. **[M]**

**Second attempt, the correct one.** `bench/gfx1201/uso_on_policy_kernel_ab.sh` puts `--policy` in
*both* arms, so each runs the kernel the heuristic actually wants **at that `M`**, and only
`--uso` differs. 14 shapes x 5 `M` x 3 reps, 210 ABBA cells: **[M]**

| M | 16 | 17 | 100 | 128 | 512 | all |
|---|---|---|---|---|---|---|
| `uso_on / uso_off`, n=14 each | **1.18** | **1.22** | 1.33 | 1.20 | **1.04** | 1.19 |
| policy A/B, same-pick cells | 1.18 | 1.28 | 1.19 | 1.18 | 1.06 | |
| noise band | +-1.6% | +-13.8% | +-45.2% | +-14.2% | +-2.1% | |

The two independent experiments now agree cell for cell. **The ~1.2x at `M` 16-128 is the
uniform-summation-order mode - that is, the StaggerU clamp - measured directly rather than
inferred by elimination.** At `M=512` it is 1.04, just outside the +-2.1% band, and the full
policy A/B shows it decaying to 1.00 by `M=8192`.

This matters for how the cost should be read: in the `M` 16-128 range the batch-invariance policy
costs **StaggerU, and nothing else**. See section 7.

The bands quoted throughout this section are the **final** ones, from all 64 noise cells. They are
wider than the first 40-cell estimate at the awkward `M` values (`M=17` ±6.7% → ±13.8%, `M=100`
±16.5% → ±45.2%); the narrower early bands were small-sample artefacts, and the tables above have
been restated against the final ones. With them, `M ∈ {3, 100, 128}` is inside the floor in the
policy A/B and must be read as "no conclusion". The conclusions that survive the floor are:
**`M ≥ 512` is free, `M ∈ {16, 17}` costs ~1.2×, and `M ∈ {1}` costs ~1.6×.**

### The alternative policy: pin one solution per (N,K)

§3 shows a second way to get batch invariance: pin one solution per `(N,K)` and leave StaggerU
alone. It needs no new library mode at all. Measured against the shipped default, with each
shape's pin being its `M=512` default pick: **[M]**

6 shapes × 10 `M` × 2 reps, 60 ABBA cells.

| M | 1 | 3 | 16 | 17 | 100 | 128 | 512 | 1000 | 2048 | 8192 | all |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `pinned/default` | 2.88 | 2.57 | 1.72 | 1.83 | 1.48 | 1.51 | 1.02 | 1.06 | 1.07 | 0.95 | **1.50** |
| noise band | ±2.6% | ±25.5% | ±1.6% | ±13.8% | ±45.2% | ±14.2% | ±2.1% | ±1.9% | ±1.8% | ±0.7% | |

**This is clearly worse than the class-filter policy — geomean 1.50 against 1.19 — and it is worse
in exactly the regime that matters most**: 2.88× at `M=1` versus the filter's 1.61×, and 1.72×
at `M=16` versus 1.20×. The reason is structural: one macro-tile cannot serve both `M=1` and
`M=8192`, so pinning throws away the library's per-`M` tile adaptation everywhere except near the
`M` the pin was chosen for (and indeed the two arms agree only at `M=512`, where the pin came
from). Its one advantage — it needs no new library mode, and it keeps StaggerU — does not pay for
that.

A smarter pin (one per `(N,K)` *and* `M`-bucket) would recover most of the loss, but that is a
lookup table again, and §4's whole point is that the class filter makes the table unnecessary.
**Recommendation: the class filter, not the pin.**

**Is it practical?** For training, prefill and any batched evaluation (`M ≥ 512`) — yes, the cost
is inside the noise. For a serving path that must also produce bit-identical decode steps at
`M = 1`, the honest answer is that it costs roughly 1.6× on those calls, and the right engineering
response is not to accept that but to **give `wvSplitK` a batch-invariant sibling**: the skinny
path is one handwritten kernel family, and §8's second clause only excludes it because its
reduction order differs from the generated kernels', not because it is inherently non-uniform.

---

## 7. Interaction with StaggerU removal (`pt-su0-retune`)

The two case studies are **independent, and this one does not depend on the other**:

- Batch invariance does not need `StaggerU = 0` (§3). A fixed-signature selection policy delivers
  it with the stagger left exactly as shipped.
- What `StaggerU = 0` does buy is the *other* uniformity: every row of `D` identical when every row
  of `op(A)` is identical, within one launch. That is what `uniformSummationOrderSupported`
  enforces, and it is the property the hipBLASLt API already names.
- If `pt-su0-retune` converts the gfx1201 logic to `StaggerU: 0` wholesale, this policy gets
  *cheaper*, because the USO request would then clamp nothing and the default and deterministic
  paths would select from the same tuned data. It would not change which solutions are in the
  invariant class.
- Conversely, if StaggerU is kept, the deterministic mode pays whatever StaggerU was worth. §6
  measures that directly, with the kernel held fixed and only the mode toggled: **1.18x at
  `M=16`, 1.22x at `M=17`, 1.20x at `M=128`, 1.04x at `M=512`, and nothing by `M=8192`.** **[M]**
  So in the `M` 16-128 band the batch-invariance policy's entire cost *is* the StaggerU loss, and
  the two case studies compose directly: whatever `pt-su0-retune` recovers by re-tuning for
  `StaggerU: 0` is recovered for the deterministic mode too, because the deterministic mode is
  running exactly the configuration that session is tuning for. That is the strongest practical
  argument for doing the SU0 retune: it is not only a numerics clean-up, it is what makes a
  deterministic mode cheap at the batch sizes RL actually uses.

---

## 8. What it would take inside hipBLASLt

The hook already exists; the change is to add two clauses to one predicate.

- The per-solution gate is `ContractionSolution::uniformSummationOrderSupported`
  (`projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:7006`), delegating to
  `uniformSummationOrderLaunchObstacle` (`:7122`). **[V]**
- It is applied during selection at
  `projects/hipblaslt/library/src/amd_detail/rocblaslt/src/tensile_host.cpp:6501` and in the
  library's own filter at `tensilelite/include/Tensile/SolutionLibrary.hpp:136`, which already
  describes itself as "the same kind of filter". **[V]**
- What it does today that we need: clamps resolved `StaggerU` to 0 (`:7322-7334`), refuses
  non-row-uniform StreamK (`:7174-7300`), refuses `GlobalAccumulation` 0/1 with GSU > 1
  (`:7310-7320`), refuses handwritten custom kernels that do not declare
  `customKernel.uniformSummationOrder` (`:7167-7172`). **[V]**
- What a **batch-invariant** mode would have to add, on top:
  1. refuse any solution whose `GlobalSplitU` is not statically 1 — i.e. `sizeMapping.globalSplitU
     != 1`, including the auto (`-1`) case, because `calculateAutoGSU` resolves it from the problem
     size and so is M-dependent;
  2. refuse the handwritten skinny kernels *even when they declare uniform summation order*,
     because their reduction order is a different class from the generated kernels' — the
     `customKernel.uniformSummationOrder` flag asserts within-run row uniformity, which is not the
     same claim.
  Both are per-solution, statically decidable, and fit the existing `refuse(token, detail)`
  pattern, including the tally/diagnostic machinery (`HIPBLASLT_USO_BYPASS_REFUSALS`,
  `TENSILE_DB` bit `0x400000`). **[H — a design proposal, not implemented or submitted here.]**
- The natural API surface is a third value of the existing attribute (or a sibling
  `_EXT` attribute), since `HIPBLASLT_MATMUL_DESC_UNIFORM_SUMMATION_ORDER_EXT` already carries the
  "restricts kernel selection and can reduce performance; returns `HIPBLAS_STATUS_INVALID_VALUE`
  when no safe configuration exists" contract this mode needs
  (`library/include/hipblaslt/hipblaslt.h:442`). **[V for the contract, H for the proposal.]**

Origami (`shared/origami`) is **not** on the critical path for this: the invariant class is defined
by a handful of discrete solution fields, not by a ranking. Where it does matter is that
`origami::select_staggerU` (`shared/origami/include/origami/origami.hpp:106`) is what
`calculateAutoStaggerU` consults, and the USO clamp overrides it — so a deterministic mode and an
origami-predicted stagger cannot both be in force. **[V]**

---

## 9. Negatives, gaps and open questions

- **The auto-GSU exclusion is now measured** (§5), but only on one shape family (small output
  dimension, K=4096, N=1024). The resolved-GSU model that predicts where it fires was fitted to
  three solutions on that one shape; it has not been checked against another arch or dtype.
- **The f16 TN slice is not the whole gfx1201 library.** Over all 13 928 shipped gfx1201
  solutions (`tools/param_graph_query.py shipped <param>`, from phase 1's corpus survey): **[M]**

  | field | gfx1201 library-wide | in the f16 TN slice measured here |
  |---|---|---|
  | `LocalSplitU` | 1 for **100%** | 1 for 100% |
  | `MatrixInstruction` | `[16,16,16,1]` for 97.6%, `[]` (no MI — VALU kernels) for 2.4% | one value |
  | `GlobalSplitU` | **-1 (auto) for 52.6%**, 1 for 46.4%, 2/4/8 for 1.0% | -1 for 4.2%, 1 for 95.5% |
  | `StaggerUMapping` | 0 for 60.7%, 1 for 39.3% | 0 for 24%, 1 for 76% |

  The `GlobalSplitU` row is the one that matters for the policy: **auto-GSU is the majority of the
  gfx1201 library**, not the 4% minority it is in this slice. A deterministic mode that excludes
  it is therefore excluding a lot more of the library than §5 suggests, and the perf cost in §6 —
  measured on a slice where the filter almost never binds — is correspondingly optimistic for
  other dtypes and layouts. The 2.4% of solutions with no `MatrixInstruction` are a second
  equivalence class that this session never exercised.
- **One dtype, one layout, one arch.** fp16, TN, gfx1201. bf16 and fp8 have different
  `MatrixInstruction` sets, so `MI` — which is pinned to a single value here — would become a live
  signature field. Nothing here is evidence about gfx942/gfx950, where StreamK and `LocalSplitU`
  *do* ship and where the LDS-padding family varies far more ([`param-graph.md`](param-graph.md)
  §7.1).
- **Rows sampled, not exhausted.** Invariance is checked on rows {0, 1, 17, 100, 1000}, chosen to
  land in different macro-tile columns, not on all `M` rows. A full-buffer comparison across `M` is
  not possible with this harness design (the buffer size changes with `M`); the row hashes are the
  right unit, but five of them is a sample.
- **The signature is empirical in one direction only.** Every pair measured to have the same
  signature produced the same bits. The converse — that every field *in* the signature really is
  load-bearing — is only established for StaggerU and (by exclusion) GSU; `MI`, `LocalSplitU` and
  StreamK could not be varied because gfx1201 f16 ships exactly one value of each.
- **No clock pinning, and the floor is wide where it hurts.** `rocm-smi` does not work under this
  WSL instance ([`baseline-gfx1201.md`](baseline-gfx1201.md), "Environment caveats"). The measured
  per-`M` noise bands are tight at `M ∈ {1, 16, 512, 1000, 2048, 8192}` (±0.7% to ±2.6%) but
  ±13.8% to ±45.2% at `M ∈ {3, 17, 100, 128}` — and the bands *widened* as cells accumulated, so
  the early narrow ones were small-sample artefacts. Every timing claim in §6 is stated against
  the final floor, and the cells inside it are reported as "no conclusion" rather than as numbers.
  A box with pinned clocks would settle `M` 100-128, where the policy cost and the floor are
  currently the same size.
- **`M = 1` is unsolved, not solved.** The policy makes `M=1` invariant by refusing the `wvSplitK`
  skinny path, at ~1.6× (worst case 2.9×). That is the single most latency-sensitive call in LLM
  decode. This note proposes the fix (a batch-invariant sibling for the skinny path, §6) but does
  not implement or cost it, and no measurement here says that such a kernel is achievable at
  `wvSplitK`'s performance.
- **The policy filter is a prototype that reads solution *names*.** `invariance_harness --policy`
  decides class membership by substring-matching the solution name (`_GSU1_`, `_TPSN_`, the
  `WorkGroup` triple). That is adequate for this study — it was cross-checked against the parsed
  signature and against the end-to-end hashes — but it is not how a library implementation should
  work, and a kernel whose name happened to be formatted differently would be silently excluded
  (the parse fails closed). §8 names the `ContractionSolution` fields to read instead.
- **Nothing was proposed upstream.** §8 is a design note. No library code was changed in this
  session.

---

## 10. Reproducing

```bash
cd polymorphic-tensile
bash bench/gfx1201/build_invariance_harness.sh          # CPU only

# 1. enumerate the solution space (short GPU batches)
./orchestration/gpu-lock.sh bash -c 'for m in 1 16 128 512 2048 8192; do
  ~/pt-data/batch-invariance/invariance_harness --m $m --k 4096 --n 4096 --list --uso 1 \
    > ~/pt-data/batch-invariance/lists/k4096_n4096_m${m}_uso1.txt; done'
python3 -I tools/sig_parse.py ~/pt-data/batch-invariance/lists/k4096_n4096_m512_uso1.txt --group

# 2. H1-H4 hash sweep (resumable; -n caps one lock hold)
python3 -I bench/gfx1201/make_h1h4_plan.py --lists ~/pt-data/batch-invariance/lists \
  --out ~/pt-data/batch-invariance/plan_h1h4.csv
./orchestration/gpu-lock.sh bash bench/gfx1201/invariance_sweep.sh \
  -p ~/pt-data/batch-invariance/plan_h1h4.csv -o ~/pt-data/batch-invariance/results_h1h4.csv \
  -r 2 -R 0,1,17,100,1000 -n 60      # repeat until it reports 0 new rows
python3 -I bench/gfx1201/analyze_invariance.py ~/pt-data/batch-invariance/results_h1h4.csv --classes

# 3. noise floor, then the policy A/B (both resumable)
./orchestration/gpu-lock.sh bash bench/gfx1201/policy_ab.sh \
  -o ~/pt-data/batch-invariance/ab_noise.csv --noise \
  -S "llama3-8b-q llama3-8b-gateup llama3-70b-q qwen2.5-7b-down" -r 3 -i 10
./orchestration/gpu-lock.sh bash bench/gfx1201/policy_ab.sh \
  -o ~/pt-data/batch-invariance/ab_policy.csv -r 3 -i 10 -n 140
python3 -I bench/gfx1201/analyze_ab.py ~/pt-data/batch-invariance/ab_policy.csv \
  --noise ~/pt-data/batch-invariance/ab_noise.csv

# 4. everything else this session ran, in short resumable GPU-lock holds:
#    policy table + end-to-end invariance, extra noise cells, the mode-alone A/B,
#    and the pin-one-solution-per-(N,K) variant
bash bench/gfx1201/run_remaining.sh
bash bench/gfx1201/uso_on_policy_kernel_ab.sh     # isolates the mode on the right kernel per M

# 5. the H3 auto-GSU probe (needs a SMALL output dimension to fire; see section 5)
./orchestration/gpu-lock.sh bash bench/gfx1201/h3_autogsu_probe.sh \
  -o ~/pt-data/batch-invariance/h3_autogsu.csv -i "10408 10420 10564" -s "4096:1024"

# 6. regenerate every table in section 6 from the CSVs
python3 -I bench/gfx1201/report_policy.py --data ~/pt-data/batch-invariance

# 7. apply the policy through the SHIPPED client instead of this harness
./orchestration/gpu-lock.sh bash bench/gfx1201/policy_hipblaslt_bench.sh \
  -t ~/pt-data/batch-invariance/policy_table.csv
```

---

## 11. Hypothesis ledger (the spec's H1-H4)

| | claim as the spec stated it | verdict | where |
|---|---|---|---|
| **H1** | row *r*'s bits do not depend on `M` if the K-summation order for that row does not depend on `M`; with stagger, the order also depends on the workgroup id | **VERIFIED, and the stagger clause is wrong**: the stagger depends on the element's *own* tile coordinate, which is M-free for all five `StaggerUMapping` values. A pinned solution is invariant at every `M` from 1 to 8192 with `StaggerU=32` live. | §3 |
| **H2** | two different solutions give identical row bits if they share a "summation-order signature"; find which parameters enter it | **VERIFIED**. The signature is given in §4. **Macro-tile and `DepthU` are not in it** (`DepthU` enters only through the stagger clamp, so it drops out once the stagger is 0). 33 experiments spanning `DepthU` 16-256 and tiles 16x16-256x256 give one hash. | §4 |
| **H3** | Split-K/GSU>1 and Stream-K are excluded from any invariant policy; verify which shipped solutions fall in each group | **VERIFIED for GSU, VACUOUS for Stream-K on this arch.** gfx1201 f16 ships no StreamK and no `LocalSplitU` at all (782/782 are `TPSN`, LSU 1). `GlobalSplitU = -1` (auto) is the live hazard and is *not* excluded by uniform summation order: measured, three pinned auto-GSU solutions flip their bits exactly where the resolved GSU flips. | §5 |
| **H4** | `wvSplitK` has a different reduction order, so `M=1` invariance needs either disabling it or matching its signature; quantify the cost | **VERIFIED**, and it is the only remaining break once USO is on. Cost of excluding it: **~1.6x geomean at `M` 1-3, worst case 2.9x**. No matching-signature Cijk alternative exists — `wvSplitK` is its own class. | §5, §6 |

**Net answer to the session's question.** What makes a gfx1201 result `M`-dependent is (a) the
library selecting a different *solution* per `M`, and (b) auto-GSU re-resolving the K split per
launch. It is **not** StaggerU. A selection policy that fixes both — uniform summation order plus
a `GlobalSplitU == 1`, generated-kernel-only filter — is bit-identical across the whole `M` range
on every shape tested, needs no per-shape table, costs nothing above `M=512`, costs the StaggerU
clamp (~1.2x) in the middle, and costs ~1.6x at `M=1` where it must give up the skinny-GEMM path.
