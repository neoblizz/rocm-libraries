# Problem types of an architecture

This page describes how Kintsugi enumerates the GEMM problem types of an architecture and gives each
one a verdict. It also describes how every other key of a TensileLite problem type is classified.
Read it to find out why a type is or is not built, or before you change the probes. The enumeration
is implemented in [coverage.py](../../advisor/zeroshot/coverage.py) and the classification in
[axes.py](../../advisor/zeroshot/axes.py).

## Why the types are enumerated

A build makes a library for each problem type and layout that the architecture supports and that the
request has in scope. Three rules decide how the list of types is made.

The candidates come from TensileLite's own table, as full tuples of input, output and compute types.
One input type can have several output and compute types. A list written by hand that pins each
input to one output misses the others, and a type that is not on the list is never built.

A tool failure is never a refusal. If every exception counts as a refusal by TensileLite, a missing
rocisa build or a stale scorer turns every type into a type that is not supported, and nothing
reports it.

Code generation is not the last check. The kernel writer writes an instruction whether or not the
target has it, so a probe assembles each kernel it derives. The assembler cannot tell the two fp8
encodings apart, because their mnemonics are the same. The probe therefore also reads the fp8
encoding of the target from the HIP headers, and it checks the instruction family of the 4-bit and
6-bit types. Code generation alone passes FNUZ fp8 and fp4 WMMA kernels for gfx1201, and OCP fp8
kernels for gfx942.

## Candidates

The candidates are every `(MacA, MacB, Dest, Compute)` tuple in TensileLite's
`Problem._validGEMMTypes`, and fp32 with `F32XdlMathOp=x`, which is TF32 math. That is about 130
problem types, and none is listed by hand.

Each candidate gets its fields from the tuple.

- `HighPrecisionAccumulate` is set when the tuple is in TensileLite's `_HPATypes` or when the
  compute type differs from the input type.
- A type with two different inputs sets `DataType` to the type of A and `DataTypeB` to the type of
  B.

A candidate is named by a label of the form `A[xB]->D/compute`. `f16->f16/f32` reads fp16 inputs,
writes fp16 and computes in fp32. In a label, `f8` and `b8` are the OCP types e4m3 and e5m2, `f8n`
and `b8n` are the FNUZ types, and `f32c` is complex.

## Layouts

