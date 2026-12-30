# The GPU evaluation of the gfx1201 libraries

This page belongs to the [gfx1201 case study](case-study-gfx1201.md). It reports how the frozen
libraries were timed on GPUs, and what was measured. There were two evaluations. The first compared
the libraries with the shipped ones on sizes drawn for that purpose. The second timed the product
team's out-of-box test set. Read this page for the numbers and the conditions they were measured
under.

Both evaluations ran as scripts outside Kintsugi, before its evaluation tools existed. Every GPU
step ran after the freeze. Each evaluation checked the frozen logic files against
`libraries.sha256` before it built from them. The libraries were copied, never edited, and no
result returned to the build that produced it.

Both evaluations also ran the bench's strict verification, and this page reports what it found. The
procedure in the [runbook](runbook-evaluation.md) plans no correctness test. Kintsugi takes a
configuration TensileLite accepts as valid, and a kernel that computes a wrong result is a
TensileLite codegen or validation bug, to be fixed there.

The case study names the builds. The final build is the one evaluated here. The first frozen build
and the last development build precede it.

## The first evaluation, against the shipped libraries

### Sizes

The size generator refused to run unless the job's `FROZEN` marker existed or it was given
`--allow-unfrozen`. It derived its seed from a hash of a domain name and of the digest of the
frozen library list. For each pair of type and layout the set held the following sizes, and one
size can carry several tags.

| Tag | Sizes |
|---|---|
| Sealed | 16 log-uniform draws and 4 draws from boundary strata, capped at a product of M, N and K of 2^37 and at an fp64 footprint of 14 GiB |
| Above the limit | Up to 4 worst-case sizes above the limit that the synthesis records name |
| Continuity | The sizes of an earlier evaluation of count-minimizing libraries, on one layout per type |
| Extra | Two sizes next to a case with an output rounding difference, and four fresh int8 cases |

That makes 1,302 cases. Of them 1,268 are primary, which means both sides pass strict verification.
Membership in the primary population therefore depends on observed results.

The final build was evaluated on the sizes of the first frozen build. The two size manifests are
identical byte for byte and name the domain, the list digest and the seed of the first frozen
build. That build's evaluation of this set had found the defect in vector kernels. All 144 measured
cases at sizes above the limit come from the first frozen build. Of them 123 also appear in the
lists of sizes above the limit that the final build recorded, which keep at most eight per library
(112 for MI libraries, 8 for fp32 and 3 for fp64).

The evaluation of the final build is therefore a paired follow-up after a generator fix and not an
independent blind test. In the procedure of the runbook, the evaluation sizes of a job are drawn
from its own frozen libraries.

### Trees, timing and checks

Two trees were built from the same source. They differed only in the gfx1201 logic of the built
problem types. The script that replaces the logic files must walk every CU directory and chip-ID
directory of the architecture. The base tree was older than the develop tree of the second
evaluation.

Every case was run with `--verify_strict`, three times for the cases marked for a repeat. Every
case was timed, cases that failed verification included.

- Timing used five interleaved `--adaptive` repetitions per side, and the side that ran first
  alternated. The ratio of a case is the median throughput of the zero-shot side over the median
  throughput of the shipped side.
- A fixed count, `-i 48 -j 4`, had been bimodal with a spread of up to 29 %, and noise decided
  between fast kernels.
- A spread test, `(max - min) / median <= 0.05` on each side, is reported as a sensitivity
  analysis. It removes no case from the primary population, and 60 primary cases exceed it.

The analysis checked each case for completeness (one or three verifications and five numbered
timings per side), identical options and problem on both sides, and the launched kernel. The UID of
a timing had to equal the UID of its verification and come from the right library. Fallbacks and
cases without a solution are reported apart.

Each case of type, layout, M, N and K has equal weight. The aggregate, per type and over all types,
is the geometric mean, `exp(mean(log ratio))`. Comparisons between builds are joined on identical
cases only.

### Hardware

