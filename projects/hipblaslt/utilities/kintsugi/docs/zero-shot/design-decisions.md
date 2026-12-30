# Design decisions and enforcement

This page records the decisions that shape a zero-shot build and says, for every rule of a build,
whether code enforces it or whether it is left to the operator. Read it when you want to know why
the method works the way it does, or how much of a claim about a job rests on code.

## Design decisions

1. Kintsugi builds Origami (`Prediction`) libraries only. Such a library has no size table. It
   answers any M, N and K by ranking its kernels at run time, which is what a library for sizes
   nobody knew in advance needs.

2. The generator is the legality oracle. There is no hand-written rule set. A parameter set is legal
   when TensileLite derives a solution from it and generates code for it, and the coverage probes
   also assemble the code ([Legality](legality.md)).

3. Throughput loss is relative to the best kernel of the shortlist, inside one model. The selection
   of an MI (matrix-instruction) library uses the best selected member. The fallback selection of a
   MAC (vector) library and the verdict of the selection check use the dispatched kernel
   ([Selection](selection.md)).

4. The selection of an MI library runs Saturate before facility location, because a selection that
   only maximizes the mean can sacrifice one group of sizes to it. The fallback selection of a MAC
   library has no Saturate floor. There is no cap on the number of kernels
   ([Selection](selection.md)).

5. The runtime's order is replayed for the verdict of the selection check, for stopping and for MAC
   selection. The kernel that the runtime dispatches can differ from the best member of the library,
   so only a replay says what a request would get ([The dispatch replay](dispatch-replay.md)).

6. Blind spots of the model are encoded as runtime predicates on the kernels. A predicate keeps a
   kernel off the sizes where the model misjudges it. The selection therefore needs no heuristic for
   those sizes, and the runtime applies the restriction that the selection assumed. A kernel with a
   narrow read width carries a predicate that confines it to small sizes, because Origami's cost
   does not see the read width. A MAC kernel carries a size predicate that keeps a large tile off
   sizes too small to fill it ([Starting kernels and mutation](starting-kernels.md)).

7. Unseen sizes and routing sizes never enter the objective that chooses kernels. They still
   influence the run. The routing sample picks the route of a MAC library, and the unseen sizes
   decide when to stop ([Shape sampling](shape-sampling.md)).

8. A capability rule decides searches that find nothing. An exhausted search does not count as "not
   supported", because that would exclude types falsely. It does not count as a failure either,
   because that would be too strict. A type is not supported only if every refusal of its search
   states a capability limit of TensileLite, of the target or of the assembler. Where a refusal
   states none, Kintsugi gives the assembler the bare mnemonic of the instruction. The diagnostic
   "too few operands" shows that the target has the instruction, and "invalid instruction" shows
   that it does not. A type with a refusal that stays unexplained is undetermined, and a failure of
   a tool is reported as a check error and never as a verdict about the type
   ([Problem types](problem-types.md)).

9. MAC kernels are the fallback after an unusable matrix instruction. On gfx942, for example, f64
   and the complex types have a legal matrix instruction that Origami does not model. Kintsugi
   builds these types with MAC kernels.

10. The MX fields of a request restrict the MX cases and never replace the base libraries. `mx`
    means "has an MX block". The restriction is recorded in the scope, because the coverage check is
    replayed from the job record. A job that states no MX field keeps every MX case in its coverage
    check, and a restricted job is never architecture-complete
    ([How a zero-shot build reads a request](requests.md)).

## Where each rule is enforced

In the table, "code" means that the step runs in the driver or the server or is checked there, and
that the next step is refused when a precondition fails. "MCP server" means the tool handlers of the
server. "Operator" means that a person or a script outside Kintsugi has to do it.

| Rule or step | Enforced by | Described in |
|---|---|---|
| Enumeration of all supported types | Code | Below, and [Problem types](problem-types.md) |
| Request constraints | MCP server | [How a zero-shot build reads a request](requests.md) |
| Scorer check per architecture | MCP server | Below |
| Refusal of the tools that need the logic tree | MCP server | [Zero-shot MCP tools](mcp-tools.md) |
| No read of existing logic | Code, a command for the trace review, and the operator | [The read guard](read-guard.md) |
| Legality and the logic check of each file | Code | [Legality](legality.md), [Write, validate, publish and freeze](publishing.md) |
| Stream-K mode, searched or pinned | Code | [Required settings](required-settings.md) |
| Kernel features | Code | Below, and [The legal kernel space](kernel-space.md) |
| Search, selection, round loop and selection check | Code | Below, [Selection](selection.md) and [The round loop and the selection check](selection-check.md) |
| Job verdict | Code | [Write, validate, publish and freeze](publishing.md) |
| Build record | Code | [Write, validate, publish and freeze](publishing.md) |
| Problem-type coverage check | Code and an MCP tool | Below, and [The problem-type coverage check](coverage-check.md) |
| Classification of ProblemType keys | Code and tests | Below |
| Epilogue and prologue fusions | Code | [Required settings](required-settings.md) |
| Forms | Code | Below, and [Request forms](request-forms.md) |
| MX cases and the 4-bit and 6-bit types | Code | Below, and [MX cases](mx-cases.md) |
| Freeze | Code | [Write, validate, publish and freeze](publishing.md) |
| Evaluation sizes | MCP server | [Evaluation after the freeze](evaluation.md) |
| Evaluation plan | MCP server | [Evaluation after the freeze](evaluation.md) |
| GPU build and timing | Operator, from the plan | [The evaluation runbook](runbook-evaluation.md) |
| Results, UID isolation and the kernel match | MCP server | [Evaluation after the freeze](evaluation.md) |
| Acceptance criteria and the acceptance check | MCP server, advisory | [Evaluation after the freeze](evaluation.md) |
| External dataset | MCP server or command line | [Evaluation after the freeze](evaluation.md) |
| Scorer profile of a new architecture | Code, with one manual step | Below |
| Evaluation records | Code and the MCP session | [Evaluation after the freeze](evaluation.md) |

