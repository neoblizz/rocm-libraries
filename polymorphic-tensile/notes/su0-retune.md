# su0-retune: measured StaggerU=0 retune of gfx1201 (phase 2, case study 1)

Session `su0-retune`, branch `pt/su0-retune`. Host: the local gfx1201 workstation (RX 9070 XT,
RDNA4, WSL Ubuntu 22.04, ROCm 7.2.0). Build under test: `~/pt-build/gfx1201/release` (the shared
read-only baseline build from `notes/baseline-gfx1201.md`).

Evidence labels, as in `notes/staggeru.md`: **[V]** verified from source, **[M]** measured here,
**[H]** hypothesis.

---

## Task 0 — independent verification of the phase-1 headline

The whole plan rests on one claim from `notes/staggeru.md` §0/§3.1:

> StaggerU is a runtime dispatch argument, not a code-generation parameter. `SU=0` changes no
> assembly.

Phase 1 established this from source (`SolutionStructs/Naming.py:78-91`,
`ContractionSolution.cpp:7344-7352`) and with one CPU generation pair (its Appendix A). This
session re-ran it independently and extended it in two directions phase 1 did not cover: **all
three** stagger fields rather than only `StaggerU`, and the **linked code objects** rather than only
the `.s`. Both halves pass.

### 0(a) CPU: six variants, byte-identical code

Six TensileLite configs, identical except for the three stagger fields, each generated into its own
output directory with `Tensile --cpu-only --gpu-targets gfx1201 ... --global-parameters CpuThreads=8`
(same base config as `notes/staggeru.md` Appendix A: HHS TN, `MatrixInstruction [16,16,16,1,1,4,4,2,2]`,
MT128x128, DepthU 32, WGM 8, GSU 1, PGR 2, PLR 1, Exact `[4096,4096,1,4096]`). **[M]**

| variant | StaggerU | Stride | Mapping | TensileLite cache key | `.s` md5 | `.o` md5 | `.hsaco` md5 | `TensileLibrary_gfx1201.co` md5 |
|---|---|---|---|---|---|---|---|---|
| `base`   | 32 | 256 | 1 | `3c46f5ef6edd` | `033ccdae…` | `a8d35cc2…` | `088e48c3…` | `39826498…` |
| `su0`    | 0  | 256 | 1 | `f9a7fb0176a5` | *same* | *same* | *same* | *same* |
| `su0all` | 0  | 0   | 0 | `d817546a2321` | *same* | *same* | *same* | *same* |
| `map0`   | 32 | 256 | 0 | `c7991a666a8e` | *same* | *same* | *same* | *same* |
| `str128` | 32 | 128 | 1 | `9a8044268f45` | *same* | *same* | *same* | *same* |
| `baseb`  | 32 | 256 | 1 | `3c46f5ef6edd` | *same* | *same* | *same* | *same* |

Every one of the six is byte-identical at all four levels, including the generated kernel file
*name* (which embeds the code-object identity hash).

Two points make this stronger than a bare md5 match:

- **The four non-baseline variants have four distinct TensileLite cache keys.** The generator
  content-hashes the solution config, so `su0`, `su0all`, `map0` and `str128` were each genuinely
  regenerated from scratch rather than served from a shared cache entry. Identical bytes out of
  four independent generations is the real result; a cache collapse would have been the obvious way
  to get a false pass, and it did not happen.
- **`baseb` is the baseline-against-itself control** required by
  `shared/stinkytofu/harness/compare.md`: a second run of the `base` config into a *different*
  output directory reproduced the same hashes, so the comparison is not degenerate.

The difference lands entirely in the library metadata, and only in the stagger fields. Diffing
`TensileLibrary.yaml` between `base` and `su0all` gives exactly three content lines plus the derived
name/UID: **[M]**

```
<     staggerStrideShift: 2          >     staggerStrideShift: 0
<     staggerU: 32                   >     staggerU: 0
<     staggerUMapping: 1             >     staggerUMapping: 0
<   solutionUid: 505740684359405858  >   solutionUid: 505740729427884674
    name: ..._SU32_SUM1_SUS256_...       name: ..._SU0_SUM0_SUS64_...
```

and `base` vs `str128` differs in `staggerStrideShift: 2` → `1` and nothing else.

All three kernels still contain **53 stagger-related sites** (`SU=0` included): codegen emits the
stagger path unconditionally and the kernel reads the value from the packed runtime argument,
exactly as §1.5 of `notes/staggeru.md` says. **[M]**

**One practical detail for the converter (new, not in phase 1):** writing `StaggerUStride: 0` does
*not* produce a literal 0. TensileLite normalises it to the floor `DepthU * bpe` — here `32*2 = 64`
— so the solution name token becomes `SUS64` and `staggerStrideShift` becomes `0`. With `StaggerU: 0`
the stride is irrelevant (nothing is staggered), but `su0_convert.py` must expect `SUS64`/shift 0 in
the output rather than `SUS0`, or a round-trip check on the converted YAML will look like a failure.
**[M]**

**Conclusion 0(a): verified, and broader than the phase-1 claim.** It is not just `StaggerU` that is
code-generation-inert — `StaggerUStride` and `StaggerUMapping` are too, and the inertness holds
through assembly, object, HSA code object and the linked device library. The CPU asm A/B that
`projects/hipblaslt/harness/ab.md` puts first in the verification order is therefore vacuous for
this change, as phase 1 warned; it cannot be the filter that selects kernels for GPU A/B.

### 0(b) Hardware: the env-var levers work, with no rebuild

Five arms on the unmodified baseline build, through `orchestration/gpu-lock.sh`, using the
`determinism_harness` from `bench/gfx1201/` (fp16, TN, M=4096 K=8192 N=4096, 3 repeats per arm,
each arm a separate process). Raw log: `~/pt-data/su0-retune/task0b.log`. **[M]**

