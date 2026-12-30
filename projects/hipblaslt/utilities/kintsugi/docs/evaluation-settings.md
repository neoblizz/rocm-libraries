# Evaluation settings

This page lists the settings of the methodology that times a zero-shot library on a GPU, and
shows how to print, override or replace them. It is for anyone who plans a GPU evaluation of a
frozen zero-shot job or needs to change how it is timed.

The plan needs no methodology from the caller. Kintsugi ships one,
[`advisor/zeroshot/default_methodology.json`](../advisor/zeroshot/default_methodology.json). It
states how the product team times GEMMs with `hipblaslt-bench`, as far as that is documented. It
is one document for every architecture. What depends on the architecture or the problem is
derived when the plan is rendered.

[Evaluation methodology](zero-shot/evaluation-methodology.md) gives the evidence behind each
default. This page says what each setting is and how to change it.

## The shipped default

Every entry of the document names its source and a status.

| Status | Meaning |
| --- | --- |
| `documented` | A document or a record states the value |
| `owner-instruction` | The owner of the evaluation asked for the value |
| `inferred` | No document states the value |
| `override` | An override set the value and gave no source |

| Setting | Default | Status | Bench option, and what it is |
| --- | --- | --- | --- |
| `initialization` | `trig_float` | owner-instruction | `initialization`. The perf problem sets and geko use this value. The bench's own default is `hpl` |
| `rotating_buffer` | `512` | documented | `rotating`. The data-cache flush, which cycles through copies of the buffers (`TESTING.md`) |
| `icache_flush` | `false` | inferred | `flush`. The instruction-cache invalidate. No product record states it, and the bench's tuning mode and geko turn it on |
| `gpu_timer` | `false` | inferred | `use_gpu_timer`. Off is the bench's default host timer |
| `iterations` | `{"target_ms": 100, "overhead_us": 6}` | inferred | `iters`, per case. The count is `ceil(target / (max(compute time, memory time) + overhead))`, from the device's nominal limits. The rule is the product dashboard's, and its two constants are not published. A positive integer fixes the count |
| `warmup_iterations` | `{"iterations_divided_by": 1}` | documented | `cold_iters`. Untimed launches before the timed batch, as many as the timed ones. One product run on another architecture holds a fifth |
| `type_names` | a table | documented | The bench's names of TensileLite's types, for `a_type` to `compute_type`. A type without a name is refused, never guessed |
| `library_dirs` | `evaluation/libraries/zero-shot` and `evaluation/libraries/baseline` | inferred | The library directory each side's command names, relative to the job directory. The two sides of a case differ in nothing else |
| `load_evidence` | a description | inferred | What each side's run records of the library it loads. That is one launch with `HIPBLASLT_LOG_LEVEL=4`, whose log names the directory, and the digests of that directory |
| `uid_capture` | a description | documented | Where the launched SolutionUID comes from, which is the lines `print_kernel_info` adds |
| `condition_sizes` | `1` | inferred | On at most how many of a library's fresh evaluation sizes each run-time condition is timed. It is fewer when fewer fit, and the plan's condition catalog holds each count. No document says how many. One is the least that shows which kernel serves a condition and how fast |
| `aggregation` | `geomean` | documented | Per case, the baseline's time over the zero-shot time. Across the fresh cases, the geometric mean |

## The timing command

The timing command also holds alpha 1, beta 0 and the heuristic's first solution. These are the
values of the product rows and the bench's defaults.

The command selects the library with `HIPBLASLT_TENSILE_LIBPATH`. Each side's command names the
directory that `library_dirs` gives that side, and a result row reports the command as planned.
Stage each side's built library at its directory, or override the two paths before planning.

The command first clears `HIPBLASLT_TUNING_FILE`. With that variable set, the bench flushes the
instruction cache whatever `icache_flush` says. It also clears the two solution-selector
variables `TENSILE_SOLUTION_SELECTION_METHOD` and `TENSILE_PREDICTION_LIB`.

The device limits behind `iterations` are the nominal ones of
[`advisor/models.py`](../advisor/models.py) for the job's architecture, and the plan records
them. An architecture without nominal limits needs a count, or a `device` in the rule. The
`device` names its peak rates by the model's type classes.

