# MX cases

This page describes how Kintsugi handles requests with MX block scaling and requests with a 4-bit or
6-bit input. It defines a case, the stages that give a case its verdict, the kernel search, and how
a library is built and checked for a supported case. Read it if you build or check a library for
such a request, or before you change [mx.py](../../advisor/zeroshot/mx.py), which implements all of
it.

## What a case is

A case is one class of request that hipBLASLt can receive. It has four parts.

- A problem type with an MX matrix class on either input. Those are the types with an fp8, bf8, fp6,
  bf6 or fp4 input, which is most of the candidate labels. `mx.dispositions` gives every label its
  class, or the reason it has none.
- A layout.
- A block scale mode, or none, on A and on B.
- A storage order on A and on B.

An architecture has about 180,000 cases, and the API refuses most of them. No axis of the cases is
listed by hand.

| Axis | Values | Source |
|---|---|---|
| Operand types | fp8 and bf8 in the OCP and FNUZ encodings, fp6, bf6 and fp4 | `_MX_ALL` in TensileLite's `SolutionStructs/Validators/MXScaleFormat.py`, combined with the typed-GEMM table |
| Scale type and block | E8/16, E8/32, E8/128, E4M3/16, E4M3/32, E5M3/16 and E5M3/32 | `hipblasLtMatmulMatrixScale_t`, as `rocblaslt_auxiliary.cpp` and `tensile_host.cpp` map it. The first file has one switch for A and one for B. The modes that attach no MX scale are classified with the reason. |
| What the mode needs of a kernel | Packed scales, pre-swizzled 32x8 or pre-swizzled 128x4 | `mx_scale_format.hpp` |
| Kernel scale format | `NoSwizzle`, `HostPreSwizzle`, `InMemorySwizzle` and `HostPreSwizzle128x4` | `ValidParameters["MXScaleFormat"]` in TensileLite |
| Storage of an operand | Column, swizzled, or tiled, which is the swizzled order of the 6-bit types | `hipblasLtOrder_t` and `isValidOrderForDatatype` |
| Free block | 1 | hipBLASLt never passes a free block (`mx_scale_setup.hpp`), so a 2D scale tile is not a request |
| Layout | NN, NT, TN and TT | The layouts of the type |

The axes on the generator's side are read from TensileLite at run time. The tables on the API's side
are a copy in `mx_api.json`, because the server may run without the hipBLASLt sources. The copy
holds the scale modes of A and of B, the storage orders, the type map, the backend routing and the
fp8 encoding check with the architectures they name, and the argument checks of the bench client.
`mx.api_tables` derives the copy again from a source tree, and a test fails when the two differ. As
a result `mx.py` names no architecture.

Tests also fail in these cases.

- A public scale mode, a kernel scale format or a tuple of the typed-GEMM table is not classified.
- An enumerator cannot be read.
- A and B map an MX mode differently.
- A quoted line of the generator moves.

A filter that names no MX label is an error. It does not give an empty result.

A request without a block scale is a case only for a type with a 4-bit or 6-bit input. For the other
types such a request is the base type or its swizzled form.

## Stages

Every case gets one verdict per stage, and each stage keeps its own evidence.

| Stage | Passes when | Evidence |
|---|---|---|
| API and backend routing | hipBLASLt accepts the request and a TensileLite library answers it. The status is `pass`, or `conditional` when a library answers only with `HIPBLASLT_USE_ROCROLLER=0`. | The validator that refuses the request. That is `validateMatmulSwizzleArgs`, `validateFp6Tile128x4Args`, `rocblaslt_epilogue_valid_args` for scales of two different modes, or `validateFp8InputEncoding` for a FNUZ fp8 input with an E8/32 scale. |
| Generation | TensileLite derives a kernel whose scale format the scale modes can use. | Every kernel that was tried, with the generator's words, and the classified root cause with its source line. |
| Assembly | The ROCm assembler accepts the kernel. | The diagnostic of the assembler. |
| Scoring | The scorer build ranks the kernel, reports the MX block sizes of the case among its inputs, and synthesis starts from the kernel. | The answers of the probe, the report of the scorer, and the latency with and without the blocks. |
| Loader | TensileLite's loader accepts a library of the case that holds one kernel. | The report of the loader. |
| Publication | The artifact check accepts that file as this case. | The reason the artifact check gives. |
| Launch | This stage is never run here, because it needs a GPU. | The request, the backend setting, and the `hipblaslt-bench` arguments where the bench can make the request. Where it cannot, the evidence is the argument check of the bench that prevents it. |

The verdict of a case follows from its stages.

