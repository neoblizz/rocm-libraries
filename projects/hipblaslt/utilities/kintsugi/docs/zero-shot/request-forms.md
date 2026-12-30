# Request forms

This page describes the forms a hipBLASLt request can add to a problem type, how Kintsugi lists and
probes them, and how a job builds libraries for them. Read it if you want a zero-shot job to serve
scaled, converted, swizzled or other non-base requests, or if you need to read the form rows of a
coverage report. The forms are generated in [axes.py](../../advisor/zeroshot/axes.py) and probed and
planned in [coverage.py](../../advisor/zeroshot/coverage.py).

## What a form is

A base problem type fixes the data types and the layout. A form is a set of fields that a request
carries on top of a base type, such as an output of the largest absolute value or a storage type
that differs from the type the kernel computes with. The commands and the MCP tools call the forms
variants.

The label of a form names the base type and the fields. `f16->f16/f32+OutputAmaxD` is fp16 GEMM with
`OutputAmaxD` set. `f8->bf16/f32+DataTypeA=f16+DataTypeB=f16` is a type whose inputs are stored as
fp16. A flag that is set is written as the bare key, and any other field as `Key=value`. The label
grammar accepts every enumerated key of the classification that [Problem types](problem-types.md)
describes, so any combination of fields can be named, probed and checked.

## Classes of forms

Each form belongs to a class, which is named after the kind of request. The table gives the forms
that are listed for each type and layout, what a kernel of the form needs, and what the API allows.

| Class | Forms listed | Kernel needs | API filter |
|---|---|---|---|
| `scale` | `UseScaleAB` as Scalar or Vector, each with and without `UseScaleCD`, and `UseScaleCD` alone. | None. | None. |
| `epilogue` | `UseBias=1`, `Activation`, `UseScaleAlphaVec=1` and `UseScaleAlphaVec=5`, each alone. The value 5 is an alpha that is a scalar on the device. | None. | None. |
| `conversion` | Every pair of storage types that the API maps to the MAC types of the type. One operand is converted, or both are. | None. | The mapping is `roc2TensileComputeInputTypeA` and `roc2TensileComputeInputTypeB`, under the default rule or a fast compute mode. The TF32 and int8 compute modes take one storage type (`validateMatmulArgs`), so those types have no converted form. |
| `int4` | A stored as int4 (W4A16), with every group size, with and without zero points, in both encodings. | None. | A is dequantized to the type of B, which must be fp16 or bf16 (`validateW4A16Args`). |
| `swizzle` | `SwizzleTensorA`, `SwizzleTensorB` and both. | `DirectToVgprA` for a swizzled A and `DirectToVgprB` for a swizzled B. Where the assembler has WMMA v3, the probe also tries `TDMInst` in their place. | A can be swizzled only when it is transposed, and B only when it is not (`validateMatmulSwizzleArgs`). |
| `amax` | `OutputAmaxD`. | `GlobalSplitU=1` and no Stream-K. | None. |
| `grouped` | `GroupedGemm`. | None. | None. |
| `aux` | `UseE` with the activation it needs, in each type of the aux output. | None. | None. |
| `gradient` | `UseE+Gradient`, also in each aux type, `Gradient+BiasSrc=A` and `Gradient+BiasSrc=B`. These are the classes of hipBLASLt's epilogues. | None. | `Gradient` alone is listed and cannot be requested, because no epilogue asks for a bias gradient of D without E. |
| `peer` | `OutputPeerD`. | `GlobalSplitU=1` and no Stream-K. | None. |
| `a2a` | `FusedA2A` as GemmA2A and as A2AGemm. | `GlobalSplitU=1` and no Stream-K. | None. |
| `mx` | The forms that the owner of the MX keys registers. Without a registered owner, each MX type gets one evidence row without a label, so no job can name or build it. That row is `MXBlockA` and `MXBlockB` of 32 in TN, which is TensileLite's subtile MX kernel. | None. | None. |