The evaluation ran on gfx1201 nodes of a cluster. The device names in the first repetition of the
36 pairs were 3 R9700, 3 RX 9070 XT and 30 generic "AMD Radeon Graphics". The run did not restrict
itself to one model. The GPU build staged its trees on node-local storage, and the digests of the
staged libraries were logged.

The job script recorded the exit status and did not retry. About 4 % of bench launches on a local
workstation die from signals, and one cluster node once hung at its first verification until a
900 s time-out. Launching again only after a signal death is a suggested policy for later runs.

### Results

The ratios are geometric means of zero-shot throughput over the throughput of the shipped library
of the base tree, with the launched kernel checked by UID. They were recomputed from the per-size
records. The sealed draws are the ones the section on sizes describes. They were drawn for the
first frozen build, so they were not fresh for the final build.

| Population | Cases | Distinct sizes | Zero-shot over shipped |
|---|---:|---:|---:|
| All timed | 1,302 | 840 | 1.104619 |
| Primary (both sides pass strict verification) | 1,268 | 829 | 1.111353 |
| Primary without fp64 | 1,124 | 742 | 0.998589 |
| Primary with a spread of at most 0.05 on each side | 1,208 | 813 | 1.118242 |
| Sealed draws, primary | 710 of 720 | 710 | 1.183687 |
| Sizes above the limit | 144 of 144 | 66 | 1.046792 |
| Continuity subset | 409 of 432 | 48 | 1.019727 |
| MI types only | 980 | | 1.066863 |
| fp32, fp16 and bf16 only | 432 | | 0.929910 |

| Type, primary cases | Zero-shot over shipped |
|---|---:|
| fp32 | 0.637 |
| fp64 | 2.562 |
| fp16 | 1.104 |
| bf16 | 1.144 |
| int8 | 1.063 |
| fp8 | 1.068 |
| bf8 | 1.012 |
| fp8 with bf8 | 1.030 |
| bf8 with fp8 | 1.045 |