| Verdict | Condition |
|---|---|
| `served` | Every CPU stage passes. |
| `gap` | A kernel assembles, but scoring, the loader or the artifact check fails. The reason names each failing stage. |
| `excluded` | The API, a capability rule, the generator or the assembler rules the case out, with evidence. |
| `inconclusive` | No kernel was found and nothing explains why. |
| `error` | A tool or the probe of a stage failed. |

A stage that was not evaluated is never a pass. A verdict with an error is neither kept nor cached.
The verdicts `gap`, `inconclusive` and `error` fail the problem-type coverage check, as they do for
a base type.

### Backend routing

The first stage also says which backend answers a request that hipBLASLt accepts. The rule is
hipBLASLt's own, and the routing table of `mx_api.json` holds a copy of it.

By default hipBLASLt answers a request from its rocRoller backend, and not from a TensileLite
library, when either operand carries an E8/32 scale in packed form or pre-swizzled in 32x8 tiles.
Two kinds of request are exempt. One is a request on an architecture that never uses rocRoller,
which the routing table names. The other is a request with the pre-swizzled 32x8 scale on both
operands whose inputs are both fp4 or both fp8 in the OCP e4m3 format.

Every other accepted request with such a scale is `conditional`. A TensileLite library is consulted
for it only with `HIPBLASLT_USE_ROCROLLER=0`, and the launch stage records that setting. Where the
routing table lists no block-scaled rocRoller kernel for the architecture, the reason of the stage
says so. A request that a validator refuses is `excluded` before the routing is looked at.

One refusal depends on the architecture. The host's check of the fp8 encoding,
`validateFp8InputEncoding`, refuses a FNUZ fp8 input when either operand carries an E8/32 scale in
packed form or pre-swizzled in 32x8 tiles, on the architectures the check names. It returns
`rocblaslt_status_not_supported` with either backend, so the case is `excluded` at this stage and
not `conditional`. The table of the check in `mx_api.json` holds the input types, the architecture
names and the status. On any other architecture, or without such a scale, the check is not a
reason of this stage. A FNUZ input on a target that computes the other encoding is then excluded at
the generation stage.

### The launch stage

No case is launched during a build. Each case whose kernel assembled carries its request and its
backend setting. Where `hipblaslt-bench` can make the request, the stage also carries the command,
as in this example.

```
hipblaslt-bench -m 1024 -n 1024 -k 1024 --transA T --transB N --a_type f8_r --b_type f8_r --c_type bf16_r --d_type bf16_r --compute_type f32_r --scaleA 1001 --scaleB 1001
```

For the other cases the stage names the argument check of the bench that is in the way. The bench
refuses a block scale with an 8-bit output, a block scale on an FNUZ input and a swizzled bf8
operand. It accepts a swizzled OCP fp8 operand and then does not swizzle it (`isSwizzleSupported`).
Those requests need a client that sets the matmul attributes itself.

The stage is established on a GPU as follows. With the job's frozen library of the case in the
device library, the request must launch a solution whose UID is one of that library's. The timing
options are those of the job's evaluation plan.

## The kernel search

The generation stage finds its kernel by search and copies no recipe of a known kernel. The search
goes over every scale format the modes of the case can use, every matrix instruction of the tables
and every kernel writer. The writers are TensileLite's main writer, its subtile writer and loads
through the TDM. For each combination, up to seven probe kernels are derived.

The generator or the assembler can state a requirement that the search knows as a rule. Then each
way to meet the requirement is tried in turn, parameter by parameter, up to 24 derivations for one
probe kernel. A requirement on B is not met by the parameter of A. Every attempt is kept in the
evidence.

The rules are in `mx.RULES`. Each one quotes the generator.

| Rule | Sets | Required by |
|---|---|---|
| `subtile` | `UseSubtileImpl` | "MX requires UseSubtileImpl" |
| `no-split` | `GlobalSplitU=1` | "UseSubtileImpl=1 without persistence requires GlobalSplitU=1" |
| `subtile-instruction` | `UseSubtileImpl` | The assembler rejecting the unscaled 4-bit MFMA. The subtile writer selects the scaled one. |
| `tdm` | `TDMInst=3` | "MXScaleFormat=InMemorySwizzle requires MXLoadInst=TDM" |
| `swizzle` | `DirectToVgprA/B`, or `UseSubtileImpl`, or `TDMInst=3` | "Tensor A swizzling requires DirectToVgprA". The subtile writer and the TDM read a swizzled operand themselves. |
| `lds-transpose`, `narrow-lds-transpose` | `LDSTrInst` | "TileMajorA with TDM requires LDSTrInst=True" and "FP4 requires LDSTrInst == True" |
| `lds-buffer`, `pointer-swap`, `lds-pad` | `1LDSBuffer=1`, `ExpandPointerSwap=False`, `LdsPadA/B=0` | The limits of `LDSTrInst` and of the TDM that name them |
| `scale-read-width`, `read-width`, `local-read-width`, `transposed-read-width` | `VectorWidthA/B`, `GlobalReadVectorWidthA/B`, `LocalReadVectorWidth` | The width that the refusal names |

