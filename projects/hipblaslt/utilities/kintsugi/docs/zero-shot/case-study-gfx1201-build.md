# The gfx1201 build in numbers

This page belongs to the [gfx1201 case study](case-study-gfx1201.md) and holds its CPU-side
measurements. It describes the libraries of the final build, what they cover, what their selection
checks recorded, what the build cost and what its audits saw. The last section reports what a
search selects in the wider search space that followed the experiment. Read it for the numbers
behind the case study. The GPU measurements are on
[their own page](case-study-gfx1201-evaluation.md).

The case study names the builds. The final build is the last of eight, and the last development
build and the first frozen build precede it.

## The final build

The final build holds 36 libraries, one per problem type and layout, with 4,532 kernels in total.
TensileLite's loader and the build's own check accepted all 36.

| Problem type | NN | NT | TN | TT | Total |
|---|---:|---:|---:|---:|---:|
| fp32 (MAC kernels) | 7 | 4 | 4 | 5 | 20 |
| fp64 (MAC kernels) | 7 | 3 | 7 | 7 | 24 |
| fp16, bf16 (each) | 149 | 140 | 143 | 174 | 606 |
| int8 | 153 | 138 | 139 | 146 | 576 |
| fp8, bf8, fp8 with bf8, bf8 with fp8 (each) | 169 | 146 | 175 | 185 | 675 |

Some properties of these libraries follow from gfx1201 itself.

- On gfx1201, fp32, fp64 and the complex types are built from MAC kernels, which use vector
  multiply-accumulate instructions. Every other type uses the WMMA 16x16x16 matrix instruction.
- The default epilogue was left out for fp64 and int8. TensileLite takes no epilogue with a double
  compute type and has no bias for an integer compute type.
- Origami's gfx1201 profile gives identical costs within a type group. fp16 and bf16 therefore got
  identical libraries, and so did the four 8-bit float types.
- The 28 MI libraries hold exactly the kernels of the first frozen build, because the fix between
  the two builds affects only MAC kernels.

The count of kernels follows from the selection rules, which put no cap on it. An MI library holds
138 to 185 kernels. Libraries built through the MCP before the zero-shot process existed minimized
the count and held 1 to 12.

## Coverage

The final build covers 9 of the 32 problem types that gfx1201 supports, which is 36 of the 138
required pairs of type and layout. It never enumerated problem types. It iterated over 13
hand-written input labels, each pinned to one output. Floats kept their type, int8 wrote int32, and
every 8-bit float wrote bf8. It built the 9 that probed legal. The 23 types it left out are 21 real
types, for example f8 to bf16, f8 to f16, f16 to f32 and i8 to i8, and the complex types `f32c`
and `f64c`. The product test set of the second evaluation has rows for f8 to bf16, so no zero-shot
library served them.

Checked again with the [problem-type coverage check](coverage-check.md), the job of the final build
has 36 pairs covered and 102 uncovered, so the check does not pass. The job record of the final
build predates the check and is unchanged.

[Problem types](problem-types.md) describes the enumeration that replaced the list. It probes 132
type labels in 538 pairs of label and layout. On gfx1201 it finds 32 supported types and 100 that
are not supported. The 138 required pairs are 30 types in 4 layouts and 2 complex types in 9. The
reasons for the 100 are these.

| Count | Reason |
|---:|---|
| 72 | Types with an fp6, bf6 or fp4 input. The target has no instruction family for them |
| 21 | FNUZ fp8 types. gfx1201 uses the OCP encoding |
| 4 | int8 with an f32 compute type. The assembler rejects `v_wmma_f32_16x16x16_iu8` |
| 2 | Types the hipBLASLt API cannot request |
| 1 | TF32 math. The assembler rejects `v_wmma_f32_16x16x16_xf32` |

The probes of the request forms and of the MX cases found this on gfx1201.

- `OutputAmaxD` and grouped GEMM assemble for every supported type and layout.
- Of the swizzled inputs only a swizzled A in the TT layout assembles. TN stops in TensileLite's
  kernel writer.
- No MX case is supported and none is left undetermined. The assembler has no scaled matrix
  instruction, and the 4-bit and 6-bit types have no instruction family.

## Selection checks

Each library records a selection check, which compares model forecasts of throughput loss with
fixed limits. The limits are 0.05 for the worst size and 0.03 for the 95th percentile. The check
controls when the search stops, and a library is published whatever it says.