The fp64 ratio does not mean the zero-shot fp64 library is uniformly fast. The shipped gfx1201
fp64 logic of the base tree is small, with one or two Equality solutions per layout. An upstream
pull request that was open during the evaluation (#18329) replaces that logic. On its cases at
sizes above the limit the zero-shot fp64 library measured 0.417, and one NT case measured 0.10.

The joined comparisons take the geometric mean before and after on the matched cases.

| Comparison | Matched cases | Before | After |
|---|---:|---:|---:|
| Count-minimizing libraries to the final build | 364 | 0.706098 | 1.029595 |
| The same, fp32 only | 48 | 0.629 | 0.669 |
| The same, int8 only | 4 | 0.872081 | 0.769186 |
| The last development build to the final build | 409 | 1.037501 | 1.019727 |

In the first row the 8-bit types were at 0.55 to 0.58 before and at 0.95 to 0.97 after. The four
int8 cases are too few to conclude from. The count-minimizing libraries themselves measured 0.707388
over 366 eligible cases. Against the final build, 45 cases became eligible and 2 were lost.

### Kernel match

The kernel match replays the runtime's pick on the CPU and compares it with the UID the GPU
launched. [The dispatch replay](dispatch-replay.md) describes the replay.

| Build | Cases matched |
|---|---|
| The last development build, replayed with the corrected scorer | 468 of 468 |
| The first frozen build | 1,291 of 1,302 |
| The final build | 1,299 of 1,302 |

The 3 misses of the final build are at TN 128x4096x4096, for fp8, bf8 and bf8 with fp8. A
diagnostic of the same size in the first frozen build found that Origami's own order put the
launched kernel second, 0.44 % behind. That is consistent with a near tie and does not prove the
cause of the misses.

The cases launched 731 distinct zero-shot kernels, 718 of them on primary cases, out of 4,532
generated kernels. Most generated kernels have not run on a GPU.

### Strict verification

Of the 1,302 cases, 24 failed strict verification on both sides, 6 only with the zero-shot
libraries and 4 only with the shipped ones. That is 30 against 28. For fp8 alone it was 4 against
1. fp32 passed 144 of 144 after the vector kernels were fixed in TensileLite. The bench's
`validation.failures` is a count of checks. It does not count elements.

The 6 failures that only the zero-shot libraries have are cases with a bf8 output. Each has one bad
element, one step of the 8-bit output off. They were diagnosed as output rounding that depends on
the data. The evidence is as follows.

- A repeat of six cases in the first frozen build passed with exact `rand_int` data, and the
  shipped library failed some of the same sizes with `trig_float` data.
- That repeat included fp8 with bf8, NT, 3671x127x11197, which fails on both sides in the final
  build. It left out fp8 TN 4096x11008x4096, which a diagnostic of the last development build
  covered.
- The MI kernels are identical in the first frozen build and the final build, which is why the
  diagnosis carries over. The six failures of the final build were not all run again, and the
  accumulators before the conversion were never reconstructed.

The failures stay outside the primary population, and the diagnosis has not been signed off.

### How to read the first evaluation

- On the older base tree, libraries built on the CPU without existing logic are near parity with
  the tuned shipped logic over the MI types (1.067) and below it on fp32, fp16 and bf16 together
  (0.930).
- The ratio over all types, 1.111, is carried by fp64. Without fp64 it is 0.999.
- fp32 is behind. The roofline, which has not been validated, is the leading explanation.
- The evaluation gives no bound on throughput loss. The selection checks are statements about the
  model, and none recorded a passing round.
- It covers 9 of the 32 supported gfx1201 types, which is 36 of the 138 required pairs.
- The evaluation sizes were those of the first frozen build.

## The second evaluation, on the product out-of-box test set

The second evaluation asks how the final build scores on the product dashboard's own out-of-box
test set, measured the way the product team measures it.

### Setup

| Variant | Library |
|---|---|
| dev | A develop tree newer than the base tree of the first evaluation |
| devpr | dev with four gfx1201 logic pull requests applied that had not merged (#16616, #17104, #18438 and #18446). A fifth, #14975, was tested separately |
| zs | dev with its 60 gfx1201 logic files for the built problem types replaced by the 36 frozen files |

zs was timed with the same binary as dev, so the two differ only in `HIPBLASLT_TENSILE_LIBPATH`.

### Method

The method is an adaptation informed by the product dashboard. It was reconstructed from the
workbook, the dashboard's pages and the stored runs per row, because the product team's own
tooling was not available.

| Setting | Value |
|---|---|
| Solution selection | `--algo_method heuristic --requested_solution 1` |
| Scalars | alpha 1, beta 0 |
| Data cache | `--rotating 512` |
| Initialization | `--initialization trig_float`, an owner instruction that the database does not record |
| Iterations | `--cold_iters J --iters J`, with J per row from the rule below |
| Other | no flush, the host timer, a 128 MiB workspace, clocks not pinned |

The count J follows an inferred rule, with times in seconds, batch count `b` and element sizes `s`
in bytes.

```
J         = max(1, ceil(100 ms / (max(T_compute, T_memory) + 6 us)))
T_compute = 2 * m * n * k * b / (ops_per_clock_per_CU * 2.35e9 * 64)
T_memory  = b * (m * k * s_A + n * k * s_B + m * n * s_D) / 644.6e9
```

`ops_per_clock_per_CU` is 256 for f32, 1024 for f16 and 2048 for f8. These are constants of the
R9700 and they are inferred. With the constants of an MI355X the rule reproduces only 21 of 3,650
stored counts.

### Measurement and metrics

- Each row ran as one process per variant, the variants back to back on the same GPU in rotating
  order.
- Only R9700 nodes with 32 GB ran rows.
- Each job had to prove which library it loaded, with `HIPBLASLT_LOG_LEVEL=4` and digests of the
  library directory.
- The launched kernel was checked by UID as in the first evaluation.
- The evaluation ran in stages. From the third stage on it unset the `TENSILE_*` and
  `HIPBLASLT_*` selector variables and logged them explicitly.

The ratio of a row is the throughput of zs over the throughput of the baseline, and rows are
aggregated by the geometric mean. The 10th, 50th and 90th percentiles are reported with it. A win
or a loss is a ratio more than 2 % from 1, and a tie is one within 2 %. A flip is a row that is
more than 5 % faster in one pass and more than 5 % slower in the other.

### Results

Of 4,910 rows, 3,520 were measured. The first row of the table is not filtered for correctness. It
includes every one of the 2,300 timing rows of fp32, fp16 and bf16, 575 per transpose.

| Scope | Rows | zs over dev | zs over devpr | devpr over dev |
|---|---:|---:|---:|---:|
| The built types (fp32, fp16, bf16), all timed | 2,300 | 0.895846 | 0.894208 | 1.001832 |
| fp32 | 700 | 0.753 | 0.753 | 1.000 |
| fp16 | 800 | 0.969 | 0.967 | 1.003 |
| bf16 | 800 | 0.963 | 0.961 | 1.002 |
| TF32X3, which uses the same fp32 logic | 700 | 0.760 | 0.760 | 1.000 |
| F8, a control | 520 | 1.000 | 0.881 | 1.135 |

The F8 rows are a control. They do not measure a zero-shot library. The final build's f8 library
writes bf8, so zs served the F8 rows of the product set, which write bf16, with develop's logic. Of
the 520 rows, 514 fall within 2 % of 1, which shows that the tie band is meaningful.

Over the 2,300 rows the 10th, 50th and 90th percentiles of zs over dev are 0.700, 0.917 and 1.088.
There are 382 wins, 314 ties and 1,604 losses. The rows show three patterns.

- fp16 and bf16 win at long K. The category "large K, very small M and N" is at 1.288 with fp32
  included, 1.489 for fp16 and 1.480 for bf16. Single rows reach 3 to 5.
- Large square shapes and batched shapes lose 5 to 15 %.
- Small and skinny fp32 rows are at 0.18 to 0.31. The fp32 library of the final build has 4 to 7
  solutions per transpose, and develop has 78 to 83.

100 fp32 rows and 100 TF32X3 rows were not measured, because the device ran out of memory. TF32X1
and the MX types had no solution on develop in representative probes.

Three variations of the method changed the ratio little. The selections were identical across the
passes.

| Variation | Rows | zs over dev |
|---|---:|---:|
| Primary pass, all timed | 2,300 | 0.895846 |
| `--flush` on | 2,300 | 0.903404 |
| A warm-up of `ceil(J / 5)` | 2,268 | 0.896558 |
| Rows where both sides pass strict verification | 1,455 | 0.922026 |

Strict verification against dev, on the same 2,300 rows, ended as follows.

| Outcome | Rows |
|---|---:|
| Both pass | 1,455 |
| Both fail | 81 |
| Only zs fails | 10 |
| Only dev fails | 2 |
| Not verified | 752 |

- All 752 rows that were not verified were ties or losses, with a geometric mean of 0.843487. A
  filter to verified rows therefore raises the ratio.
- Of the 382 wins, 349 passed on both sides, 31 failed on both, and 2 failed only with zs.
- The 10 rows that only zs fails are fp32 with M or N of 1 and a very long K. Their norm error is
  1.5e-5 to 4.4e-5 against a limit of 1e-5, and develop's is about 1e-6. The order of accumulation
  is a hypothesis for the difference.

### Why the two evaluations differ

The first evaluation measured 1.111 and the second 0.896. Three things differ between them.

- The mix of types. The product set has no fp64, which carries the ratio of the first evaluation
  over all types, and no int8 or bf8. On fp32, fp16 and bf16 alone the first evaluation already
  measured 0.930 over 432 cases.
- The mix of sizes. The product set is heavy in large, batched and skinny shapes.
- The baseline. The second evaluation compares with a newer develop tree.

The size mix, the verification filters, the devices, the methods and the baseline all changed
together, so the two evaluations cannot isolate the effect of the newer develop. Both agree that
fp32 is the weak type. A GPU evaluation of all supported types on freshly drawn evaluation sizes
against a current baseline has not been run.

### What running it showed about the bench

- The bench of that develop tree has no `--output_json`.
- `--flush` takes no value. `--flush true` made a whole pass exit with status 255 while Slurm
  reported the job as completed.
- The bench exits 0 on `NO solution found!`, so classify a row by its text and not by the exit
  status.
- Rank extremes only after balanced repeats. A "maximum" of 10.8 was one slow run of develop.
- Attempt every row, and do not exclude rows by modelled memory. 64 of 264 rows modelled as too
  large ran.

## From this method to the default methodology

The default methodology of an evaluation plan follows the method of the second evaluation.
[Evaluation methodology](evaluation-methodology.md) describes that default. It relates to the two
evaluations as follows.

- It fixes the iteration count per case, as the second evaluation and the product recipe do. The
  first evaluation timed five adaptive repetitions, and no product lane uses the adaptive mode.
- It takes the device limits behind the iteration rule from the nominal values Kintsugi holds for
  the job's architecture. The second evaluation used the limits of its own device, so a case can
  get another count under the default.
- It leaves the instruction-cache flush off and warms up for as many iterations as it times. The
  second evaluation measured both alternatives, which moved the aggregate from 0.896 to 0.903 and
  0.897.
- Its timing command clears `HIPBLASLT_TUNING_FILE` and the two selector variables that the second
  evaluation cleared.
- Its load proof asks for what the second evaluation recorded, which is one launch per side with
  `HIPBLASLT_LOG_LEVEL=4` and the digests of the library directory.

Two conditions of the second evaluation are not settings, because a plan cannot observe them. Both
sides ran back to back on one device with the first side alternating, and the clocks were not
pinned.

## A TensileLite defect seen on gfx1201

A later probe of large sizes on an R9700 found one defect in TensileLite's buffer-load kernels. A
split that the caller sets wraps the 32-bit step of a buffer load. The step is the leading
dimension times the split, times `DepthU`, times the element size, and
`BufferLoadOffsetLimitCheck` bounds it without the split. A request whose step reaches 2^32 is
admitted, and its result is wrong.

The case was fp64 NN with `--splitk 4`, M and lda of 4,194,304, N of 1 and K of 256. The kernel
with `DepthU` 32 returned a norm error of 0.43 under strict verification, on exact integer inputs
with alpha 1 and beta 0. The defect is TensileLite's to fix, and Kintsugi adds no rule or
workaround for it.

## Two TensileLite defects seen on gfx950

Two more defects were seen on an MI350X (gfx950), in kernels that read their operands through
buffer offsets, under strict verification on exact integer inputs with alpha 1 and beta 0. They
are TensileLite's to fix as well.

A kernel faults within 8 of the offset limit. For fp64 NN with M and N of 16, the first pick of
the shipped library ended in an illegal memory access at each K tried from 33,554,424 to
33,554,431, the largest K it admits, and was exact from 33,554,417 down.

One fp32 TN kernel is wrong whenever it is admitted, which is when M or N is below 4. It has
`MatrixInstruction [4, 4, 1, 16]`, a macro tile of 4x64 and `DepthU` 16. Launched by its solution
index with M and N of 2 and K of 1000, it returned two of the four results wrong.

## Related pages

- [The case study](case-study-gfx1201.md) says what was built and what changed as a result.
- [The evaluation runbook](runbook-evaluation.md) is the procedure that replaced the scripts of
  these evaluations.
- [Evaluation methodology](evaluation-methodology.md) describes the default timing recipe.
- [Scoring](scoring.md) describes the roofline, and [the dispatch replay](dispatch-replay.md)
  describes the replay of the runtime's selection.
- [Limitations](limitations.md) says what the evaluation tools do not cover.