The forms are generated from the classification. No form is listed by hand. For every enumerated key
outside the base type, the list holds every value a request can carry, alone. It also holds the
fields that one request sets together. Those are both scales, both swizzled operands, the fields of
an epilogue with each aux type, and the storage of both operands. A key that is classified later
gets its forms without further code. Other combinations are not listed, and the report says so under
`variants.combinations`.

## How the forms are probed

A form is probed in every supported layout of its type. The probe first tries the matrix instruction
of the type itself, then the other instructions TensileLite lists. TensileLite can reject the one
kernel that is tried per instruction because of its parameters, for example because the form needs
another tile size. In that case the type's own instruction is tried again with a grid of tiles and
depths.

Every pair of storage types has a verdict of its own, whatever the verdicts of its two halves are. A
storage type in an 8-bit encoding that the target does not compute is `refused` with that reason.
The pairs that the argument checks of the API refuse are reported as one evidence row,
`DataTypeA=*+DataTypeB=*`, with the rule and the count.

Each type, form and layout gets one of four verdicts, with a reason of its own.

| Verdict | Meaning |
|---|---|
| `scoped` | A kernel assembles. |
| `refused` | TensileLite refuses the problem type or ends the generation in its own words, or the target does not compute a storage encoding. |
| `unreachable` | The API cannot request the form in that layout. The reason gives the rule. |
| `unresolved` | No kernel assembled in the search of the probe, and nothing refused the form. The first reason is kept. |

A form can have alternative sets of kernel parameters. Where one of them assembled, the row records
it for each layout under `pins`.

The forms are listed in the calling process and probed in processes of their own, a given number at
a time, each under a read guard. The owners of delegated keys register in the calling process, so
the forms an owner registers are probed for any worker count. These are probe processes like those
of the type enumeration. They run under the rules of the session's read guard, they journal refused
reads, and a stop ends them with everything they started.

A type is probed in pieces, with one process for each piece.

- A piece is one layout.
- A layout of more than 150 probes is cut into even parts, and each part is a piece.
- A type of at most 16 probes is probed whole in one process.
- With one worker, every type is probed whole.

The pieces start round by round. The first piece of every type starts before the second piece of any
type, and so on. The enumeration therefore does not wait for the type that has the most to probe. If
the process of a piece dies, the type is probed again whole in one process. In that run, a form
whose probe kills TensileLite's generator is isolated, and that form alone is `unresolved`. The rows
are those of one process per type for any worker count. They are cached like the rows of the types,
and the cache key also holds the registered owners.

A build probes the forms before it synthesizes any library. A failure in the probes then leaves no
library without a job record. A cancelled job stops the form probes at the next progress report.

This command probes the forms of an architecture and writes the counts per status and per class to
the report, under `variants.counts` and `variants.classes`.

```
python3 -m kintsugi.advisor.zeroshot.coverage --arch ARCH --variants --workers N --output probe.json
```

## Reading an unresolved form

An `unresolved` verdict means that the probe found no kernel and nothing that refuses the form. The
target may still have the form. Three causes are known.

The kernels of the probe may not meet a requirement of the generator. A converted fp16 input that is
not accumulated in a wider type stays `unresolved` on a target with ECC half registers. TensileLite
wants `AssertFree0ElementMultiple` to be even there, and the kernels of the probe do not set it.

The kernel writer can stop on a form with an error of its own, such as a missing `printExit` or a
math domain error for a type of the aux output. These are defects of the generator, and the row
records the writer's words.

TensileLite can reject every kernel that the probe derives for the form, each in its own words,
without refusing the problem type.

## Building forms

A job builds libraries for forms when the build is given a selection of them. The selection is the
`variants` argument of the driver's build function, `--variant` on the driver's command line and
`variants` of the MCP tool `kintsugi_build_library`. The tool refuses `variants` on a server that
permits reads of existing logic.

The label of a form is a label like any other. The synthesis of `f16->f16/f32+OutputAmaxD` in a
layout runs the same path as the synthesis of a base type. The steps below say what differs.

### Choosing the forms

The selection is `"all"`, or a list of class names and form names. A class name is one of the
classes in the table above, such as `scale`, `conversion`, `swizzle`, `amax`, `grouped`, `aux` or
`gradient`. A form name is the fields of the form, such as `UseScaleAB=Scalar`. An unknown name is
refused before anything is written. The selection is recorded in the scope of the job, as
`scope.variants`.