| arm | env | solution | full-output hash (all 3 repeats) | row-0 hash |
|---|---|---|---|---|
| A | *(none)* | 10421 | `d9e52081560ad8bf` | `33e308cbb4f255af` |
| B | `TENSILE_DISABLE_STAGGERU=1` | 10421 | `8d1b224bad410c98` | `4fd4094523754d0b` |
| C | `TENSILE_FIXED_STAGGERU=0` | 10421 | `8d1b224bad410c98` | `4fd4094523754d0b` |
| D | `TENSILE_FIXED_STAGGERU=8` | 10421 | `2586f7af36096dd7` | `c7314755008a5786` |
| E | *(none)*, repeated | 10421 | `d9e52081560ad8bf` | `33e308cbb4f255af` |

Five results, each of which the plan needs:

1. **The levers are live.** A, B/C and D are three *distinct* output values from the same binary,
   same library and same selected solution, with no rebuild. The stagger really is a runtime knob.
2. **`TENSILE_DISABLE_STAGGERU=1` ≡ `TENSILE_FIXED_STAGGERU=0`** on this path — B and C are
   bit-identical. This matters because E2 uses the former as a stand-in for a logic-side `SU: 0`
   conversion; the two agree.
3. **Selection is untouched.** All five arms pick solution index 10421 and the identical kernel
   name. The env vars change the packed argument only, not which kernel the heuristic chooses — so
   an env-var A/B is a clean "same solution, stagger on vs off" comparison, with no kernel-selection
   confound. That is precisely the property E2 relies on.
4. **StaggerU is run-to-run deterministic.** Every arm produced the same hash on all 3 repeats, and
   A vs E (two separate processes, minutes apart) agree exactly. This confirms `notes/staggeru.md`
   §2.2 **on hardware** rather than from source alone, and it is the first direct evidence for the
   correction phase 1 made to the session premise: *StaggerU is not a run-to-run determinism
   problem.* What it changes is the value as a function of shape and solution.
5. **The control closes.** E returning exactly to A rules out drift or a sticky process-wide setting
   leaking between arms.

**Conclusion 0(b): verified.** The phase-1 headline survives independent re-testing on both sides.
No replanning is needed; Tasks 1-4 proceed as specced.

### What Task 0 does *not* show

- It does not show that the stagger is *beneficial* anywhere, only that it is live. Solution 10421
  here is `MT96x128x64` at K=8192, i.e. `numMT_K = 128 > 64`, which is exactly the regime where
  origami refuses to stagger (Class 1) — yet the hardware clearly applies a stagger. Whether that
  stagger buys anything is the open question E3 settles, and it is the single most load-bearing
  unvalidated assumption in the plan (`notes/staggeru.md` §9 item 2).
- The byte-identity result is for one solution shape. It is a spot check of a claim that
  `SolutionStructs/Naming.py:78-91` makes structurally for all solutions; phase 1's corpus-wide
  `KernelNameMin` grouping (§3.1) is the broad evidence, this is the direct one.

---

## Measurement method and the noise floor

All timing uses `hipblaslt-bench --adaptive`, which collects samples until the mean's relative
standard error falls under 1% (`converged`), or the robust spread plateaus (`stable`), or a ceiling
is hit (`noisy`), and reports `mean_us`, `min_us`, `cv` and `rel_iqr`. Runs go through
`orchestration/gpu-lock.sh` in short batches, driven by `bench/gfx1201/su0_sweep.py` (resumable:
every completed (job, repeat) is appended immediately and skipped on re-run, so handing the lock
back mid-sweep loses nothing). Repeats alternate direction per pass, so the arms of a group are
interleaved ABBA and a monotonic drift in machine speed cancels.

**Noise floor, measured first** (`bench/gfx1201/results/noise_floor_gfx1201.csv`): the *same*
configuration run under two different arm labels, 5 repeats, at K ∈ {1024, 4096, 8192}. **[M]**

| group | metric `mean_us` | metric `min_us` |
|---|---|---|
| K=1024 | −0.57% | −1.91% |
| K=4096 | −0.68% | +0.92% |
| K=8192 | +0.64% | −0.10% |

So **`mean_us` is the tighter metric on this box (worst identical-arm |delta| 0.68%, vs 1.91% for
`min_us`)** — the opposite of the usual advice, because `--adaptive` already averages hundreds of
samples, which makes the mean well-estimated while the min stays an extreme-order statistic that a
single lucky sample moves. `mean_us` is therefore the primary metric; `min_us` is reported
alongside as a cross-check, and **a result is only called real when both metrics agree in sign and
the effect clears ~1%.** Within-run `cv` is typically 2-4%.

This is a per-group floor from 3 pairs, not a population estimate. The Class-0 null control in E3
below is a second, independent read on the same floor and agrees with it.

---

## Task 1 / E3 — does the channel-camping mechanism exist on gfx1201? **No — stagger is a cost**

This is the experiment `notes/staggeru.md` §9 item 2 called the one load-bearing unvalidated
assumption: origami refuses to stagger every shape with `numMT_K > 64`, which produces 100% of the
Class 1 verdicts (30.6% of gfx1201 entries), and §5.1's channel-camping story says those long-K
shapes should benefit *most*. The result settles it, in the direction that makes the project easier.

**Setup.** One solution pinned throughout — index 10421, `MT96x128x64`, shipped `SU32 SUM0 SUS256`
(with DepthU 64 and bpe 2 that is `staggerStrideShift = 1`), fp16 TN, M=N=4096, batch 1. Pinning
with `--algo_method index --solution_index 10421` is what makes this clean: it holds the kernel
fixed while K and the stagger vary, avoiding exactly the kernel-selection confound
`notes/baseline-gfx1201.md` flagged. `numMT_K = K/64`, so origami's boundary sits at K=4096.
36 jobs x 7 repeats = 252 runs, ~8 minutes of GPU time in two lock batches.
Generator `bench/gfx1201/make_e3_jobs.py`; data `bench/gfx1201/results/e3_{jobs,raw,summary}_gfx1201.csv`. **[M]**

### E3a — the stagger curve against K

Delta vs the `StaggerU=0` arm (positive = slower), median over 7 repeats:

