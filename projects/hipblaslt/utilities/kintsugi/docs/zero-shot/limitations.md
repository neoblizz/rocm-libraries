# Limitations

This page lists the limits of a zero-shot build, of its verdicts and of the evaluation after it.
Most items link the page that describes the mechanism. Read it before you rely on a library, a
verdict or an acceptance check for something they do not cover. Measured results for one
architecture are in [The gfx1201 case study](case-study-gfx1201.md).

## What "built" and "passed" mean

- Publication does not depend on the selection check. A library whose selection check did not pass
  is still published when TensileLite's logic check accepts its file and the loader does not refuse
  it. Its row says `built` when the loader accepted the file, and `written_not_loaded` when no
  loader was installed. The job is `checks_passed`, and its state `succeeded`, only if every
  selection check passes ([Write, validate, publish and freeze](publishing.md)).
- The selection has two bounds, the online bound and the bound of the minimum cover. Both are
  computed on the fixed best-member matrix. Kintsugi computes no approximation guarantee for the
  selected sequence ([Mathematics and statistics of the outputs](statistics.md)).
- A selection check holds inside the request assumptions only. They are packed storage, beta 0, C
  equal to D when beta is nonzero, a host-scalar alpha and the default workspace. The MCP server
  does not refuse a request outside them. `outside_assumptions` in the advisor's models module is
  the check to call for that ([The round loop and the selection check](selection-check.md)).

## Sizes

- The selection check describes sampled sizes. They are packed GEMMs, sampled under the recorded
  limits on the index, the stride and the operand memory, with K = 0 as a stratum of its own. A size
  inside every axis interval can still exceed a joint limit. Workspace, extra buffers and the device
  memory that is available can restrict a launch further. Check the recorded source of the memory
  budget before you apply a result to a different device ([Shape sampling](shape-sampling.md)).
- Only the fresh cases of the evaluation sizes are independent of the build. The unseen sizes
  influence stopping, and the final test runs once after selection. The evaluation sizes are drawn
  after the freeze is verified, from a seed that the architecture and the list of libraries
  determine. A job with a library whose synthesis sizes are not on record gets no evaluation sizes.
  The known failing sizes are the sizes that the last round of a search left above its limit,
  without a kernel or without a model score. They are diagnostic observations and contribute no
  independent cases ([Evaluation after the freeze](evaluation.md)).
- The sampled sizes of an MX library lie on its lattice, with K in steps of the MX block. The
  selection check of such a library says nothing about a K that the kernels refuse.

### The floor of a size domain

A size domain leaves out, as having no kernel, the sizes that every floor kernel of the library
refuses. The predicates of a floor kernel bound the leading sizes from below and the 32-bit buffer
offsets from above, so the sizes left out can be small or large. The floor kernels come from two
sources. One is the generator's answers to a standard set of requests. The other is the kernels that
the oracles of the library had derived by then. No kernel among those serves a size that the floor
leaves out ([The floor of the size domain](size-domain-floor.md)).

A kernel outside those two sources is not asked for. Examples are a tile at a depth that is neither
on the lattice of the starting kernels nor below it, a kernel with a feature, a starting kernel that
derives only with read widths that the search does not request, and a MAC (vector) kernel of an MI
(matrix-instruction) library beyond the 24 that a synthesis probes.

The selection check fails when a kernel that an oracle derived afterwards, or a written kernel,
undercuts the floor. It does not search for such a kernel.

Two kinds of size stay in the domain and count as uncovered. One is a size that is served only by an
instruction shape that Origami cannot rank. The other is a size of a shape that the single probe
kernel of the search discards while another kernel of that shape derives.

### Launch grids above the work-item limit

With uniform summation order off, which is the default on gfx11xx, gfx120x and gfx942, the runtime
selects a kernel that is not persistent even when its launch grid is above the work-item limit, and
then refuses the launch. With the order on, the runtime passes over such a kernel.

The dispatch replay follows the runtime. It gives such a selection no credit and counts the pairs of
kernel and size. Those large batched sizes therefore stay failing sizes unless a persistent kernel
is selected first ([The dispatch replay](dispatch-replay.md)).

Selecting a kernel that cannot launch is a matter of TensileLite's selection. Kintsugi does not work
around it.

## The models

- MAC kernels are scored with the advisor's roofline, because Origami rejects such a kernel at
  every size with M above 2. The roofline has no latency floor per tile and is not calibrated
  against measurements. The ranking of MAC kernels is therefore the forecast of an uncalibrated
  model ([Scoring](scoring.md)).
- Every architecture that Origami names has a scorer profile once a device record is supplied, and
  the replay uses the profile's CU count and its default for the summation order. A nominal record
  holds nominal device properties, which can differ from the properties the runtime reads. Only a
  profile built from recorded device properties is constructed as the runtime constructs it.
- Under uniform summation order, which is the default on gfx950, gfx1250 and gfx90a, the runtime
  refuses kernels by the Stream-K grid, the reduction and the split that it resolves at launch. The
  replay computes those with Origami's launch model. It neither makes the host library's call nor
  sees a host override. An atomic accumulation with a split that the host chooses per problem, and a
  clustered Stream-K schedule, are left admitted and counted as undecided.
