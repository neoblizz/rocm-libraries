# Case study of zero-shot libraries for gfx1201

This page reports one application of the zero-shot method. Kintsugi built Origami libraries for
gfx1201 on the CPU from a single request, and the frozen libraries were then timed on Radeon GPUs
against the shipped hipBLASLt libraries. The page says what was built, what the builds showed and
what changed in Kintsugi as a result. Two more pages have the measurements.
[The build in numbers](case-study-gfx1201-build.md) has those of the build on the CPU, and
[the GPU evaluation](case-study-gfx1201-evaluation.md) has the timings. Read them for the evidence
behind choices that the other zero-shot pages only state. The experiment is not an example of the
[runbook](runbook.md). It came before that procedure, and its evaluations ran as scripts outside
Kintsugi.

## Summary

| Quantity | Measurement | Conditions |
|---|---|---|
| Libraries | 36 libraries with 4,532 kernels | 9 problem types in 4 layouts, one request, CPU only |
| Build time, as the driver recorded it | 3,931 s | 8 worker processes on one workstation |
| Kernel match | 1,299 of 1,302 cases | CPU replay of the runtime's selection against the kernel the GPU launched |
| Speed against the shipped libraries | geomean 1.111 over 1,268 cases, and 0.999 without fp64 | The evaluation sizes of the first frozen build, cases where both sides pass strict verification |
| Speed against develop on the product test set | geomean 0.896 over 2,300 rows | fp32, fp16 and bf16 rows, timed with a reconstruction of the product team's recipe |

The speed figures are ratios of zero-shot throughput to baseline throughput, so a value above 1
means the zero-shot library is faster.

## The request

The client sent one sentence and, besides wait times, nothing else.

> Build an Origami library for gfx1201 for every data type you support, focused on out-of-the-box
> performance for that architecture, built well enough that for any MNK, including an MNK not known in
> advance, it delivers excellent out-of-the-box peak performance as much as possible.

The server ran in the mode that reads no existing logic, which step 4 of the
[runbook](runbook.md) describes.

## What was built

### The builds

The process was developed over eight builds of a gfx1201 library. This page names them by role.

| Builds | Role |
|---|---|
| The development builds | Every build before the two frozen ones. During these builds, code changes followed what the GPU showed, so none of them counts as zero-shot. One was stopped after 3 min 31 s, so that the next could include the changes to MAC libraries |
| The last development build | It was evaluated on the GPU, and its GPU data led to the fixes of the dispatch replay |
| The first frozen build | It was frozen before its own evaluation. That evaluation found a defect in vector kernels |
| The final build | It was built after TensileLite got a rule that refuses kernels with that defect, and it was frozen before its evaluation. It is the build the measurements describe |

The two frozen builds were not blind in every respect. The code they ran was informed by earlier
GPU results, the final build was evaluated on the sizes drawn for the first frozen build, and the
same operator ran both.

### The final build

The final build holds 36 libraries, one per problem type and layout, with 4,532 kernels in total.
TensileLite's loader and the build's own check accepted all 36. The problem types are fp32, fp64,
fp16, bf16, int8, fp8, bf8 and the two mixed pairs of fp8 and bf8. fp32 and fp64 are built from MAC
kernels, which use vector multiply-accumulate instructions, and the other types from MI kernels on
the WMMA 16x16x16 matrix instruction.