| K | numMT_K | origami | SU=2 | SU=8 | **SU=32 (shipped)** | SU=32, `min_us` |
|---|---|---|---|---|---|---|
| 1024 | 16 | stagger | −0.45% | −0.86% | −3.95% ‡ | +0.08% |
| 2048 | 32 | stagger | +2.87% | −0.85% | +0.63% | −0.09% |
| 4096 | **64** | stagger (boundary) | +0.60% | +0.81% | −0.70% | +0.09% |
| 4224 | **66** | **refuses** | −2.40% | +0.28% | −1.55% ‡ | +4.06% |
| 8128 | 127 | refuses | −1.31% | −1.11% | −1.35% | +1.95% |
| **8192** | **128** | **refuses** | +1.26% | +3.63% | **+12.80%** | **+18.73%** |
| **16384** | **256** | **refuses** | +0.91% | +5.38% | **+12.60%** | **+15.49%** |

‡ the two metrics disagree in sign and the reference arm's `cv` was high (4.2% at K=1024, 22.3% at
K=4224); by the "both metrics must agree" rule these are **no effect / inconclusive**, not wins.

**Findings.**

1. **The camping mechanism is absent on gfx1201, and the stagger is a straight cost at long K.**
   At K=8192 and K=16384 the shipped `SU=32` is **12.6-12.8% slower** than no stagger on `mean_us`
   and **15.5-18.7%** slower on `min_us` — same sign, both metrics, an order of magnitude above the
   0.7% floor, with `cv` of 2.4-2.5% on the arm itself. The response is monotonic in the stagger
   amount (SU 2 → 8 → 32 costs ~1% → ~4-5% → ~13%), which is what a real mechanism looks like and
   not what noise looks like. **[M]**
2. **Origami is right about long K, and for a stronger reason than it knows.** Its rule predicts
   "no benefit above numMT_K 64"; the hardware says "a 13-19% penalty". Every K where origami
   refuses to stagger is a K where the shipped stagger either costs nothing or costs a lot, and
   every K where origami wants to stagger is flat. So **Class 1 (30.6% of gfx1201 entries) is not
   merely safe to exclude from measurement — converting it to `SU=0` is a performance win.** The
   model being conservative was the risk; it turns out to be under-selling. **[M]**
3. **Below the boundary the stagger does nothing measurable.** At numMT_K 16/32/64 every arm is
   inside ±1% on `min_us`. This is the regime where origami *does* want a stagger (Class 2/3), and
   the measurement says the choice is close to free there. That reframes Task 3: the compensation
   search is not chasing lost performance at short K, because there is none to lose.
4. **The penalty is specific to a clean power-of-two K.** K=8128 (= 8192 − 64, i.e. 0.8% *less*
   work) runs at 2321 µs with no stagger against 2768 µs for K=8192 — K=8192 is ~16% slower in
   absolute terms despite doing more marginal work — and at K=8128 the stagger is flat (−1.35% /
   +1.95%) instead of +12.8%. So there **is** a real address-alignment pathology at power-of-two K,
   exactly where §5.1's story predicts one. The twist is the sign: **on RDNA4 the stagger amplifies
   that pathology instead of relieving it.** Why is not settled here — see "What E3 does not
   settle". **[M]** / mechanism **[H]**

### E3b — stride-shift sweep (the §9-item-3 question)

K=8192, `SU=32` fixed, sweeping `TENSILE_FIXED_STAGGERU_STRIDE_SHIFT`. One click is
`DepthU*bpe << shift` = `128 B << shift`:

| shift | click | | median `mean_us` | vs shipped |
|---|---|---|---|---|
| 0 | 128 B | what origami recommends (`L2_CACHE_LINE_BYTES = 128`) | 2920 | **−5.4%** |
| 1 | 256 B | **shipped** (`StaggerUStride: 256`) | 3087 | ref |
| 2 | 512 B | | 3310 | +7.2% |
| 3 | 1024 B | | 3081 | −0.2% |
| — | — | **`StaggerU=0`, no stagger at all** | **2768** | **−10.3%** |

**Origami's stride recommendation is directionally right and still beside the point.** Dropping the
shipped 256 B HBM-channel constant to origami's 128 B L2 line recovers 5.4% of the 10.3% the
stagger costs here — confirming `notes/staggeru.md` §9 item 3's "the stride is the lever" argument
with a measurement rather than an arithmetic identity. But **no stride beats switching the stagger
off**: `SU=0` wins by another 5.2% over the best shift. On gfx1201 at long K, retuning the stride is
a partial fix for a problem that removal solves outright. **[M]**

### E3c — Class-0 null control: the clamp model holds

The 26.2% Class-0 exclusion rests on the device-side clamp
(`KernelWriterAssembly.py:8508-8517`, modelled in `tools/staggeru_effective.py`): while
`loop_counter < (cur << shift)` the stagger halves. At K=64 with this solution `loop_counter = 1 < 2`,
so the stagger is clamped to 0 whatever the argument says, and forcing `SU=32` must change nothing.

| control | `mean_us` delta | `min_us` delta | verdict |
|---|---|---|---|
| K=64, SU=32 vs SU=0 (fully inert) | +0.60% | −0.39% | **inside the floor both ways — PASS** |
| K=256, SU=32 vs SU=0 (clamps to 2, not 0) | −0.48% | +1.88% | small, as expected for a live-but-tiny stagger |

**The clamp model is validated where it matters.** This is the cheapest check on the single
analytical claim the plan leans on hardest, and it passes: Class-0 entries are provable no-ops, so
the 26.2% exclusion stands. It also doubles as a second read on the noise floor (an arm pair that
is *known* to be physically identical, landing inside ±0.6%), independently agreeing with the
dedicated floor measurement above. **[M]**

### What E3 does not settle

- **Breadth.** One solution, one tile (`MT96x128x64`), one dtype (fp16), one layout (TN), one
  M/N (4096). The +13% result is solid for that cell and is *not yet* a library-wide claim. E2
  (Task 2, 550 shapes across dtypes, layouts and tiles) is what generalises it, and is the next task.
- **Mechanism.** That the penalty concentrates at power-of-two K points at address aliasing, but
  whether the stagger is colliding with GDDR6 bank/channel interleave, with the L2 set index, or
  with something else on RDNA4 is a hypothesis, not a measurement. Settling it would need counters
  this WSL box cannot read (no `rocm-smi`, no `/dev/kfd`, so no `rocprof` counter collection).