### The problem type of a form

The oracle adds the fields of the form to the problem type. It also adds what TensileLite and the
API imply beside them. Those are the MAC type and the high-precision accumulation of a converted
operand, the activation that an aux output needs, and the bias that a bias gradient needs.

The default epilogue is added only where it leaves the equality classes of the form alone. An
activation, for example, would turn a bias gradient into an activation gradient, so a bias-gradient
form gets no activation. [Legality](legality.md) describes the default epilogue.

### Kernel needs

The kernel parameters that the keys of a form need are set on every candidate and on every probe
kernel. `OutputAmaxD`, `OutputPeerD` and fused A2A need `GlobalSplitU=1` and no Stream-K. A swizzled
A needs `DirectToVgprA` and a swizzled B needs `DirectToVgprB`, so a form with both operands
swizzled needs both. Where the assembler has WMMA v3, the probe also tries `TDMInst` in place of
them, with the bit of each swizzled operand set. The worker of a form is given the set that
assembled in its probe.

These parameters are treated like required kernel parameters. They are frozen in the search and
checked on every selected kernel.

A required kernel parameter that contradicts them fails that library. A form that the API cannot
request in the layout also fails its library.

### Scoring, loader and freeze

These stages do not change. Origami or the roofline scores the kernels of the problem type of the
form. The loader check and `logic --check-all` read the written file. The freeze hashes it.

### The plan

The forms are probed first. Then the job plans which libraries to build. Each selected form with a
kernel gets a library of its own, unless another library admits it. That other library is the
library of the type itself, with the default epilogue, or the library of a form that is already
planned. A library scaled in A/B and in C/D, for example, also serves each scale alone.

Synthesis can drop the default epilogue. The job therefore plans again after synthesis, against the
headers of the libraries it built, and builds what none of them admits. The forms that are left to
another library are recorded under `coverage.forms.served_by`.

### Workers

The job gives the worker of each form the fields of the form and the kernel parameters that its
probe assembled with. So a worker resolves no label and needs no registered owner.

### The coverage check

Every selected form with a kernel, of a type in scope, needs a built library that admits it. The
report lists these forms under `forms.required`, `covered` and `uncovered`. The job also fails in
the cases below.

- A selected name is supported by no type in scope. The reason starts with
  `requested form not supported`.
- A selected form has no probe verdict, or has a verdict without a reason. The report lists these
  under `forms.missing` and `forms.unreasoned`.

An unresolved form is counted under `forms.unresolved`. The library of a form passes the header
check only under its own label. [Coverage check](coverage-check.md) describes the header check.

### Timing

`forms.libraries` lists each library that serves a form, with what it serves. These libraries join
`coverage.covered`, so the evaluation plan times them like the base libraries, with the label of the
form as the type.

### What a request can name

Two functions of `coverage.py` tell a client what it can ask for. `capabilities()` says that forms
are built and lists the classes with their keys. `buildable(arch, types)` lists, for each class,
every form that has a kernel on the target. For such a form it gives the fields that the name sets
and, for each type, the layouts the form assembles in and the full fields there. It also lists the
forms without a kernel, with the reason.

## Forms and completeness

A job that builds no forms builds the base types and their MX cases only. Such a job can pass the
problem-type coverage check for its scope, and the architecture is still not complete, because each
architecture has forms it supports. [Coverage check](coverage-check.md) lists what completeness
needs.

## Related pages

- [Problem types](problem-types.md) describes the classification of the keys that the forms come
  from.
- [MX cases](mx-cases.md) describes the cases of the MX keys, which have staged verdicts and
  libraries of their own.
- [Coverage check](coverage-check.md) describes how forms count in the check of a job.
- [Coverage cache](coverage-cache.md) describes how the form rows are kept on disk.
- [Required settings](required-settings.md) describes required kernel parameters.
- [Requests](requests.md) describes how a request selects forms.
- [MCP tools](mcp-tools.md) describes the build tool that takes `variants`.