- The dispatch replay models the predicates that
  [The round loop and the selection check](selection-check.md) lists. It does not model
  `TensorBytesLessThan`, `BufferAddressingLimitCheck` or `GL2PrefetchSAddrOffsetLimitCheck`, which
  also read strides. A disagreement shows as a mismatch of that case in the kernel match.
- The dispatch replay passes the MX block sizes of a problem to the scorer, as the runtime's
  Prediction library passes them to its ranking. Passing a block size does not mean that the model
  costs it. The scoring module ranks its probe kernel with and without each block and records
  whether the latency changes ([Scoring](scoring.md)). The scale type, the extent of the free block
  and the scale layout have no cost in Origami. The runtime's learned re-rank accepts no problem
  with MX blocks, so such a problem keeps Origami's order.
- The default epilogue is taken as a whole or not at all per type, and it is not costed. Other
  fusions are not modelled. Required epilogue features are attached without costing, and only where
  the shipped evidence and TensileLite allow them ([Required settings](required-settings.md)).

### Kernel features

The ranking of kernel features comes from the model alone. Kintsugi holds no measurement of them
([The legal kernel space](kernel-space.md)).

- The model cannot tell some features apart. Those are the Stream-K modes, `DirectToVgprA` and
  dual-issue. A stated rule chooses among them, and that rule is a prior.
- MAC libraries select Stream-K kernels where the roofline prefers them. `--pin StreamK=0` gives
  data-parallel kernels only.
- The searched parameter for the execution policy has no value for a persistent data-parallel
  kernel.
- The read widths and the vector widths of A and B move together.
- A legal instruction shape that Origami cannot rank is recorded, and the search leaves it out.
- The search shares one mutation budget, 40 generations of 48 offspring, between the feature
  parameters and the tile parameters.

## Problem types, forms and MX cases

- Coverage depends on the toolchain, through the capabilities of the assembler and the encoding of
  the 8-bit floats. The optional cache on disk is stored under the toolchain, the generator, the
  sources and the scorer. The matrix held in the process is not. The assembler binary itself is not
  hashed, and the probed capabilities stand in for it ([The coverage cache](coverage-cache.md)).
- The search of a coverage probe is bounded, at 6 points per instruction and 96 MAC starting
  kernels.
- Forms are built only on request. Every form is classified, probed per layout and counted, and it
  is built when a job names it in `variants`. A job without `variants` leaves the forms out. A job
  of all forms can need thousands of libraries, depending on the architecture
  ([Request forms](request-forms.md)).
- A combination of classes that is not in the list of forms can be named in a label and synthesized.
  A job does not probe or plan it, and naming one in `variants` fails the job's coverage check.
- The roofline of a form with converted inputs takes its peak from the storage types.
- An unresolved form keeps an architecture incomplete. The form search tries one kernel per matrix
  instruction and then a grid on the type's own instruction. Where nothing assembles and nothing
  refuses the form, the row keeps TensileLite's first message. That can be a crash of the kernel
  writer, a rejection that names another target, or a parameter that the probe's kernels do not set.
  None of them proves that the form is unsupported.

Kintsugi launches no form library. To check a form on a GPU, build the job's logic files into a
device library and launch one request of the class through the hipBLASLt API with the product's own
client and options. Then confirm that the runtime picks a solution of that library, whose UIDs are
in `freeze.json`, and that the client's own check passes. The table gives the requests to launch for
each class of form.

| Class | Requests to launch |
|---|---|
| `scale` | Scalar and vector scales of A and B, scales of C and D, and both together |
| `conversion` | One operand stored in another type, and both operands |
| `swizzle` | Each operand and layout for which the probe has a kernel |
| `amax` | A request with an `amaxD` pointer. The runtime then needs a split of one |
| `grouped` | A grouped GEMM |
| `aux` | An AUX epilogue, with and without a bias |
| `gradient` | DGELU or DRELU with a bias gradient, and BGRADA and BGRADB |
| `a2a` | A fused A2A request between devices, in both directions |
| `peer`, and the device-scalar alpha | The matching request, where the probe has a kernel |

### MX libraries

MX libraries are generated and checked on the CPU only. The launch stage of every case is `not_run`
([MX cases](mx-cases.md)).

- A generated library is not always the one that answers a request. hipBLASLt answers some
  block-scaled requests from its rocRoller backend by default. A case whose backend routing is
  `conditional` reaches the TensileLite library only with `HIPBLASLT_USE_ROCROLLER=0`.
- The scoring evidence of an MX case shows that the scorer is given the blocks. It does not show
  that the scorer costs them. The evidence records for each block whether the score reads it.
- `hipblaslt-bench` cannot make the request of some supported cases. Its argument checks refuse a
  block scale with an 8-bit output and a swizzled bf8 operand, and it does not swizzle an OCP fp8
  operand. Those launches need another client.
- Origami has no instruction entry for some cases, and TensileLite's loader invalidates some kernels
  that its generator derived. Kintsugi reports both verdicts and builds nothing from such cases.