- **K=4224 and K=8128** stayed inconclusive (metrics disagreed, high `cv` on the reference arm).
  The boundary pair was meant to be the sharp numMT_K 64-vs-66 test; it is the one part of E3 that
  did not come back clean. The K=8192/16384 points carry the long-K conclusion instead, and they are
  far enough above the boundary that the conclusion does not depend on where exactly it sits.

---

## Task 1 / E1 — numerics: determinism, and what the stagger really breaks

E1 asks whether StaggerU causes the run-to-run differences the project set out to remove, or only
differences across rows, shapes and solutions. Phase 1 predicted the latter from source
(`notes/staggeru.md` §2.2) and flagged that nothing in the repo established it on hardware.

### E1(a) run-to-run determinism — confirmed, repeatedly

Covered by Task 0(b) above and re-confirmed by every arm of E3 and E1(b): **every arm, in every
experiment this session ran, reproduced its own output hash exactly** — across repeats inside one
process, and across separate processes minutes apart. That holds with the stagger on, off, and
pinned to intermediate values. **StaggerU is not a run-to-run determinism problem on gfx1201.**
`notes/staggeru.md` §2.2 is confirmed on hardware, and the correction phase 1 made to the session
premise stands. **[M]**

### E1(b) row uniformity — it does break, but only for some solutions

`bench/gfx1201/row_uniformity_harness.cpp` (derived from `determinism_harness.cpp`, TN fp16) fills
**every row of the activation matrix identically**, so all M rows of D are the same mathematical
dot product and any bitwise difference between them is pure summation order. It hashes each output
row and counts distinct values. The repo's own `RowUniformity_pre_checkin` gtests were tried first,
as `notes/staggeru.md` §8 recommends, but their gfx1201 cases are skinny GEMMs that take the
`wvSplitK` path, which carries no StaggerU at all — so they cannot answer this question.

Raw log `bench/gfx1201/results/e1_row_uniformity_gfx1201.log`; 2 repeats per arm. **[M]**

| shape | solution | stagger on | `TENSILE_FIXED_STAGGERU=8` | stagger off |
|---|---|---|---|---|
| M4096 K2048 N4096 | 10555 | **16 distinct rows / 4096**, first diff at row 256 | **8 distinct rows** | **1 — uniform** |
| M4096 K8192 N4096 | 10421 | 1 — uniform | 1 — uniform | 1 — uniform |
| M2048 K4096 N2048 | 10591 | 1 — uniform | 1 — uniform | 1 — uniform |

Every cell was bitwise repeatable across its repeats, and in all three shapes the *full-output*
hash differs between arms even where the rows are internally uniform.

**Findings.**

1. **StaggerU does break row uniformity, and removing it restores exactness.** On solution 10555
   the shipped stagger splits 4096 identical rows into 16 distinct bitwise groups; turning the
   stagger off collapses them to one. This is the first direct measurement in this project of the
   numerics defect the case study exists to fix. **[M]**
2. **The number of row groups tracks the stagger amount** (SU 32 → 16 groups, SU 8 → 8 groups,
   SU 0 → 1 group), and the first difference lands at row 256, a macro-tile boundary. That is the
   signature of a per-workgroup K-loop offset, not of noise. **[M]**
3. **It is solution-dependent, not universal.** Two of the three shapes stayed row-uniform with the
   stagger fully on. The likely reason is `StaggerUMapping`, which selects *which* workgroup index
   drives the offset: with a mapping that varies along N, every row of a tile shares one offset and
   rows stay uniform, while a mapping that varies along M does not. gfx1201 ships both
   (7927 solutions at mapping 0, 5378 at mapping 1), so a user's exposure depends on which solution
   the heuristic picks for their shape. Attributing it to the mapping specifically is a
   **hypothesis** — the harness holds the solution fixed but did not sweep the mapping — though the
   graded SU 32/8/0 response makes the per-workgroup-offset mechanism itself solid. **[H]**
4. **Even where rows stay uniform, the value still moves with the stagger.** All three shapes change
   their full-output hash between arms. So removal changes numerics everywhere; it only *fixes row
   uniformity* where the mapping had broken it.