A writer is closed in one of two ways. The first is a refusal that holds for all kernels of the
writer. Those refusals are in `mx.REFUSALS`, each pinned to its source line. They are a rule of the
generator, a limit of the kernel writer, a format that only a handwritten custom kernel implements,
or the instruction tables. The second is two probe kernels that end the same way. That end is the
assembler rejecting the instruction, or a requirement that the generator repeats once every
parameter that meets it is set.

A search that ends on anything else, or at the limit of derivations, stays open. The case is then
`inconclusive`.

## Requirements and root causes

A refusal by the generator can be a requirement or a cause, and the search tells them apart.

"MX requires UseSubtileImpl" is a requirement. The search meets it by setting the parameter and
derives the kernel again. What the kernel ends on then is a cause only if it closes the writer in
one of the two ways that [The kernel search](#the-kernel-search) gives. Otherwise the search stays
open and the case is `inconclusive`.

"Unsupported data types for MFMA instruction" is a cause. The subtile writer raises it for a pair of
operand types that `_selectF8F6F4InstType` in TensileLite's `Components/Subtile/Kernel.py` does not
list.

A format that only a handwritten kernel implements is a cause as well. The generator refuses to
derive the 128x4 format, with "MXScaleFormat=HostPreSwizzle128x4 is only implemented by handwritten
custom kernels" in TensileLite's `SolutionStructs/Validators/MXScaleFormat.py`. A case that needs
that format has no generated kernel.

"Invalid MFMA configuration" is the instruction table refusing a shape. It is the cause only for the
input pairs that the MFMA tables do not list at all.

A packed-scale mode needs a `NoSwizzle` or `InMemorySwizzle` kernel. Where the generator refuses
both formats, the case has no kernel. On gfx950 it refuses them with "NoSwizzle is not implemented
for UseSubtileImpl=1" and "This arch does not support TDM", so 8-bit MX exists there only with
pre-swizzled scales. It also exists there only in TN, because of "No TLU=1 subtile geometry for
dtype F8".

## Plain 4-bit and 6-bit inputs

hipBLASLt accepts a 4-bit or 6-bit input without a block scale. No validator ties such an input to a
block scale mode. The type map names the types, the switch over the scale modes leaves the MX block
at 0, and the only use of the narrow-type predicate checks batch offsets. A test pins this.

So these labels are probed like any other case, and each gets a root cause where it would otherwise
be undetermined. The type enumeration takes the verdicts of these labels from `mx.base_probe`.

One rule of the search serves the plain 4-bit kernels. The main writer writes the unscaled 4-bit
MFMA, such as `v_mfma_f32_16x16x128_f4`, which the assembler rejects. The search then turns to the
subtile writer, which selects the scaled instruction.

## Scoring evidence

A latency alone does not show that the scorer scored the MX kernel. An MX case passes the scoring
stage only when the scorer build reports the block sizes of the case among the inputs it hands to
the model. The report is `scoring.capability(arch, problem_type)["mx"]["ranking_inputs"]`.

A scorer build without that report, or one whose inputs carry other blocks, leaves the case not
buildable. The stage keeps the latency that `rank_latency` returns with the blocks and without them.

The report has two more entries, and the stage evidence keeps both. `read_by_the_score` says whether
the latency changes with each block. `not_modelled` lists what the model does not cost. That is the
scale types, the scale layout, and each block that the ranking is given without a change in the
latency, so such a block is visible in the evidence. The verdict changes by itself when the scorer
build changes.

## Building a library for a case

A supported case has a plan. The plan holds the following.

- The problem fields of the case.
- The pinned parameters. They come from the rules the search applied and from the kernel scale
  format.
- The matrix instruction and the probe kernel that passed.
- The size lattice that the kernels of the case assert. It comes from
  `AssertSummationElementMultiple` and from the multiples of the free dimensions. For E8/32, K moves
  in steps of 32.

A synthesis that is given the plan, as `Synthesis(..., mx=plan)`, is the usual synthesis with four
changes.

- The problem type gains the MX fields.
- The pinned parameters are set on every candidate.
- The mode choice starts from the kernel of the plan.
- Every sampled size is moved onto the lattice. A moved size that repeats another size is dropped,
  so the size sets stay disjoint.

A build makes one library for each supported MX case of its scope that the request does not exclude.
When a request restricts the MX cases, the scope records the restriction as `scope.mx_cases`, with
the cases the job builds under `required` and the cases the request leaves out under `excluded`.
[Requests](requests.md) describes the restriction. The job lists the libraries as `mx_libraries`,
and each row names its case.

The base library of a type with a 4-bit or 6-bit input is also built from a plan. The build takes
that plan from the staged verdict that its own process has for the type and layout. The process
probes the pair unless it already holds the stages, which it does when it probed the types itself.
If that verdict is not `served`, for example because a probe failed, the build stops before
synthesis with a `CoverageError`. The error names the pair and what stopped its case. In this way no
library is built under other rules than the ones its pair was found supported under.

`mx.plan(arch, case, scored=False)` gives the plan of any case whose kernel assembled. It is for
building a library that the scoring stage has not accepted.

## The artifact check

The artifact check of an MX library has two parts.

The first part is the header check. `mx.artifact_problem` names the case as a form label, which is
the type with the `MXBlockA/B`, `DataTypeMXSA/B` and `SwizzleTensorA/B` of the case. It then runs
the header check that every library gets, under that label. TensileLite must read the header as that
problem type in every key. [Coverage check](coverage-check.md) describes the header check.

The second part looks at every solution. The `MXScaleFormat` of each one, resolved over
`DefaultSolution`, must be a format that the scale modes of the case can use. The header cannot tell
a kernel with packed scales from one with pre-swizzled scales, and the runtime drops a kernel of the
wrong format.

Required scaling that is attached to an MX library passes as it does on a base library.
[Required settings](required-settings.md) describes required settings. By the same check, a base
library carries no MX block and no swizzled operand.

## MX cases and forms

`mx.py` is the registered owner of the delegated MX keys. It hands the generic form probe no forms.
The MX cases have their staged verdicts and their own libraries, so the form probe neither repeats
them nor lists its own MX row with a fixed kernel.

One request falls on both sides. An unscaled, swizzled operand of a 4-bit or 6-bit type is an MX
case here and a `swizzle` form in [Request forms](request-forms.md).

## MX cases in the coverage report

The coverage report has an `mx` section. It gives the counts, the supported cases, the failing cases
one by one and the exclusions grouped by reason, with examples.

- `architecture_complete` requires that no MX case fails.
- A job must cover every supported MX case of its scope that its request does not exclude.
- The cases that a scope excludes are listed as `excluded_by_scope`.

The report probes the MX cases itself when the caller passes none. The coverage check is therefore
the same however the rows of the base types were supplied.

## Probe processes and the read guard

The labels are probed in spawned processes. Each process runs under the denied and allowed roots of
the guard of the process that asked. Its accesses and its violations are added to that guard, so the
file-read audit of the session counts them. A violation stops the enumeration of the cases.

## Command line

The module has a command line.

```
python3 -m kintsugi.advisor.zeroshot.mx --arch ARCH [--type LABEL]... [--case ID] [--output report.json] [--workers N]
                                        [--coverage-cache DIR]
python3 -m kintsugi.advisor.zeroshot.mx --api-tables HIPBLASLT_DIR
```

`--case` prints the full verdict of one case, with every attempt. `--api-tables` prints the content
of `mx_api.json` from a hipBLASLt source tree. `--coverage-cache` names the coverage cache, as it
does for the coverage command.

The rows are cached per label under the coverage cache. More than two labels that are not yet probed
are probed in spawned processes when the worker count is above 1. The count is `--workers N`.
Without the option it is `KINTSUGI_MX_WORKERS`, or a third of the CPUs when the variable is not set.

The exit codes of a report are these.

| Exit code | Meaning |
|---|---|
| 0 | No listed case fails. |
| 1 | A case is not buildable, undetermined or a check error. |
| 2 | The probe cannot run, or an argument names no type or case. |

With `--case` the command prints the verdict and exits with 0 whatever the status of the case, so
its exit code says nothing about support. It still exits with 2 when the probe cannot run or the
argument names no case.

The MCP tool `kintsugi_mx_support` gives the same report, or the verdict of one case. It calls the
same functions and takes no worker count of its own. [MCP tools](mcp-tools.md) describes it.

## Related pages

- [Problem types](problem-types.md) describes the enumeration that hands the 4-bit and 6-bit types
  to this probe.
- [Request forms](request-forms.md) describes the forms of the keys that are not delegated.
- [Coverage check](coverage-check.md) describes how MX cases and MX libraries count in the check of
  a job.
- [Coverage cache](coverage-cache.md) describes where the rows of the cases are kept.
- [Scoring](scoring.md) describes the scorer and what it reports.
- [Legality](legality.md) describes the mode choice that a plan changes.