- On gfx950 TensileLite generates a 6-bit MX kernel only for a pair of 6-bit operands with
  pre-swizzled scales. The 128x4 scale format exists only as handwritten kernels, which Kintsugi
  neither supports nor generates.
- The kernel search of a case stops at the first kernel that assembles, even when the loader then
  refuses it. It is bounded at seven probe kernels and 24 derivations each, per instruction, scale
  format and kernel writer. A case can therefore stay undetermined.
- The tools after the freeze index the libraries by type and layout and do not cover the MX
  libraries. The freeze does seal them.

## Correctness of generated code

Kintsugi does not test the correctness of generated code. A configuration that TensileLite accepts
is taken as valid. A wrong result is a defect of TensileLite's code generation or validation and is
corrected in TensileLite.

Kintsugi adds no rule and no workaround for a defect of the generator. A kernel that TensileLite
accepts can therefore fault or return a wrong result, and a zero-shot library can hold such a
kernel.

One such case concerns kernels that read their operands through buffer offsets. The 32-bit step of a
buffer load is the leading dimension times the split, times `DepthU`, times the element size.
`BufferLoadOffsetLimitCheck` bounds that step without the split. A split that the caller sets can
therefore take the step to 2^32. The request is admitted, and its result is wrong.
[The GPU evaluation of the gfx1201 libraries](case-study-gfx1201-evaluation.md) reports the request
that showed it.

One effect of a generator defect is visible in a build. A kernel that TensileLite derives from
parameters and that its own loader then invalidates is withdrawn from its library
([Write, validate, publish and freeze](publishing.md)).

## The "no existing logic" constraint

- The constraint is enforced by a Python audit hook. Native code is checked only by a trace from
  outside, which the operator has to make and which the trace review checks. There is no sandbox
  ([The read guard](read-guard.md)).
- Read-only modes on the frozen files are not tamper-proof. The owner can undo them. The hashes are
  what a verification relies on.
- A worker process that dies, for example from a native crash or an out-of-memory kill, leaves no
  file-read audit. Its own library fails, and the missing audit withdraws every library of the job
  ([Workers and the CPU budget](workers-and-budget.md)).

## The evaluation

- The MCP server cannot run the GPU steps. It plans them and checks their results. Without a
  `--help` capture of the bench that will run, the flags of a plan are not validated. The result
  rows are the runner's report, and the checks cannot observe the bench itself.
- The default methodology is a reconstruction. The product launch command is not published. The
  instruction-cache flush, the timer and the two constants of the iteration rule are inferred, and
  the plan labels them so ([The default evaluation methodology](evaluation-methodology.md)).
- The baseline's dispatch is not replayed, because there is no CPU model of the library families of
  a baseline. The baseline kernel match is `unavailable`, the results are `checks_failed` for that
  reason, and no job passes the acceptance check without a replay
  ([Evaluation after the freeze](evaluation.md)).
- Kintsugi does not observe when a measurement ran. That a plan was registered before the
  measurement is shown only by a receipt that the operator kept before measuring. The plan, its
  receipt, the result sets and the results are in the job directory, which its owner can rewrite.
  Only a `plan_sha256` and a `result_set_sha256` that were kept outside the directory show a
  complete rewrite.
- A registered dataset is disclosed by counts of its rows. No case of it is planned or timed, and
  the cases of the plan stay the evaluation sizes.
- There are three kinds of acceptance criterion, all over the paired times of the fresh cases. Other
  policy inputs, such as a count of regressions, are not evaluated by the check.
- A job that was merged from shares has no external audit, and a dataset registered for it is not
  proven withheld ([Merging shares](merging-shares.md)).

### Run-time conditions

The plan carries timing cases under each planned condition of a library. A condition that the
catalog excludes has a recorded reason and needs no cases. Without the `conditions` entries of the
methodology the plan is diagnostic ([Run-time conditions](run-time-conditions.md)).

- The default methodology keeps the host alpha and the paddings at the values of the product
  dashboard and the workspace at the bench's default. Those are the values of the base request. A
  plan made from the default alone therefore times no case under another alpha, a padded layout or a
  small workspace. An override gives such a value.
- The request of a case is derived from its command and from the source of the bench. What the bench
  then issues on a GPU is not verified by that. A `request_capture` setting makes each result report
  the request.
- Conditions are exercised one at a time. Combinations are not planned. A bias together with an
  alpha vector, which the `BiasSrcWhiteList` predicate reads jointly, is an example.
- The default zero-shot libraries enable neither a device-scalar alpha nor operand scaling, so those
  conditions are excluded for them. Those paths are timed only for a library whose header enables
  them.
- A library whose header requires a general batch needs a timing command of its own. One methodology
  command cannot serve it and the strided libraries, so the plan is diagnostic for it.

## Related pages

- [Mathematics and statistics of the outputs](statistics.md) says what each number of a record does
  and does not tell you.
- [Design decisions and enforcement](design-decisions.md) says which rules code enforces.
- [Evaluation after the freeze](evaluation.md) describes what an acceptance check establishes.
- [The read guard](read-guard.md) describes the limits of the file-read audit.
- [The gfx1201 case study](case-study-gfx1201.md) reports what was measured on one architecture.