### Type enumeration

The types of a job come from the enumeration of the architecture, in
[coverage.py](../../advisor/zeroshot/coverage.py). The MCP server passes no type list for an
unrestricted request for all types, and explicit labels for a subset. An agent cannot pass a type
list of its own. The enumeration can be kept in a cache on disk. A cached matrix is used only if its
digest matches and it holds every label and layout of the table with well-formed verdicts
([The coverage cache](coverage-cache.md)).

### Scorer check

`kintsugi_capabilities` reports, for an architecture or for every architecture that Origami names,
whether Origami ranking is available. For an architecture without a profile the report gives the
reason. The status of the device profile is `matches_runtime` when the profile is built from
recorded device properties, `nominal` for a nominal record and `unknown` otherwise. A build refuses
an architecture whose scorer probe fails.

### Kernel features

Every parameter of TensileLite's catalog is classified in
[genes.py](../../advisor/zeroshot/genes.py) as a searched parameter, a pinned parameter or an
excluded one. Each feature value is probed on the target. A value that TensileLite refuses or drops
is recorded, and the search leaves it out. The library record lists the searched parameters, their
domains, how they were used and where the model was blind.

### Search and selection

The throughput-loss limits are fixed in the code. The job records them as not overridable, and an
option that tries to set them is refused. The selection check also follows these rules.

- A missing model score on a training size, an unseen size or a size of the worst-case search counts
  against the selection check. Such sizes are reported apart from the sizes that no kernel admits.
- The sizes above the limit are counted per sample of the worst-case search, the dense sample and
  the local sample.
- A final test sample is evaluated once after the rounds and must pass too.
- The dispatch replay ranks with the scorer's own CU count.

### Problem-type coverage check

The check reads every ProblemType key of a library's header as TensileLite reads it. A field that
was attached as a required setting passes only if its pattern was requested and the target's
evidence carries that value for the types of the library
([Required settings](required-settings.md)). A failed coverage check fails the build checks of the
job. The check is also available as the MCP tool `kintsugi_problem_type_support`.

Every ProblemType key is classified in [axes.py](../../advisor/zeroshot/axes.py). A key without a
classification stops the coverage check, and tests compare the evidence of each classification with
the sources.

### Forms

Forms are what a request can carry on top of the data types, such as scaled, converted or swizzled
inputs, AmaxD, grouped GEMM, an auxiliary output or a gradient. The code probes them, plans them,
synthesizes them and checks them. They are selected with the `variants` argument of `build_all`,
with `--variant` on the driver's command line, and with `variants` in `kintsugi_build_library` and
`kintsugi_problem_type_support`.

Forms are probed per layout and counted per class. They are built when the job names them. An
architecture is complete only with a library for each supported form. The job stores the form rows
in `coverage-forms.json` and their sha256 in its coverage check.

### MX cases

The MX cases and the 4-bit and 6-bit types are handled by [mx.py](../../advisor/zeroshot/mx.py).
Each case gets one verdict per stage, and each supported case that the scope of the job requires
gets one library ([How a zero-shot build reads a request](requests.md)). The MX artifact check is
part of the problem-type coverage check. The launch stage is never run. Each case carries its
request, and a bench command where the bench can make that request.

### Scorer profile of a new architecture

The profile of an architecture is built from Origami's table and a device record, and the probe
names what is missing. One step is manual. Recording the properties of the device needs a read of
`hipGetDeviceProperties` on a GPU.

## Related pages

- [Overview](overview.md) states the goal and the constraints these decisions serve.
- [Required settings](required-settings.md) describes pinned kernel parameters and attached epilogue
  features.
- [The read guard](read-guard.md) describes how the "no existing logic" constraint is enforced and
  where it stops.
- [Write, validate, publish and freeze](publishing.md) defines the verdict, the build record and the
  freeze.
- [Evaluation after the freeze](evaluation.md) describes every rule of the steps after the build.
- [Limitations](limitations.md) lists what the method does not do.
- [The gfx1201 case study](case-study-gfx1201.md) shows the decisions applied to one architecture.