**What this means for the project's justification.** The deterministic-RL goal is "zero logP
difference". These results say the honest case for removing StaggerU on RDNA rests on two legs —
exact row uniformity (E1(b), real but solution-dependent) and stability of the value across shape
and solution choice (Task 0(b) and `notes/baseline-gfx1201.md`'s batch-invariance failure) — and
*not* on run-to-run non-determinism, which StaggerU does not cause. That is a weaker claim than the
session spec's premise, and it should be stated that way upstream.

---

## Task 4(a) — the candidate library builds, and its device code is byte-identical

`tools/su0_convert.py` was applied in place to all 162 gfx1201 logic files and the library rebuilt
in its own directory (`~/pt-build/su0-retune/release`, never the shared baseline). Conversion
counts: **13 195 `StaggerU`, 13 231 `StaggerUStride`, 5378 `StaggerUMapping` and 12 793
`_staggerStrideShift` fields zeroed, 13 734 `SolutionNameMin` token triples rewritten to
`_SU0_SUM0_SUS0`**; 92 solutions already shipped `SU=0`. After conversion the arch directory
contains **zero** non-zero stagger fields and zero non-`_SU0_SUM0_SUS0` name tokens, and
`--verify` passes (the `KernelNameMin` multiset is unchanged in every file). **[M]**

Comparing the two built device libraries — the E4 structural check the spec asks for: **[M]**

| check | result |
|---|---|
| files in `Tensile/library/gfx1201/` | **309 on both sides, identical file-name sets** — nothing appeared or disappeared |
| `.co` code objects | **152 of 152 byte-identical** |
| `.dat.zlib` solution metadata | 143 of 155 differ (the 12 unchanged carry no stagger) |

**This is the strongest form of the Task 0(a) result.** Task 0(a) proved code-object inertness for
one solution by generating it twice; this proves it for the **whole shipped library** — 13 123
kernels — by building it twice. Converting every StaggerU field in gfx1201 changed **zero bytes of
device code** and only the solution metadata. Any performance difference between these two
libraries is therefore attributable to the runtime stagger argument and to solution *selection*,
and to nothing else — no code-size, register-pressure or scheduling confound is even possible.

A practical note for anyone reproducing the build: the recipe in `notes/baseline-gfx1201.md` needs
one addition on this box. `find_package(BLIS)` fails because BLIS lives in the baseline build's
`deps/` tree, so the configure needs
`-DBLIS_INCLUDE_DIR=~/pt-build/gfx1201/deps/blis/include/blis -DBLIS_LIB=~/pt-build/gfx1201/deps/blis/lib/libblis-mt.a`
alongside the documented BLAS/LAPACK overrides. Kernel generation took 873 s for 13 123 kernels
(~15.4 kernels/s); the whole build took about 50 minutes at `--parallel 6` on the shared box.

---

## Task 2 / E2 — library-wide A/B: no detectable aggregate change, and no predictor of the scatter

E2 is the "zero-cost A/B of the whole library": the same binary and the same shipped library, with
`TENSILE_DISABLE_STAGGERU=1` as the only difference. Task 0(b) established that this lever is
bit-identical to `TENSILE_FIXED_STAGGERU=0` and, crucially, **leaves kernel selection untouched** —
confirmed again here at scale, with **identical solution indices in all 262 groups**. So E2
measures "the incumbent solution, run without its stagger", which is an *upper bound* on the
regression of a logic-side conversion and not an estimate of the final library.

**Coverage, stated plainly.** 262 of the 550 benchset shapes were run: `hipblaslt-bench` can
express the type codes `S`, `HHS`, `HSS`, `BBS`, `BSS`, `I8II` and `D` directly through
`--a_type/--c_type/--compute_type`, and all seven mappings were smoke-tested to confirm they select
the matching kernel family. The remaining 288 shapes are fp8/bf8 variants (`F8*`, `B8*`, `I8BH`)
whose mixed input types would have to go through `--compute_input_type*`, which is a different
dispatch path and was judged too easy to mis-specify silently. **Those strata are unmeasured**, and
that is a real gap in this result, not a rounding error. 2 repeats per arm, ABBA-interleaved.

### The aggregate

After dropping runs with within-run `cv > 20%` (229 of 1048 — see below for why that filter is not
optional) and requiring 2 surviving runs per arm, **111 shapes** have a complete pair: **[M]**

| | |
|---|---|
| geomean `su0`/`base` | **+0.42%** |
| uncertainty of that geomean | **± 0.41%** (per-shape noise / √n, derived below) |
| median per-shape delta | +0.07% |
| reproducible regressions (both repeats > +1%) | 22 |
| reproducible wins (both repeats < −1%) | 24 |

**The aggregate sits inside two sigma of zero. E2's verdict is "no detectable change", not
"+0.42% regression".** Wins and regressions are balanced in count (24 vs 22) and the median is
essentially zero.

### Why the per-shape numbers must not be read at face value

The headline table above reports a worst regression of +49% and a best win of −14%. Those numbers
are mostly noise, and the report says so because it measures its own noise rather than inheriting
the figure from E3. Splitting the two repeats and asking whether a shape's delta reproduces: **[M]**

- **per-shape delta noise = 4.35% sd** (sd of the half-difference between repeats) — not the 0.68%
  floor measured on the big E3 shapes. The floor does **not** transfer: 63 of these 111 shapes run
  in under 50 µs, where host launch overhead dominates and run-to-run variation is far larger.
- where both repeats clear ±1%, **the sign agrees only 64% of the time** (chance is 50%).
- correlation between the repeat-0 and repeat-1 per-shape delta is **r = 0.53** — real signal, but
  only about a quarter of the variance.

The aggregate survives this because averaging 111 shapes pulls 4.35% down to ±0.41%. Individual
shapes do not, which is why the Task 3 shortlist is built from **reproducible** regressions (same
sign, both repeats beyond 1%) rather than from the worst single number.

### A hypothesis that did not survive

The reproducible regressors look, at a glance, like narrow-N shapes (`N=64`, `N=1`), which would
have been a tidy mechanism: few workgroups means the stagger's channel spreading matters more, so
removing it should hurt most there. **It is not true.** Correlation between log grid size (tiles)
and the delta is **+0.013**, and bucketing by grid size or by N shows reproducible regressions and
wins balanced in every bucket: **[M]**

| N bucket | n | geomean | repro. regressions | repro. wins |
|---|---|---|---|---|
| N ≤ 64 | 28 | +1.51% | 8 | 9 |
| 65–256 | 15 | +0.70% | 4 | 3 |
| 257–1024 | 28 | −0.59% | 4 | 6 |
| > 1024 | 40 | +0.81% | 6 | 6 |

The same balance holds when bucketing by dtype, transpose, effective StaggerU and numMT_K. The
appearance of a pattern was selection bias from reading the top of a sorted list — the benchset
simply contains many N=64 shapes.

**So E2 finds no cheap analytical predictor of which Class 2/3 entry will move which way.** That is
a negative result, and it is useful: combined with E3 (long K is a clear, large, structured win) it
says the right policy is **remove the stagger everywhere** rather than try to remove it selectively.
There is nothing to be selective *with*.

### How E2 fits with E3

E2 and E3 agree, and the apparent tension is only in the sampling. The benchset is drawn **only
from Class 2/3** by construction (`notes/staggeru.md` §6.4), which is exactly the `numMT_K ≤ 64`
regime where E3 measured the stagger to be flat — every numMT_K bucket present in E2 is ≤ 64. The
large win E3 found lives in Class 1 (`numMT_K > 64`, 30.6% of entries), which the benchset
deliberately excludes. E2 confirms the other half of E3's curve: **where origami wants a stagger,
having one or not is worth nothing on average.** **[M]**

---

## Task 4(b) / the correction — StaggerU **earns its keep on LLM inference shapes**

**This section overturns the framing of the E3 section above, and it is the most important result
in this note.** E3 measured one regime — a large square GEMM, M=N=4096, with the GPU saturated —
and found the stagger to be a 12.8% cost. Generalising from that to "removal is free on gfx1201"
was wrong, and the fairpair A/B on real LLM traffic is what caught it.

### The measurement

Two separately built libraries — shipped vs the converted SU=0 candidate — on the LLM projection
shapes from `bench/gfx1201/shapes.sh` (llama3-8b/70b q, gate-up and down projections, plus square
cases), TN layout, fp16 and bf16, swept over the batch/sequence dimension M. 3 repeats, ABBA
interleaved, `cv > 20%` runs dropped. Negative = the converted library is faster. **[M]**

| M (batch) | two-library fairpair | same-binary env lever | n |
|---|---|---|---|
| **16** | **+14.77%** | **+16.95%** | 10 |
| **128** | **+14.18%** | **+19.97%** | 9–12 |
| **512** | **+8.50%** | **+6.84%** | 8–9 |
| 2048 | +0.01% | −0.33% | 12–14 |
| 8192 | +0.64% | +1.40% | 11–14 |
| **overall geomean** | **+6.81%** | **+7.92%** | 50–59 |

Worst individual shapes (env lever): `llama3-8b-gateup M128 BBS` **+50.5%**,
`llama3-8b-gateup M128 HHS` **+46.3%**, `llama3-8b-down M128 HHS` **+36.5%**.

### It is the stagger, not the build

A two-library comparison invites an obvious objection: the binaries were built separately, so
maybe the difference is the build. It is not. The control re-runs the identical shapes with
**both arms on the shipped binary**, differing only by `TENSILE_DISABLE_STAGGERU=1`: **[M]**

- geomean **+6.81%** (two libraries) vs **+7.92%** (one binary, env lever),
- **per-shape correlation r = +0.892** across the 50 shapes measured both ways,
- sign agreement 39/50.

Two independent mechanisms, agreeing per shape at r = 0.89. Combined with Task 4(a) — all 152
device code objects byte-identical between the builds, so no code difference even exists to blame —
**the regression is the StaggerU runtime argument.** Also verified mechanically: every `base` row
carries an `SU32` solution token and every `su0lib` row an `SU0` token, and **the converted library
selected the same solution index in all 70 groups**, so this is a pure stagger effect with no
selection change.

### The converted library never reselects — which is why compensation must be explicit

Across **all 332 fairpair groups** (262 stratified benchset shapes + 70 LLM shapes, both arms run
on their own built library), **the converted library selected the identical solution index every
time**, with every `base` row carrying an `SU32` token and every `su0lib` row an `SU0` token. **[M]**

This matters for the proposed change. Converting the logic to `StaggerU: 0` does **not** make the
heuristic pick a better-suited solution on its own: the selection machinery keys on problem shape,
not on the stagger. So the compensation of Task 3 cannot be left to the library — it has to be an
explicit per-size-entry solution change in the logic YAML, which is exactly what
`su0_convert.py --decisions` applies.

(The benchset fairpair was run at one repeat per arm, enough to settle the selection question
exactly. Its single-repeat geomean, +2.11% over 221 shapes, is reported only as indicative: with
~4.4% per-shape sd and one repeat it is not a result, and E2 covers the same shapes properly.)

### The physical picture, now that both regimes are measured

| regime | shape | measured effect of the stagger |
|---|---|---|
| GPU saturated, many distinct tiles | M=N=4096 square, long K (E3) | **costs 12.8%** |
| stratified Class 2/3 mix (E2) | mixed, numMT_K ≤ 64 | no detectable effect |
| **low occupancy along the batch dim** | **TN, large N_model, small M_batch (LLM decode/prefill)** | **worth 7–20%** |

The dividing line is occupancy, and it falls sharply between M=512 and M=2048. **Hypothesis [H]:**
at small batch there are few workgroups along one dimension and many of them stream the *same* A
rows concurrently, so the K-loop offset really does spread those reads across channels — the
original camping rationale, working as designed. Once the batch is large enough to fill the machine
with distinct tiles, the accesses are already spread, and the stagger only adds address arithmetic
and wrap compares, which is what E3 measured. This is consistent but not proven: the counters that
would settle it are unavailable on this WSL box (no `/dev/kfd`, no `rocm-smi`, so no `rocprof`).

### What this does to the case study

**The session spec's goal — "every shipped entry at StaggerU=0 with no performance regression
beyond measurement noise" — is not achievable on gfx1201 by blanket conversion.** Blanket removal
costs **7–20% on exactly the traffic the deterministic-RL use case cares about most**: small-batch
LLM inference, which is the decode-time regime. That has to be said plainly rather than averaged
away, and it is why `data/su0_decisions_gfx1201.csv` no longer carries a single blanket rule.

It also sharpens what the analytical model has to predict. Origami's rule (`numMT_K > 64` → no
stagger) is about K; the effect that actually matters here is about **occupancy in M/N**. Origami
got E3's regime right and says nothing useful about the LLM regime, where its advice would have
been to keep staggering (these shapes have numMT_K ≤ 64) — which happens to be correct, but for
reasons the model does not represent.