## Run-time conditions

Run-time conditions are a third section of the document, `conditions`. They cover beta, bias,
activation, padded layouts and similar parts of a request. The section holds the arguments of
each condition, which are placed at `{condition}` of the timing command, and the optional
settings `condition_sizes` and `request_capture`.

The default states the conditions whose bench arguments are given by the option table of the
bench's parser, in hipBLASLt's `clients/bench/src/client.cpp`, or by a bench input for timing.
They are a nonzero beta with C and D together or apart, C and D together, a bias that follows D
of each listed type, each activation, an alpha vector or device scalar, a general batch and
operand scaling. Switches and enumerated values come from the option table. The nonzero beta is
1, as geko's bench input and the tuning how-to write it.

The command keeps its own alpha 1 and beta 0. When a scalar option is stated twice, the bench
takes the later value, so a condition placed last may restate an option of its own, once. Nothing
else is stated twice. A condition states no option of the case or of a setting, such as sizes,
transposes, types, iterations or initialization, because the plan would then record another
experiment than the bench runs. Every value is read by the type of its option.

The two sides of a case must be one command except for the library each loads. Alpha and beta
are recorded as the bench converts them for the library's compute type. An imaginary part counts
for a complex problem alone.

### Parameters of the conditions

Three inputs of the conditions are parameters. The default gives each the value of the product
dashboard's GEMM runs, and the bench's own default where the dashboard has none.

| Parameter of `conditions` | Default | Status | Source |
| --- | --- | --- | --- |
| `alpha_host_scalar.parameters.alpha` | `1` | documented | The dashboard's stored GEMM run records hold alpha 1 on every row examined |
| `padded_leading_dimensions.parameters.padding`, `padded_batch_strides.parameters.padding` | `0` | documented | The records hold every leading dimension at the stored row count and, on batched rows, every stride at the matrix size |
| `workspace.parameters.workspace_bytes` | `134217728` | inferred | The records examined, their metadata and the dashboard's pages name no workspace. This is the bench's default, 128 MiB |

These are the values of the bench's default request, which a library's base cases time. A plan
made from the default therefore lists each of these conditions that a library admits as
`excluded`, with that reason, and they do not make the plan `diagnostic`. A library without a
split kernel has no workspace condition.

When no base case of a library is a batch, no case issues a strided batch, and the row of the
batch strides says that. When a base case of a library does not issue the library's base
request, nothing times those values there. The conditions then stay planned and are named in
`diagnostic_reasons`.

An override gives a value to time, per server or per call. An example is
`{"conditions": {"alpha_host_scalar": {"parameters": {"alpha": 2}}}}`. A value to time is an
alpha that is not 1 once the bench has converted it, a padding of at least 1 element, or a
positive integer workspace below 134217728 bytes. An override that names a parameter the
condition does not take is refused.

A parameter is the value its cases request. Arguments that request another value make the plan
name the condition in `diagnostic_reasons`. They do so when they state a value themselves or
build one around the placeholder. The alpha is the one input the arguments may state themselves.
Without `{alpha}` in them, the default's alpha says nothing, and an alpha that an override gives
must be the one they state.

The hipBLASLt guides show examples of options, not a timing recipe. The general-batched guide
uses alpha 1.5 and beta 0.5, and the FP emulation guide uses a 32 GiB workspace.

This holds for the shipped default, with or without overrides, timed by `hipblaslt-bench`. A
replacement methodology is the caller's own recipe. It states a value to time for each
condition, and a padding of 0 or an alpha of 1 there is named in `diagnostic_reasons`.

The default states no bias that follows A or B. The bench then needs its gradient mode and a
bias stride, and the plan's check does not model that recipe. A plan for such a library names
the condition in `diagnostic_reasons` and stays `diagnostic`.

## The library-load proof

The library-load proof has two parts. Its command checks the frozen logic files against
`libraries.sha256`, and it passes without a built library. Which library a timing process loaded
is shown by what `load_evidence` describes, and the plan repeats that description with each
side's directory.

## Command checks

Commands are checked before a plan is published.

- A command is plain words, and a placeholder is a plain `{name}`. Quoting, shell syntax, a
  format specification and a conversion are refused.