| Statistic of the 28 MI libraries | Value |
|---|---|
| Unseen sizes, worst throughput loss | 0.122 to 0.303 |
| Unseen sizes, 95th percentile | 0.024 to 0.049, at or below 0.03 in 8 libraries |
| Training sizes, worst throughput loss | at most 0.05 |
| Training sizes, mean in the final round | 0.001842 to 0.003090 |
| Unseen sizes, largest means | 0.006070 (int8 TN) and 0.006603 (fp8 with bf8, NN) |
| Worst-case search, worst throughput loss | 0.187 to 0.343 |
| Worst-case search, sizes above the limit | 424 to 524 per library |
| Sizes no selected kernel serves | 0 |
| How the rounds stopped | 18 by resource cutoff, 10 by no progress |

For the 8 MAC libraries the worst throughput loss on unseen sizes was 0.783 to 0.896 on the
roofline model, and the worst-case search found 2,346 to 3,427 sizes above the limit. None of the
36 selection checks recorded a passing round. Under the job verdict that the
[overview](overview.md#what-built-means) defines, such a job reads `checks_failed`.

The numbers below come from the last development build. They show how the parts of the selection
behave at this scale.

- The mean throughput loss on the training sizes in the final round was 0.001975 to 0.003517 across
  the MI libraries.
- Rounds are not monotone. For bf16 NN the worst throughput loss on unseen sizes went from 0.148 to
  0.260, 0.184, 0.148 and 0.112 over five rounds. The 95th percentile rose from 0.030 to 0.040, the
  kernel count from 119 to 140, and the worst-case throughput loss fell from 0.277 to 0.192. The
  extra rounds cost about as much as the first.
- The online bound was 0.996483 to 0.998025 of an upper bound of 1 across the 28 MI libraries. At
  this scale it restates the mean efficiency.
- The minimum cover was 128 kernels for fp16 and bf16 NN, 131 for the 8-bit float types in NN and
  135 for int8 NN. The selected sets held 140, 143 and 143. For fp16 NN the greedy floor cover
  already used 138 kernels and the refinement added 2.
- The fp32 TT library routed sizes by 2 bands of arithmetic intensity, with the edge at 15.8749.
  Routing efficiency went from 0.806303 to 0.819870 and the worst routing throughput loss from
  0.767837 to 0.724548. The fp32 NT library of the first frozen build used 15 bands. The final
  build used none. The band route takes at most 24 bands, and that limit applies to this route
  only.
- The bf16 NN search counted 1,083 legal and 845 refused parameter sets. Of those, 429 legal and
  403 refused ones were starting kernels. The whole synthesis made 2,694 generator derivations.
- One MI library took about 9 to 10 million Origami calls.

## Build cost

Both builds below ran 8 worker processes on one workstation.

| Build | Libraries | MCP job, start to end | Driver | Per library |
|---|---:|---:|---:|---|
| The last development build | 36 | 4,221.50 s | 3,993.14 s | 244.30 to 1,072.73 s |
| The final build | 36 | 3,933.21 s | 3,931.40 s | 242.35 to 1,172.36 s |

The first time is from the client's `build-result.json`, the second from `zero-shot-job.json` and
the range from the per-layout records. The median was 937 s for an MI library and 468 s for the
others, which is why a build starts MI libraries first.

A library's process peaked at 318 to 390 MB in builds of a single library, and at up to 690 MB for
an MI library in a full build. The problem-type matrix of gfx1201 takes about 8 minutes of CPU. The
first library request to a server that has just started computes it before it answers.

## Isolation evidence

The session of the final build was traced with `strace` and guarded by the read guard.

| Source | Count |
|---|---|
| Trace lines | 1,270,361 |
| Processes in the trace | 6,685 |
| Distinct paths in the trace | 4,773 |
| Violations or denied metadata touches the trace review reported | 0 |
| Read-guard events of the server | 1,075 |
| Read-guard events of the workers | 11,242 |
| Read-guard violations | 0 |
| YAML files opened | 37 |

All 37 YAML files were the job's own files or TensileLite's `known_bugs.yaml`. No library was
withdrawn. These counts are evidence for this build only. [Limitations](limitations.md) says what
the read guard and the trace review can and cannot see.

The job was frozen less than eight minutes before the GPU build of its evaluation started. The
order was checked against the scheduler's accounting, with the cluster's clock offset converted. One
diagnostic GPU job of the first frozen build was allocated while the final build was being
synthesized. It was cancelled after 7 s of staging, before any GPU work, and submitted again after
the freeze. There is no evidence that any result entered the synthesis of the final build.

## The wider search space

The final build searched a hand-written set of parameters. After it, the searched parameters were
taken from TensileLite's parameter-space catalog, and each feature value is probed on the target.
[Kernel space](kernel-space.md) describes the rules. The results in this section are from the CPU
only. The throughput losses are forecasts of the model, and no kernel of these searches was timed
on a GPU.

When the space was widened, the catalog held 206 solution parameters and the 17 keys that a matrix
instruction converts to. Of these, 32 were searched, 174 pinned and 17 excluded. An MI library of
gfx1201 starts from 832 kernels. The feature values add 224 parameter sets for fp16, of which 160
are legal.

The probe of the search space found the following on gfx1201, in the NN layout.

| Target | Feature values that are searched | Not taken |
|---|---|---|
| fp16, MI kernels | Stream-K 3, 4 and 5, `DirectToVgprA`, `DirectToVgprB`, `SourceSwap`, `TransposeLDS` 0 and 2, `LDSTrInst`, `LocalSplitU` | `DirectToLds`, which TensileLite refuses with "DirectToLds not supported on ISA". The subtile implementation and dual-issue are dropped. One instruction shape is usable |
| fp32, MAC kernels | Stream-K 3, 4 and 5, dual-issue, `LocalSplitU` | `DirectToLds`, `DirectToVgprA` and `DirectToVgprB`, for which the generator raises `KeyError`. `SourceSwap`, for which the kernel writer raises. `LDSTrInst`, refused with "LDSTrInst + ExpandPointerSwap not supported". The subtile implementation and `TransposeLDS` are dropped |

A search with the default budget of 40 x 48 and four extra rounds selected the following in the NN
layout. The counts are taken from the derived state of each kernel.

| | gfx1201 fp16 | gfx1201 fp32 | gfx950 fp16 |
|---|---:|---:|---:|
| Selected kernels | 133 | 9 | 145 |
| Unseen throughput loss, worst and 95th percentile | 0.103 and 0.031 | 0.500 and 0.177 | 0.205 and 0.026 |
| Instruction shapes | 1 | none (vector) | 4, with 49, 38, 42 and 16 kernels |
| Stream-K 3, 4 and 5 | 27, 22 and 36 | 9, 0 and 0 | 38, 5 and 50 |
| `LocalSplitU` 2 and 4 | 10 and 1 | 0 | 8 and 0 |
| `DirectToLds` | not taken | not taken | 29 |
| `DirectToVgprA` and `DirectToVgprB` | 12 and 1 | not taken | 0 and 0 |
| `SourceSwap` | 69 | not taken | 64 |
| `TransposeLDS` 0 and 2, as requested | 6 and 32 | not taken | 7 and 8 |
| `LDSTrInst`, as requested | 14 | not taken | 54 |
| Dual-issue | not taken | 8 of 9 | not taken |
| Largest wave tile | 10 | none | 11 |

The ninth fp32 kernel has a 2 x 5 tile, where the generator drops dual-issue. An fp32 build with
`UseDualFMAC = 0` holds the same nine kernels, with the same parameter sets and macro tiles,
without the dual-issue form.

With the hand-written parameters of the final build, gfx1201 fp16 NN had 149 kernels at 0.133 and
0.041, and fp32 NN had 7 kernels at 0.783 and 0.573. Each loss is taken against the shortlist of
its own build. The lower losses of the wider space therefore do not show that its libraries are
faster. They show that the search still covers its own shortlist when the space is wider.

The audit of the pinned parameters set other registry values on two legal kernels of each target
and compared the model's utility.

| Target, NN | Pinned parameters | Values tried | Refused | Same kernel | Blind | Never better | Better somewhere |
|---|---:|---:|---:|---:|---:|---:|---|
| gfx1201 fp16 | 156 | 737 | 202 | 229 | 268 | 38 | none |
| gfx1201 fp32, roofline | 157 | 739 | 211 | 225 | 274 | 18 | `GlobalSplitU` above 32 and `MaxOccupancy` 1. Three values crashed the generator |
| gfx950 fp16 | 157 | 739 | 200 | 230 | 256 | 52 | `LDSTrInst` on, by 2 % |

The gfx950 row was audited before `LDSTrInst` became a searched parameter. Origami ranked
`TransposeLDS = 2` up to 8 % higher on gfx1201 and `LDSTrInst` 2 % higher on gfx950, which is why
both became searched parameters. The two preferences of the roofline are not followed. The roofline
counts a fixed split above 32 as that many concurrent workgroups, and it charges the whole resident
set of a compute unit to a launch of one tile. No measurement supports either.

## Related pages

- [The case study](case-study-gfx1201.md) says what the builds showed and what changed as a result.
- [The GPU evaluation](case-study-gfx1201-evaluation.md) has the timings of these libraries.
- [Problem types](problem-types.md) and the [coverage check](coverage-check.md) describe the
  enumeration and the check behind the coverage numbers.
- [Kernel space](kernel-space.md) and [starting kernels](starting-kernels.md) describe the search
  space.
- [Selection](selection.md) and [selection check](selection-check.md) define the statistics.
- [Workers and budget](workers-and-budget.md) describes how a build uses its CPUs.
- [Read guard](read-guard.md) describes the audits.
