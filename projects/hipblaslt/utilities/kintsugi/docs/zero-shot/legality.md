# Legality oracle, epilogue and mode

This page describes the first stage of a synthesis. It covers how Kintsugi decides that a kernel
exists, which epilogue a library carries, and whether a library is built from MI kernels or from MAC
kernels. Read it if you need to know what a legal kernel is, what legality does not prove, or why a
type is built in one mode. The oracle is in [oracle.py](../../advisor/zeroshot/oracle.py), and the
epilogue probe and the mode choice are in [synth.py](../../advisor/zeroshot/synth.py).

## The legality oracle

A candidate kernel is a parameter set, which is one value for each TensileLite solution parameter
the search varies. The oracle asks TensileLite whether a parameter set gives a kernel. No GPU and no
logic file are involved.

A derivation has three steps.

1. The oracle merges the parameter set into the problem type and into the constants that
   TensileLite's `BenchmarkProcess` derives for a configuration with one size.
2. It calls TensileLite's `_build_and_validate_solution` with the ISA capabilities that were probed
   from the ROCm compiler.
3. For a derivation that TensileLite accepts, it runs `processKernelSource` with
   `KernelWriterAssembly` for each kernel, in process. This step generates the kernel's assembly
   source.

A parameter set that passes all three steps is legal. The result of a derivation is a legality
result, which the code calls a certificate. It holds the verdict, TensileLite's reasons for a
refusal, the derived state of the solution and a digest of that state.

Four properties of the oracle matter to the rest of the build.

- The coverage probes also assemble the generated source. The oracle of a synthesis generates source
  and does not assemble every candidate.
- Legality results are cached by the canonical JSON of the parameter set. A refusal keeps
  TensileLite's reasons, and the record of a library tallies them as `refusals_top`.
- For a fixed architecture, problem type and toolchain, a legality result depends on its parameter
  set alone. The same candidates give identical verdicts, reasons, states and digests when they are
  derived in order, in reverse order, each in a generator session of its own, or each in a fresh
  process. This holds although the kernel writer persists across derivations.
  [test_derivation_independence.py](../../tests/test_derivation_independence.py) checks it with the
  real generator and is skipped without the generator or the ROCm compiler. For a kernel with more
  than 16 waves the property rests on a separate Origami change that Kintsugi depends on. The
  derived state holds a cycle count, `MathClocksUnrolledLoop`, which TensileLite's cycle pass
  computes with Origami. Without that change the count of such a kernel can differ from one
  derivation to the next, and its state and digest differ with it.
- TensileLite ends some code generations with `printExit`, which raises `SystemExit`. The oracle
  catches the exit and records a refusal, so the exit does not end the process.

A library's worker can also run helper processes that derive candidates beside it.
[Helper processes](helper-processes.md) describes them.

## Why code generation is part of legality

Parameter validation does not check code. A kernel can pass `_build_and_validate_solution` and still
fail when the library is built for the device. Three kinds of failure are known.

- The kernel needs more than 256 VGPRs.
- The kernel has a bias in a compute type that the kernel writer lacks.
- The MAC kernel writer fails on a kernel with `LocalSplitU`.

Each of them shows only when the assembly is written. The oracle therefore generates the code of
every candidate, so that these kernels are refused on the CPU.

## What the oracle does not prove

The oracle does not prove numerical correctness. A kernel that TensileLite derives and generates can
still compute wrong values. Kintsugi runs no kernel and has no numerical check of its own. It takes
a configuration that TensileLite accepts as valid.

One case shows what depends on that. An fp32 MAC kernel whose `ThreadTile` is not a multiple of its
`VectorWidth` computes wrong values in the last part of each thread tile. A tile of 6 with a width
of 4 is such a kernel, and so is a tile of 3 with a width of 2. The
[gfx1201 case study](case-study-gfx1201.md) reports kernels of this kind that wrote NaN. The search
varies the two parameters independently, and Kintsugi has no rule of its own that ties them.
Kintsugi's CPU checks cannot find the defect, because they run no kernel.

The remedy is a rule in TensileLite's solution validation that refuses a MAC kernel whose
`ThreadTile` is not a multiple of its `VectorWidth`. The rule is a separate TensileLite change that
Kintsugi depends on. With the rule, the oracle refuses such a kernel with TensileLite's reason.
Without it, the oracle takes the kernel as legal and a library can hold it.
[test_zeroshot.py](../../tests/test_zeroshot.py) asserts the refusal, so it needs the rule as well.

## Epilogue

A library carries the default epilogue of the hipBLASLt API. It is `oracle.EPILOGUE`, with these
fields.

```
UseBias=1, Activation=True, ActivationType=hipblaslt_all, UseScaleAlphaVec=1
```

The epilogue is probed when a synthesis is set up, before any search, for each type and layout. It
is dropped in two cases.

- Building the `ProblemType` with the epilogue raises. Any exception is caught and treated as a
  refusal.
- No probe kernel is legal with the epilogue, while some probe kernel is legal without it.

The comparison in the second case uses the matrix-instruction probes when any of them is legal
without the epilogue. Otherwise it uses every probe. The note that the library records quotes the
refusals of the probes that are legal without the epilogue. The
[gfx1201 case study](case-study-gfx1201-build.md) names the types that were built without the
epilogue there.

The epilogue is a runtime switch of each kernel and has no tuning objective of its own. It can still
change the legal kernel space, because every candidate is derived with it. Whether Origami's latency
includes a cost for the epilogue has not been checked either way. Treat the performance of a request
that uses the epilogue as unmodelled.

When a build specifies required epilogue features, this probe is skipped. The type is synthesized
without the epilogue, and the features are attached after selection.
[Required settings](required-settings.md) describes them.

## Mode

The mode of a library is MI or MAC. The mode choice works as follows.

1. It tries the instruction shapes `[16,16,16,1]`, `[16,16,32,1]`, `[32,32,8,1]` and `[16,16,4,1]`
   first. Then it tries every other shape that TensileLite's tables list for the types.
2. Each shape is derived as a small probe kernel, with a wave tile of 2 by 2 and a wave group of 2
   by 2, and is scored with Origami at M = N = K = 1024.
3. The mode is MI at the first shape that TensileLite accepts and that Origami scores with
   `mi_known`. `mi_known` means that the instruction is in Origami's hardware profile for the type.
4. If no shape qualifies, the mode is MAC, which uses vector fused multiply-add.

The instruction type is the MAC type of operand A, as at run time. A 4-bit or 6-bit A therefore asks
for the 4-bit or 6-bit instruction. The result of the choice records the operand, storage and MX
block fields that the scorer was given, as `scorer_inputs`.

`mi_known` exists because TensileLite and Origami can disagree about an instruction. TensileLite
derives `[16,16,4,1]` for fp32 on gfx1201, and Origami has no such instruction in its profile and
would score the kernel with a placeholder latency. Without the flag, such a type would be built in
MI mode from kernels whose scores are placeholders.

A supported MX case changes the choice. It starts from the kernel of the case's plan, as
[MX cases](mx-cases.md) describes.

## Related pages

- [Zero-shot library builds](overview.md) shows where this stage runs in a build.
- [Helper processes](helper-processes.md) describes the processes that derive and score beside a
  library.
- [Problem types](problem-types.md) describes the probes that use the oracle and the mode choice to
  give a type its verdict.
- [Kernel space](kernel-space.md) describes the search space that is built once the mode is known.
- [Scoring](scoring.md) describes how Origami and the roofline score the legal kernels.
- [Required settings](required-settings.md) describes required epilogue features.