- For `hipblaslt-bench`, each option carries only the setting it means. `iters` carries the
  iterations and `flush` the instruction-cache flush, for example. The initialization and the
  type names are ones the bench's parser accepts, and counts fit its signed 32-bit integers.
- Any other executable is a replacement runner. It is checked for structure and against its own
  help capture.
- Every rendered command is checked again, counts included.
- With a help capture of the bench that will run (`bench_help`), every option a command emits
  must be listed there, and must take a value only where the capture says so. Without a capture,
  the acceptance check's `bench_flags` check stays unavailable.

## Print the methodology

To see what a plan would use, call the tool `kintsugi_evaluation_methodology` or run
`python3 -m kintsugi.advisor.zeroshot.evaluation methodology`. Both print the effective document
with the source and the status of every entry.

## Change the methodology

An override changes single entries. A replacement is a whole document.

This override changes one setting for one plan. It is the tool argument
`methodology_overrides`.

```json
{"settings": {"icache_flush": {"value": true}}}
```

This override records another warm-up, with its source.

```json
{"settings": {"warmup_iterations": {"value": {"iterations_divided_by": 5},
                                    "source": "team benchmarking note", "status": "documented"}}}
```

A server applies the same kind of document to every plan it makes. This command reads it from
`overrides.json`. A server that reads no existing logic starts only with the three device
variables set to `-1`, as [MCP server](mcp-server.md#server-options) describes.

```bash
HIP_VISIBLE_DEVICES=-1 ROCR_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1 \
  hipblaslt-kintsugi mcp --no-existing-logic --evaluation-overrides overrides.json
```

Overrides are a partial document, merged into the default entry by entry. Objects merge, `null`
removes an entry, and any other value replaces. A changed value takes the `source` and the
`status` given with it, and status `override` when none is given. The server's overrides apply
first, then the call's. An unknown step, setting or field is refused, and so is a value the
merged document does not accept. Nothing is published then.

A replacement is a complete document. It is the tool argument `methodology`, or
`--evaluation-methodology FILE` for a server. A call's replacement also sets the server's layers
aside, and the plan says so with `not_applied`. The `methodology` and `plan` commands of the
evaluation command line take an overrides file or a replacement too, as their help shows.

A methodology or overrides file holds one JSON object. `null`, a list or a repeated key is
refused. A server that reads no existing logic reads its two files once its deny rules exist,
inside the file-read audit of the session. A file under a denied root, directly or through a
link, stops the server.

## What the plan records

`plan.json` holds the effective document, its sha256 and its source, such as `built-in default`,
`built-in default with overrides` or `replacement (call)`. It also holds the layers the document
was resolved from, every overridden value with who changed it (`overridden`, with path, from and
to) and what was derived from the architecture.

`results.json` repeats the document, the source and the overridden values. The acceptance
check's `plan` check names the source. A plan whose record was edited, or that was issued under
another version of the default, is refused.

## Add a setting

Adding a setting takes an entry in `methodology.SETTINGS` and one in the default document. The
merge and the record name no setting, so they need no change. A step must also be one the plan
renders, listed in `evaluation.PLANNED`. A registered step without that is refused, not dropped.
What the options of another bench executable mean goes into `methodology.RUNNERS`. The two
modules are [`methodology.py`](../advisor/zeroshot/methodology.py) and
[`evaluation.py`](../advisor/zeroshot/evaluation.py) in `advisor/zeroshot`.

## Related pages

- [Evaluation methodology](zero-shot/evaluation-methodology.md) gives the evidence behind each
  default.
- [Evaluation](zero-shot/evaluation.md) states the rules of planning, recording and checking an
  evaluation.
- [Zero-shot MCP tools](zero-shot/mcp-tools.md) describes the tools that plan, record and check
  an evaluation.
- The [evaluation runbook](zero-shot/runbook-evaluation.md) gives the evaluation steps in order.
- [MCP server](mcp-server.md#server-options) explains the server options that name a
  methodology.
- [Runtime edits](runtime-edits.md#the-request-and-the-workspace) describes the workspace
  default that a tuning run shares with this methodology.
