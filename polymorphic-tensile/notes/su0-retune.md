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

*(Tasks 1-5 to follow.)*