Every candidate gets a verdict in each of the layouts NN, NT, TN and TT. The first letter is the
operation on A and the second the operation on B, with N for none and T for transposed. A complex
type also gets a verdict in NC, CN, TC, CT and CC, where C means transposed with `ComplexConjugateA`
or `ComplexConjugateB` set. [Cost of the layouts](#cost-of-the-layouts) says which layouts are
probed in full.

## Verdict of one type and layout

A probe gives one type in one layout one verdict. The checks run in the order below, and the first
one that decides ends the probe.

1. The hipBLASLt API rule. A type the API cannot request is not supported (`excluded`). Storage
   `4xi8` has no `hipDataType`, and a compute type of fp16 is computed in fp32. The rule mirrors
   `library/src/amd_detail/rocblaslt/src/include/tensile_type_map.hpp` under `projects/hipblaslt/`.
   It is written into the code, and a test parses that header to keep the two in step. The run-time
   code does not read the header, although the read guard has no specific ban on it.
2. The fp8 encoding. The probe has the ROCm compiler preprocess `<hip/hip_fp8.h>` with
   `--offload-arch` set to the target, and reads `HIP_FP8_TYPE_OCP` and `HIP_FP8_TYPE_FNUZ`. A type
   in an encoding the target does not compute is not supported. For example, gfx1201 and gfx950
   compute OCP and gfx942 computes FNUZ.
3. The instruction family. The fp6, bf6 and fp4 types need the TensileLite assembler capability
   `HasMFMA_f8f6f4` or `HasWMMA_f8f6f4`. A target with neither does not support them.
4. A refusal by TensileLite's `ProblemType`. The type is not supported, and the reason is in
   TensileLite's words.
5. The search for a legal kernel. For each matrix instruction that TensileLite's tables list for the
   types, the search derives six kernels. They combine a wave tile of 1, 2 or 4 with a `DepthU` of
   `max(32, K)` or twice that, where K is the depth of the instruction. The wave group is 2 by 2 and
   `PrefetchGlobalRead` is 2. Each legal kernel is assembled. A type whose first input is fp32 or
   fp64, real or complex, also tries up to 96 MAC starting kernels. The type with TF32 math does
   not.
6. If a kernel assembles, the verdict depends on what Kintsugi can build from it. The type is
   supported (`served`) when the mode choice finds a matrix instruction that Origami models, and
   Origami then scores the type. The type is also supported when a MAC kernel assembles, and such a
   type is not scored by Origami. In every other case the type is not buildable (`gap`), and the
   reason names the cause. The cause is the instruction the mode choice took, or what Origami's
   profile answered for each instruction TensileLite derives. [Legality](legality.md) describes the
   mode choice.
7. If nothing assembles, each refusal is put in one of four classes. `tensilelite` means that
   TensileLite's matrix-instruction table refuses the instruction. `target` means that TensileLite's
   generator writes kernels of the types for another target only. `isa` means that the assembler
   rejects the instruction itself. `inconclusive` means none of these. An instruction whose refusal
   is `inconclusive` is tested again by assembling TensileLite's bare mnemonic for it. The
   diagnostic "too few operands" shows that the target has the instruction, and "invalid
   instruction" shows that it does not. The type is not supported only if every refusal is a
   capability fact, which means that its class is `tensilelite`, `target` or `isa`. Otherwise the
   type is undetermined (`inconclusive`).

A tool failure never becomes a verdict about the type. When the assembler fails without a clang
diagnostic, the oracle raises a tool error and the probe reports a check error (`error`). Before any
probe runs, a preflight derives and assembles an fp32 MAC kernel. If the assembler is broken, the
enumeration stops with a `CoverageError`, and the command exits with 2. Without the preflight, a
compiler launcher that always fails makes every candidate look not supported, and the enumeration
passes.

The probe needs a working scorer. Without one, every type whose kernel assembles is not buildable,
the MAC types included. For a type that takes a matrix instruction, the kernel the mode choice
starts from must also assemble.

A type with a 4-bit or 6-bit input is probed differently. Its verdict comes from the staged probe
that [MX cases](mx-cases.md) describes, one layout at a time.

## Cost of the layouts

A full probe of every layout is expensive. The enumeration therefore probes NN in full first and
reuses its result where it can.

- An exclusion that does not depend on the layout is copied to every layout.
- For a type that is supported in NN, each other layout derives and assembles the kind of kernel NN
  took. A layout falls back to a full probe only if that kernel does not assemble there.
- For a type whose NN verdict is not buildable, undetermined or a check error, each other layout is
  probed in full.
- A type with a 4-bit or 6-bit input reuses no kernel of NN. Each of its layouts gets a staged
  verdict of its own, because the kernel rules of such a type vary by layout.

The row of a type carries the details of one layout, as `ranked_by_origami` and `kernel_family`.
They are the details of the first supported layout that Origami scores. If there is none, they are
the details of the first supported layout, and if no layout is supported they are NN's. NN is the
first layout. The form probes of every layout therefore start from a matrix instruction whenever a
supported layout uses one. The wider grid search of a form still takes that one instruction,
whatever the other layouts use.

A row also has a status of its own. It is the most severe status among its layouts, in the order
check error, undetermined, not buildable, supported, not supported. The row's `served` flag is true
when at least one layout is supported. The request preview lists a type as `not_ranked_by_origami`
when any supported layout of the type is not scored by Origami.

A full probe sets up a synthesis for the type and layout, with its epilogue probe and its mode
choice. The rules above avoid that set-up for the layouts that take NN's kernel. With them, the
enumeration of an architecture takes minutes of CPU time. The
[gfx1201 case study](case-study-gfx1201-build.md) gives a measured figure. The result is kept for
the life of the process. With `--coverage-cache` it is also kept on disk, as
[Coverage cache](coverage-cache.md) describes.

## Sharing one enumeration

Callers that ask for the same architecture at the same time share one enumeration. The first caller
computes it and the others wait. [discovery.py](../../advisor/zeroshot/discovery.py) implements the
sharing. A `CoverageError` is the answer for every waiting caller. After any other failure, such as
a cancelled job, a waiting caller enumerates for itself.

## Probing in several processes

With a worker count above 1, the probes run in that many spawned processes. On the command line the
count is `--workers N`. The default count is 1, and with a count of 1 every probe runs in the
calling process. [Workers and the CPU budget](workers-and-budget.md) says how many processes a build
probes with.

The rules below hold for the probe processes.

- Each probe runs whole in one process.
- The other layouts of a type start as soon as the NN verdict of the type is in.
- Each process is given the scorer answer of the preflight.
- Each process runs under a read guard with the rules of the session. What that guard checked is
  counted in the session's file-read audit, under `child_processes`.
- A refused read or a dead process fails the enumeration.
- The rows are placed by their position in TensileLite's table and by layout, never by the order in
  which probes finish. The rows of the types, the rows of the forms and their cache records are
  therefore the same for any count, a count of 1 included.

The count can also be a function that returns a context manager, which yields the count. A CPU
budget lends its slots in this way. The function is called only when probes have to run, so an
enumeration that is answered from memory or from the cache claims no slot.

## A failed enumeration

A failed enumeration leaves no rows, whatever the worker count.

A probe turns a read that the read guard refuses into a verdict. An enumeration during which the
guard refused a read is therefore wrong. It ends in a `CoverageError` and is neither kept nor
cached.

A probe process writes each refusal to a journal as it happens. The refusal reaches the session's
file-read audit even if the process dies or is stopped. The audit lists every process that started
and says whether its report is complete.

An error or a cancelled job kills each probe process together with everything the process started,
which is its process group. A caller that waits for a probe reports every 30 seconds, and a
cancelled job stops at such a report.

One thing can stay behind. If the close of the pool itself fails while a probe process may still
write its journal, the journals are kept in their temporary directory and are not read or removed.
The report of every process is then marked incomplete, and the session's file-read audit holds a
failure that names the directory.

## Every other key of a problem type

The table of types fixes only the types. A TensileLite problem type has about seventy keys in all.
Every key of `Problem._defaultProblemType`, and every further configuration key that `ProblemType`
reads, is classified in one table in `axes.py`. A key is of one of four kinds.

| Kind | Meaning |
|---|---|
| `enumerated` | The values of the key are generated, probed and checked. These keys are the types, the layout and every key behind a class of [request forms](request-forms.md). About half of the keys are of this kind. |
| `fixed` | The key has one value, and the table gives the reason it cannot vary. TensileLite overwrites the key (`IndexAssignmentsA`) or derives it from another key (`BiasDataTypeList`). Or hipBLASLt always passes that value (`Batched`, `StridedBatched`, unit strides of the first index). Or the other value serves a subset of the same requests (`UseBeta`, `SupportUserArgs`). Most of the remaining keys are of this kind. |
| `excluded` | The key is never requested. These are `Sparse`, `MetadataLayout`, `UseGateResidual` and `GateResidualDataTypeList`. No hipBLASLt entry point sets them. |
| `delegated` | The key belongs to another stage report. These are the MX block keys. [mx.py](../../advisor/zeroshot/mx.py) registers as their owner, so its cases get staged verdicts and libraries of their own and no generic forms. A label that names an MX key is still checked key by key like any other label. |

Every reason names its evidence. The evidence is a source file and a text that must be in the file,
or must not be in it. Examples are a predicate in `ContractionProblemPredicates.hpp`, a setter in
`tensile_host.cpp` and a line of `Problem.py`. A test reads each file. It fails on a reason without
evidence, on evidence that the file does not bear out, and on an exclusion that does not rest on the
absence of a request.

A key that TensileLite adds or drops raises `axes.Unclassified` wherever the table is used. The
problem-type coverage check then fails, and a test fails as well.

The value domain of an enumerated key comes from two places. The generator gives the values that
exist, through `_validGEMMTypes`, `VALID_SCALE_ALPHA_VEC_MODES`, `FUSED_A2A_MODES`,
`_INT4_ENCODING_CHAR` and the type of the key itself. The API gives the values a request can carry.
The API tables in `axes.py` are copies. [test_axes.py](../../tests/test_axes.py) parses
`tensile_type_map.hpp`, `tensile_host.cpp`, `utility.hpp`, `rocblaslt-types.h` and
`rocblaslt_mat_utils.hpp` and compares the copies with them.

Each enumerated key also records its match rule, which is how the runtime matches a request to a
library.

| Match rule | Meaning | Keys |
|---|---|---|
| `equal` | The library's value equals the request's value. | Grouped GEMM, swizzled inputs, `OutputAmaxD`, the aux output, the gradient and the types |
| `superset` | The library admits the request when the request leaves the field off. A scaled library also admits an unscaled request. | The scales, the bias and the activation |
| `bitmask` | The bits of the request's value are among the bits of the library's value. | The alpha vector |

## Listing the verdicts of an architecture

The coverage command enumerates an architecture and prints a summary. With `-v` it prints the status
of every problem type and layout with its reason, and with `--output` it writes the report as JSON.
[Coverage check](coverage-check.md) gives the command line and its exit codes.

## Related pages

- [Zero-shot library builds](overview.md) defines the verdicts and the other terms.
- [Request forms](request-forms.md) describes the forms that the enumerated keys give.
- [MX cases](mx-cases.md) describes the types with MX block scaling or a 4-bit or 6-bit input.
- [Coverage check](coverage-check.md) describes the check that a job built a library for each
  supported type in its scope.
- [Coverage cache](coverage-cache.md) describes how the rows are kept on disk.
- [Legality](legality.md) describes the oracle that the probes use and the mode choice.