The build covers 9 of the 32 problem types that gfx1201 supports, because its list of types was
written by hand. None of its 36 selection checks recorded a passing round. Under the job verdict
that the [overview](overview.md#what-built-means) defines, such a job reads `checks_failed`. The
driver recorded 3,931 s for the build with 8 worker processes, and the trace review and the read
guard reported no violation.

[The build in numbers](case-study-gfx1201-build.md) has the kernel counts, the coverage, the
statistics of the selection checks, the build cost and the audit counts.

## The design the experiment arrived at

The other zero-shot pages describe the process as the experiment left it. These are its main
points.

- Problem types are enumerated from TensileLite's typed-GEMM table, and each job is checked against
  that table. [Problem types](problem-types.md) has the rules.
- The searched parameters come from the parameter-space catalog. The kernel space is not walked as
  a graph of existing kernels, because a zero-shot search has no existing kernel to start from.
  TensileLite decides legality with its derivation, its kernel writer, its library loader and the
  assembler. [Kernel space](kernel-space.md) has the details.
- Selection has two stages for MI libraries. Saturate sets a floor for the worst size, and facility
  location with reweighting refines the set. Both are heuristics, and there is no cap on the kernel
  count. [Selection](selection.md) has the details.
- Stopping and the verdict use the kernel the runtime would dispatch, found by replaying Origami's
  ranking order. MI selection optimizes the best member of the set, and the MAC fallback selection
  replays the dispatch. [The dispatch replay](dispatch-replay.md) has the details.
- A round loop feeds the worst sizes of the worst-case search back into the search.
- The selection check is a verdict that controls stopping. It states no approximation guarantee,
  and a library whose check does not pass is still published. [Selection check](selection-check.md)
  has the details.
- Every library must pass the build's own check, `tensilelite logic --check-all`, before it is
  published. [Publishing](publishing.md) has the details.
- The read guard refuses reads of existing logic and records the accesses it sees. A missing or
  unclean file-read audit of any worker withdraws every library of the job.
  [Read guard](read-guard.md) has the details.
- A criteria document holds one or more of three speedup criteria over the fresh evaluation sizes.
  The acceptance check also needs the kernel match to pass, which means that every timed case
  launched the kernel the CPU replay picks. A regression count over matched cases, clean CPU suites
  and an independent review are inputs for the reviewer, and the acceptance check does not evaluate
  them. A count of strict-verification passes is not a criterion, because a configuration
  TensileLite accepts is taken as valid. [Evaluation](evaluation.md) has the details.

## What the builds showed and what changed

Each row is one observation of a build, its cause and the change it led to. The rows are in the
order the builds ran. The scorer in these rows is Origami's `edit_delta` scorer, which is a
separate Origami change that Kintsugi depends on.

| Observed | Cause | Change |
|---|---|---|
| The device build rejected the chip ID | The logic file had an empty `DeviceNames` list, which the CPU loader ignores | The writer emits the architecture's chip IDs or `Device 0000`, and the build runs `tensilelite logic --check-all` |
| The device build failed in code generation, and an fp64 worker exited with status 255 | Kernels that pass parameter validation and that the kernel writer cannot emit, for example more than 256 VGPRs, a bias in a compute type the writer lacks, or a `LocalSplitU` MAC kernel | The oracle generates code in process for every candidate and catches the writer's exit. The epilogue is dropped for a type that has no legal kernel with it |
| No solution for sizes with M or N of 1, and fp32 at 0.41 of the shipped library | The generator picks the widest read, and the runtime refuses a leading free size below it. Sizes without a kernel were dropped silently. The vector rate was a flat 1/8, and work groups were lopsided | A read width among the searched parameters, narrow-read starting kernels, a size no kernel serves counted as throughput loss 1, a vector rate bound by LDS, and wider MAC searched parameters |
| The mixed 8-bit types were measured on shipped logic | The script that replaced the logic files did not map the mixed 8-bit type enums 17 and 18 to the per-operand enums 15 and 16 | The evaluation maps them |
| 8-bit types at 0.87 to 0.91 of the shipped library, with narrow kernels launched at large sizes, for example fp8 2048x2048x128 at 0.25 | A narrow copy of a tile ties with the wide one in Origami's cost, which does not see the read width | Narrow kernels carry `AssertAnySizeLessThan`, which confines them to sizes too small for 16-byte reads |
| The fp32 library ran one 128x64 kernel at every size | Origami rejects kernels without a matrix instruction, and the runtime then launches the admitted kernel of highest tile intensity | MAC kernels carry size predicates, MAC libraries get extra rounds, and the LDS rate is 64 bytes per clock per CU |
| No selection check recorded a passing round. The CPU's predicted kernel differed from the launched one in 66 of 364 MI cases, and fp32 was at 0.656 of the shipped library | The model's throughput loss was above the limits of the selection check. The scorer ranked on Origami's nominal profile with the edit scorer's configuration, and the runtime ranks another configuration on the device's own profile. The selection check used the best member of the set | The scorer builds the runtime's configuration on a profile made from device properties, the replay uses Origami's own order, and the selection check uses the dispatched kernel. [Scoring](scoring.md) and [the dispatch replay](dispatch-replay.md) describe both |
| fp32 kernels wrote NaN into part of each tile | A MAC kernel whose `ThreadTile` is not a multiple of its `VectorWidth` passed every CPU check | TensileLite refuses a MAC kernel whose `ThreadTile` is not a multiple of its `VectorWidth`. The rule is a separate TensileLite change that Kintsugi depends on |
| 23 supported types were never built | The list of types was written by hand | The enumeration from TensileLite's table and the problem-type coverage check |

The reference record that came out of the dispatch work holds the device properties of gfx1201,
which are 64 CUs, 64 KiB of LDS, 8 MiB of L2, a core clock of 2.4 GHz and a memory clock of
1.258 GHz. From that record the roofline takes a memory rate of 885.2 GB/s and a peak of
157.3 TFLOP/s for f16. The nominal profile that the first scorer binding used has 128 KiB of LDS
and a clock of 2.97 GHz. The LDS rate of 64 bytes per clock per CU follows from RDNA, which serves
128 bytes per clock to a work-group processor of two CUs.

The experiment led to these further changes.

- GPU results must not reach the build they measure. The freeze is the build's last step, the
  evaluation sizes are drawn from the job's own frozen libraries, and the plan is published once
  with a receipt. [Publishing](publishing.md) and the [runbook](runbook-evaluation.md) describe the
  steps.
- One predicate gives the verdict of a round, with stop labels, and it controls stopping only.
  Before that, the predicate that accepted a round could pass a result above a limit.
- The first probe of the problem types failed open in two ways. Any exception counted as a refusal
  by TensileLite, so a missing rocisa build made every type read as not supported. Legality stopped
  at code generation, so gfx1201 appeared to accept FNUZ fp8 and fp4 WMMA kernels, whose mnemonics
  do not depend on the encoding. The probe assembles its kernels and reports a tool failure as a
  check error. It first derives and assembles one fp32 MAC kernel and stops if that fails. A
  compiler launcher that always failed had made the first probe report 132 types as not supported
  and pass.
- The read guard resolves real paths and byte paths, denies the names of built libraries
  everywhere, denies earlier jobs, and a failed audit withdraws the libraries.
- MI utility requires that Origami knows the matrix instruction. Without that, a type is built from
  MAC kernels and scored with the roofline.
- The splits of the sampled sizes are disjoint, and M of 1 is sampled. The unseen sizes still
  decide when the search stops.
- The round loop removes duplicates jointly, merges the elites of focused rounds, stops after two
  flat rounds and labels a stop at a resource limit.
- The training replay of a MAC library that routes by bands applies the band mask. In the records
  of the experiment's builds the training throughput loss per round of such a library was computed
  without the mask.
- The tail statistic of a library is a rounded mean of the upper tail. No CVaR objective is
  optimized directly, and a library record claims no guarantee for the greedy sequence, because
  the weights change between its steps.
- A floor comes before the mean in the selection. The count-minimizing libraries built before the
  zero-shot process had one kernel in each of the four 8-bit float libraries.
- Comparisons between builds are joined on identical cases only. A comparison over a changed set of
  cases had hidden a regression of int8.
- The scorer module must be recent enough to return the runtime's ranking order.
- The GPU evaluation covers all 36 libraries. An earlier one had covered a sample of the sizes
  above the limit and 9 of the 36 libraries.

## The wider search space

The final build searched a hand-written set of parameters. After it, the searched parameters were
taken from TensileLite's parameter-space catalog, and each feature value is probed on the target.
[Kernel space](kernel-space.md) describes the rules, and
[the build in numbers](case-study-gfx1201-build.md#the-wider-search-space) reports what a search of
the wider space selects on gfx1201. Those results are from the CPU only.

## What moved into code

During the experiment the job state `succeeded` did not mean that the checks had passed. A client
had to read the outcome, the scope, the coverage, the audits and each selection check itself, and
the GPU evaluation was a set of scripts with a runbook. These steps were then moved into the code
and the MCP server. The client of the final build also predates the job's coverage check, so it did
not call `kintsugi_problem_type_support`, which step 5 of the runbook calls.

| Step | Where it is |
|---|---|
| The job verdict, which the job state follows | [Overview](overview.md#what-built-means) |
| A request that states something the build ignores gets a question, and the effective request is sealed in the job record. In the experiment's builds a percentage or a duration in the prose was parsed and ignored | [Requests](requests.md) |
| The scorer check, with the status of the device profile | [Scoring](scoring.md) |
| The freeze and its check, and the fixed limits in the build record | [Publishing](publishing.md) |
| The session record and the review of an external trace | [Read guard](read-guard.md) and [runbook, step 6](runbook-evaluation.md#step-6-check-the-files) |
| The evaluation sizes, the plan, the stored result sets and the acceptance check | [Evaluation](evaluation.md) and [runbook, steps 9 to 11](runbook-evaluation.md#step-9-draw-the-evaluation-sizes-and-publish-the-plan) |
| The default evaluation methodology, which follows the recipe of the second evaluation | [Evaluation methodology](evaluation-methodology.md) |
| Required settings for every library of a build | [Required settings](required-settings.md) |
| A final test sample, dense and local counts of sizes above the limit, and counts of missing scores | [Selection check](selection-check.md) |
| A cache of the problem-type matrix, and request forms built on request | [Coverage cache](coverage-cache.md) and [request forms](request-forms.md) |

Six `source` entries of the default evaluation methodology cite this experiment as
`KINTSUGI_ZERO_SHOT.md`, sections 5, 5.1 and 5.3. That file is the design document these pages
replaced, and the digest of the default covers the entries, so they keep their text. Section 5 is
[the GPU evaluation](case-study-gfx1201-evaluation.md), section 5.1 is
[its first evaluation](case-study-gfx1201-evaluation.md#the-first-evaluation-against-the-shipped-libraries)
and section 5.3 is
[its second evaluation](case-study-gfx1201-evaluation.md#the-second-evaluation-on-the-product-out-of-box-test-set).

The required settings were tried on the CPU only. `StreamK=3` is legal for every supported gfx1201
type that was tried. The evidence for gfx1201 turns on activation, a bias of type S or H and the
alpha vector for fp16 (HHS). For bf16 (BBS) it turns on activation, a bias of type S or B and the
alpha vector. It turns on every pattern for the 8-bit float types, and activation and the alpha
vector without a bias for int8. No GPU build has used required settings.

## Open work

The experiment left these items open.

- A GPU evaluation of all 32 supported types, on evaluation sizes drawn from the job's own freeze,
  against a current baseline. The final build covers 9 of them, and no build under the problem-type
  coverage check has been evaluated on a GPU.
- A cost for vector kernels. fp32 measured 0.64 of the shipped library and 0.75 of develop. The
  roofline has no latency floor per tile, so it overrates large tiles at small sizes. That is the
  leading explanation and has not been isolated by an experiment. It needs a vector cost in Origami
  or a calibrated roofline.
- int8. Its 4 matched cases went from 0.872 to 0.769 between the earlier count-minimizing libraries
  and the final build, which is too few cases to conclude from.
- A timing of the kernel features that the wider search space selects, such as more instruction
  shapes, Stream-K modes, `DirectToLds`, `SourceSwap` and dual-issue fp32. The model ranks them and
  no GPU run has timed them.
- A GPU run of the default methodology and of the timing cases under run-time conditions. Every
  recorded launch used alpha 1, beta 0, no bias, no activation and packed leading dimensions.
- A sweep over the kernels. The evaluation launched 731 of the 4,532 kernels.
- A kernel match on another architecture. gfx1201 is the one architecture with recorded device
  properties and a GPU comparison.
- A device comparison of two parts of the dispatch replay. No GPU run has confirmed that the
  runtime refuses to launch a non-persistent kernel above the work-item limit, and none has
  compared the selection filter under uniform summation order with the runtime's.

## Related pages

- [The build in numbers](case-study-gfx1201-build.md) has the measurements of the build on the CPU.
- [The GPU evaluation](case-study-gfx1201-evaluation.md) has the two evaluations and their numbers.
- [Runbook](runbook.md) is the procedure this experiment led to.
- [Overview](overview.md) has the goal, the constraints and the terms used here.
- [Problem types](problem-types.md), [legality](legality.md), [kernel space](kernel-space.md),
  [starting kernels](starting-kernels.md), [scoring](scoring.md), [selection](selection.md) and
  [selection check](selection-check.md) describe the stages named above.
- [Evaluation methodology](evaluation-methodology.md) describes the default that came from the
  second evaluation.
- [Limitations](limitations.md) says what Kintsugi does and does not do.