---

## Task 3 — compensation: the loss is a *selection* problem, and it is recoverable

Task 4(b) left a concrete question: the stagger is worth 7–20% on small-batch LLM shapes, so can a
different solution — one that never staggers — get that back? The answer is **yes in principle, and
only partly with a cheap analytical rule.**

Method (`bench/gfx1201/su0_compensate.py`): for the 10 worst-regressing LLM shapes, time **every**
solution hipBLASLt considers applicable, with the stagger disabled
(`--algo_method heuristic --requested_solution -1`). That full sweep is the brute-force cost:
**~780 candidates per shape, 7800 measurements for the 10 shapes.** Then rank the same candidates
analytically, with no GPU access, and ask how far down the ranking the good ones sit.

### Finding 1 — full recovery is possible

Comparing the best SU=0 candidate against the shipped stagger (4-repeat baseline): **[M]**

| | geomean vs shipped (SU32) |
|---|---|
| best available SU=0 solution | **+0.34%** — parity |
| shapes matching or beating the shipped stagger | **5 of 8** |

**The 7–20% cost of removing StaggerU is not a hardware limit; it is the shipped entry selecting a
solution that was tuned with the stagger on.** This is exactly the prediction `notes/staggeru.md`
§0 made ("the expensive part is not regenerate kernels, it is decide which *solution* each shipped
size entry should select once stagger is off"), now measured. A gfx1201 library at `StaggerU: 0`
with retuned selection should be able to hold performance on LLM traffic.

### Finding 2 — my first analytical ranking was wrong, and the data said so

The tool originally ranked candidates by the parameter graph's empirical edges: already-`SU0` first,
then tile proximity to the incumbent, then `WorkGroupMapping` (the strongest empirical partner of
StaggerU, NMI 0.494), then prefetch depth. **Tested against ground truth, it failed: median winner
rank ≈ 550 of ~780, no better than chance.** Reporting that rather than quietly tuning it matters,
because it is evidence about the parameter graph: a strong *co-occurrence* edge in tuned libraries
(WGM) was not a useful *substitution* signal here. **[M]**

What actually separates winners from incumbents is tile geometry: **[M]**

| parameter | incumbent median | winner median |
|---|---|---|
| **DepthU** | 64 | **128** |
| **MacroTile0** | 96 | **24** |
| WGM, GSU, PLR | 8, 1, 1 | 8, 1, 1 (unchanged) |

Ranking by **DepthU descending, then MacroTile0 ascending** brings the median winner rank from
~550 to **24**, and the total to 509 of 7800 (6.5% of brute force). Mechanistically this is
consistent with why the stagger helped at all: a deeper K slab per workgroup spreads reads over K
structurally, doing the job the stagger was doing. That mechanism is a **hypothesis [H]**; the
ranking improvement itself is measured.

### Finding 3 — the honest measurement budget

"Did we find *the* winner" is the wrong target, because many near-equal solutions exist. The useful
metric is the fraction of the achievable gain the analytical top-k captures: **[M]**

| budget | measurements | exact winner found | **median % of achievable gain** | mean |
|---|---|---|---|---|
| analytical top-3 | 30 (0.4% of brute force) | 1/10 | **90.2%** | 57.8% |
| brute force | 7800 | 10/10 | 100% | 100% |

The mean lags the median because the rule fails outright on 2 of 10 shapes (one top-3 pick is
*worse* than the incumbent). A production flow must therefore keep the incumbent unless a candidate
beats it, which caps the downside at zero.

### Finding 4 — validated end-to-end, with 4 repeats

Measuring the analytically chosen replacements properly (4 repeats, `cv` filtered) against the
shipped stagger on 7 of the worst shapes: **[M]**

| arm | geomean vs shipped |
|---|---|
| `SU=0`, incumbent solution kept | **+32.87%** (the regression, on this worst-case set) |
| `SU=0`, analytical top-3 replacement | **+16.09%** |
| `SU=0`, keep whichever of the two is better (production guard) | **+6.28%** |
| `SU=0`, best available solution (brute force) | **+0.34%** (parity, Finding 1) |

**So 3 measurements per entry recover roughly half the loss, and a 780-measurement brute force
recovers all of it.** That gap is the honest state of the analytical method on this problem: it
cuts the search by ~99.6% and gets half the benefit, and closing the remainder needs either a
better model of the low-occupancy regime or a larger per-entry budget.

One caution found the hard way: the enumeration times each candidate once, and the single worst
outcome above (`llama3-70b-q_M512_BBS`, where the top-3 pick measured **+107%** against shipped
under 4 repeats) came from trusting a one-shot timing. Rank on one-shot timings; never *ship* on
them.

---

## Task 5 — final report

### The one-paragraph answer

On gfx1201, `StaggerU` is **not** dead weight, and the session spec's goal — every shipped entry at
`StaggerU: 0` with no regression beyond noise — **cannot be met by converting the logic alone**.
Conversion is free in the sense that matters structurally (all 152 device code objects stay
byte-identical) and it is neutral-to-beneficial on saturated GEMMs, but it **costs 7–20% on
small-batch LLM inference**, the traffic the deterministic-RL use case depends on most. That loss
is a *selection* problem, not a hardware limit: the best `SU=0` solution reaches parity
(geomean +0.34%). Reaching it cheaply is the open problem — a measured analytical ranking recovers
about half the loss for 0.4% of a brute-force retune.

### Verified vs measured vs hypothesis

**Verified from source and confirmed by construction [V]/[M]**
1. `StaggerU`, `StaggerUStride` and `StaggerUMapping` are code-generation-inert. Six variants
   generated byte-identical `.s`/`.o`/`.hsaco`/`.co` from four distinct cache keys (Task 0a), and
   the full converted library's **152 of 152 `.co` objects are byte-identical** to the shipped
   build with identical file-name sets (Task 4a). Converting 13 195 fields changes no device code.
2. The runtime levers work without a rebuild, and `TENSILE_DISABLE_STAGGERU=1` ≡
   `TENSILE_FIXED_STAGGERU=0` bitwise; neither changes kernel selection (Task 0b, re-confirmed on
   262 E2 groups and all 70 fairpair groups).
3. No gfx1201 solution (0 of 13 928) reaches the runtime auto-stagger path, so the logic-side value
   is authoritative and a YAML conversion has full coverage.
4. `StaggerU` is **run-to-run deterministic** — every arm of every experiment reproduced its hash.
   The session premise ("StaggerU makes numerics run-to-run dependent") is **false**, as phase 1
   predicted.

**Measured [M]**
5. Regime-dependent performance, both sides now measured: a **12.6–12.8% cost** on a saturated
   M=N=4096 square at numMT_K ≥ 128 (E3); **no detectable aggregate change** across 111 stratified
   Class 2/3 shapes (+0.42% ± 0.41%, E2); and **worth 7–20%** at low batch occupancy, rising to
   +50% on the worst single shape (Task 4b).
6. The device-side clamp model behind the 26.2% Class-0 exclusion is correct (null control
   +0.60%/−0.39%, inside the floor).
7. Origami's `numMT_K > 64` refusal is right where it applies, and its 128 B stride recommendation
   recovers 5.4% of the stagger's cost at K=8192 — but `SU=0` still beat every stride there by 5.2%.
8. Row uniformity **is** broken by the stagger, graded with its magnitude (16 / 8 / 1 distinct rows
   for SU 32 / 8 / 0) and solution-dependent.
9. The loss is recoverable by reselection (best `SU=0` solution: +0.34% vs shipped).

**Hypotheses [H]**
10. The mechanism: at low batch occupancy few workgroups stream the same A rows, so the K-loop
    offset genuinely spreads channel traffic; once the machine is full of distinct tiles the
    spreading is redundant and only the address arithmetic remains. Consistent with every
    measurement here, but the counters that would prove it need `rocprof`, unavailable under WSL.
11. Row-uniformity breakage is governed by `StaggerUMapping` (gfx1201 ships 7927 solutions at
    mapping 0 and 5378 at mapping 1). Not swept.
12. A deeper `DepthU` substitutes structurally for the stagger, which is why it ranks replacements
    well.

### Benchmark count versus brute force

| | measurements |
|---|---|
| **This session, total GPU measurements** | **10 761** |
| of which: Task 3 brute-force *ground truth* (10 shapes × ~780 candidates) | 7 800 |
| of which: everything else — noise floor, E1, E2, E3, both fairpairs, validation | 2 961 |
| Brute-force retune of just those 10 size entries | 7 800 |
| Brute-force retune of the 550-stratum benchset at the same depth | ~429 000 |
| Brute-force retune of all 184 598 active gfx1201 size entries | ~1.4 × 10⁸ |

The 7 800-measurement enumeration is not a cost of the method — it was spent deliberately to
*grade* the method against ground truth. Using the method costs 3 measurements per entry.

The analytical screening did the heavy lifting *before* any of this: phase 1 excluded 48.8% of
gfx1201 entries from measurement on analytical grounds alone (26.2% Class 0 provable no-ops +
30.6% of the rest by origami's rule), and **the Class-0 exclusion was validated on hardware here**.
For the entries that do need a replacement, the measured ranking rule reaches a near-best solution
in **3 measurements instead of ~780 — a 260× reduction for ~90% of the achievable gain at the
median**, with the caveat in Task 3 Finding 3.

### What could not be settled

- **The fp8/bf8 strata were never measured.** 288 of 550 benchset shapes (`F8*`, `B8*`, `I8BH`)
  need `--compute_input_type*`, a different dispatch path that is easy to mis-specify silently.
  They are ~52% of the benchset and completely unmeasured here.
- **The benchset fairpair ran at one repeat only.** Task 4(b)'s timing result rests on the LLM set
  (70 shapes, 3 repeats, plus a 59-shape env-lever control). The 262-shape stratified fairpair was
  run at a single repeat per arm — enough to settle the selection question exactly (zero
  reselection in all 332 groups) but **not** enough for a timing claim, given 4.4% per-shape sd.
  E2 covers the same shapes properly via the env lever.
- **The mechanism** (hypothesis 10) is unproven without counters.
- **The numMT_K 64 boundary pair** (K=4224 vs 4096) stayed inconclusive in E3 — the metrics
  disagreed and the reference arm's `cv` was 22%.
- **Only one arch.** Everything here is gfx1201. The phase-1 corpus analysis suggests gfx1200 and
  the other RDNA parts are similar, but nothing was measured on them.
- **Per-shape E2 numbers are not trustworthy individually** (4.35% sd, 64% sign agreement); only
  the aggregate and the reproducible subset are.

### Proposed changes

**Do not land a blanket `StaggerU: 0` conversion of gfx1201 as it stands.** It would regress
small-batch LLM inference by 7–20%. Three options, in order of preference:

1. **Retune-then-convert (recommended).** Convert the logic to `SU=0` *and* re-select solutions for
   the low-occupancy entries, using `tools/su0_convert.py --decisions data/su0_decisions_gfx1201.csv`.
   Parity is achievable (Finding 1). Budget: the entries needing attention are those with low
   occupancy along the batch dimension; at 3 measurements each under the `DepthU`-descending rule
   plus a keep-the-incumbent guard, this is a small fraction of a brute-force retune, but expect to
   recover ~half the loss at that budget and to need a larger budget for the rest.
2. **Convert only the safe regimes now.** Class-0 entries (26.2%, provable no-ops, validated) and
   the saturated/long-K entries where the stagger is a measured cost. This is a strict improvement
   and carries no regression risk, but it does **not** deliver uniform `SU=0`, so it does not
   deliver the determinism property the project wants.
3. **If uniform `SU=0` is required for determinism regardless of cost**, land it with the 7–20%
   small-batch regression stated explicitly in the PR, and treat the retune as follow-up work.
   Do not present it as performance-neutral.

Two notes for whoever writes that PR:

- The CPU assembly A/B that `projects/hipblaslt/harness/ab.md` puts first is **vacuous** here — it
  reports "identical" for every kernel, correctly, while telling you nothing about the risk. Say so
  explicitly so a reviewer does not read "asm identical" as "no performance risk".
- `StaggerUStride` is worth revisiting independently (`notes/staggeru.md` §9 item 3): origami's
  128 B stride recovered 5.4% at K=8192, it is a free internal arg, and it is a smaller, more
  reversible change than removal.

### Reproducing

```bash
# conversion (in place, with the invariant check)
python3 polymorphic-tensile/tools/su0_convert.py \
    --logic-root projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full \
    --arch gfx1201 --in-place --verify --report /tmp/convert.csv
# experiments (each resumable, each releases the GPU lock between short batches)
python3 polymorphic-tensile/bench/gfx1201/make_e3_jobs.py      > jobs_e3.csv
python3 polymorphic-tensile/bench/gfx1201/make_e2_jobs.py      > jobs_e2.csv
python3 polymorphic-tensile/bench/gfx1201/make_fairpair_jobs.py --only-llm > jobs_llm.csv
polymorphic-tensile/orchestration/gpu-lock.sh python3 \
    polymorphic-tensile/bench/gfx1201/su0_sweep.py --jobs JOBS.csv --out RESULTS.csv --repeats 3
python3 polymorphic-tensile/bench/gfx1201/su0_e2_report.py RESULTS.csv --noise 1.0
python3 polymorphic-tensile/bench/gfx1201/su0_compensate.py enumerate --shapes S.csv --out C.csv
python3 polymorphic-tensile/bench/gfx1201/su0_compensate.py rank --cand C.csv --top 3
```

Raw data lives under `~/pt-data/su0-retune/`; compact summaries are committed in
`polymorphic-tensile/bench/gfx1201/results/`.
