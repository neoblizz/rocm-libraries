# Run-time conditions

A GEMM request states more than its problem type and its sizes. It can carry a nonzero beta, a bias,
an activation, padded leading dimensions, a batch layout, an alpha vector, scaling or a workspace.
Kintsugi calls each of these a run-time condition. This page describes how the conditions of a
frozen library are derived, how the evaluation plan times them, how Kintsugi reads the request that
a `hipblaslt-bench` command states, and what is checked when results are recorded. Read it when a
plan is `diagnostic` because of a condition, or when you write the `conditions` section of an
evaluation methodology.

## How the catalog is derived

Everything on this page runs on the CPU after the freeze. These steps plan timing and check
Kintsugi's own records. None of them tests a kernel's output.

The catalog of conditions is derived for each frozen library from its header. The module is
[conditions.py](../../advisor/zeroshot/conditions.py).

The values that a library enables are enumerated first, from the `ProblemType` header of its logic
file. They are every activation of its whitelist, taken from the generator's table, every bias data
type it lists, its alpha-vector bits, its scaling and its batch layout.

Each value is then matched with the runtime predicate that reads it and with the option of the bench
client, `hipblaslt-bench`, that requests it. This page calls that program the client. The catalog
reads the following sources.

| Source | What is read |
|---|---|
| `ContractionProblemPredicates.hpp` | Every predicate, at any nesting, by its matching braces, and the request property each predicate reads, by the accessor it calls |
| `ScaleAlphaVec.hpp` | The modes a problem may request |
| `Contractions.py` | The stride assertions a kernel can carry |
| `client.cpp` | Every entry of every option group, with its default and whether it takes a value |
| `testing_matmul.hpp` | The activations that the client's epilogue switch forwards |
| `hipblaslt_arguments.cpp` | The layout that the client raises leading dimensions and strides to |

Two facts come from the hipBLASLt host, in `tensile_host.cpp`. They are the mode the host requests
for an alpha vector and the activation it requests for each epilogue. A session that reads no
existing logic is denied that directory, so the catalog carries copies of the two facts, and a test
holds the copies to the file.

## Planned and excluded conditions

Every pair of a library and a condition is either `planned`, or `excluded` with a reason and its
evidence. Only a planned condition needs timing cases, and a planned condition that gets none makes
the plan `diagnostic`. An excluded condition needs none.

| Condition | Planned when | Excluded, for example |
|---|---|---|
| `beta` (a nonzero beta, in place) and `c_differs_from_d` (a nonzero beta with C separate from D) | The header has `UseBeta` | A header with `UseBeta` false |
| `c_equals_d` (C and D are the same memory, beta zero) | Always | |
| `bias_<type>`, one per listed bias data type | The header has `UseBias` and the client's `--bias_type` can name the type | A library without an epilogue (`UseBias 0`), or a type the client has no name for |
| `activation_<value>`, one per whitelist value | A client name is forwarded to the value | A library without an epilogue, `sigmoid` (accepted by name and never forwarded), or a value with no client name |
| `padded_leading_dimensions` | Always. The kernels with stride assertions are counted | |
| `padded_batch_strides` | The library is a strided-batch library | A header with `StridedBatched` false |
| `general_batched` | `StridedBatched` is false | The default header, where it is true |
| `alpha_host_scalar` | Always | |
| `alpha_vector` | `UseScaleAlphaVec` has vector bit 1 | Mode 0 |
| `alpha_device_scalar` | `UseScaleAlphaVec` has the scalar bit, which is modes 5 to 7 | The default epilogue, mode 1 |
| `alpha_vector_mode_2` | Never. The host requests only modes 0, 1 and 4 | Every library |
| `scale_ab_scalar`, `scale_ab_vector`, `scale_cd` | The header enables that scaling | Base libraries |
| `workspace` | A kernel of the library uses a split workspace | A library with no such kernel |

A frozen library outside the set that the problem-type coverage check covers is in the catalog too.
Every condition of it is excluded for that reason.

The batch count is not a condition. It is an axis of the sampled sizes and of the evaluation sizes,
so the fresh cases time it. The predicates that read it are listed as size predicates.

## Conditions left to the base cases

A plan made from the shipped default methodology for `hipblaslt-bench` excludes one more group.
These are the conditions whose parameters the default keeps at the value of the client's default
request. That request has the following values.

- The default of `alpha`, read from the client's option table.
- The default of `workspace` with the client's tuning mode off, read from the same table.
- No padding, which is the packed layout that the client raises a request to.

The base cases of a library already time that request. The condition is therefore excluded, and its
row holds the parameter as the evidence. This turns rows that the table above calls planned into
excluded rows. [The default evaluation methodology](evaluation-methodology.md) gives the three
values.

Three special cases apply.

- The client's option table can write one of the two defaults as an expression that Kintsugi does
  not evaluate. Kintsugi evaluates a plain decimal number and, for the workspace size, one integer
  literal or a product of integer literals that stays inside a C++ `int`. A plan that needs the
  comparison then cannot make it. It excludes nothing on that ground, reports the catalog as
  unavailable and is `diagnostic`.
- Without a batched evaluation size, no case issues a strided batch. The row of the batch strides
  says that.
- A replacement methodology or a replacement runner gets no such exclusion.

## Nothing is left unclassified

The catalog accounts for every runtime predicate and every client option. Each runtime predicate
either reads a catalogued request property or is listed as a size predicate, a problem-type
predicate or a dispatch predicate. Each client option either states or qualifies a condition, or it
is listed as an option that does neither.

The module can report what it could not classify, and that report stays empty. Tests add a predicate
at several indentations, an option in a second option group, an activation, a bias type and an alpha
bit. Each addition either gets a verdict or is reported.

## The request a command states

Kintsugi does not look for particular flag names in a command. The module reads each rendered
command with the client's own option table and derives the request that the client would issue. It
takes the options the command states, the client's defaults for the rest, and the layout the client
raises the request to. The client raises a leading dimension to the stored row count, and a stride
to the matrix size unless `--any_stride` is given.

The derived request holds every field that a condition can change, from beta and alpha to the
strides and the workspace.

The command is read as the client's parser reads it. The parser is
`clients/bench/include/program_options.hpp`, and the module checks that file for the behavior it
relies on.

- After the `hipblaslt-bench` executable every word is an option or the value of one. An option is
  recognized by its exact name or its one-letter spelling, its value is the next word, and nothing
  else is accepted.
- An option of type `value<bool>` is a switch.
- A scalar option that is stated again takes the later value. A list option, such as a leading
  dimension or a stride, holds both values.
- Every value is read by the type of its option. A number must be one that the client's `sscanf`
  reads whole and that the option's type holds. `sscanf` reports no error for `1e40` read into a
  `float`, so this check is Kintsugi's own.

The words of another executable belong to a replacement runner. Only the client options among them
are read. The runner's own options are left to it, including those inside the arguments of a
condition.

The following rules apply to what the commands state. A rendered command that breaks a rule is
reported as a problem. Its condition then gets no timing cases, and the reason is listed in the
`diagnostic_reasons` of the plan. One rule is applied sooner. The methodology check refuses
condition arguments that restate an option of the timing command, and a methodology that is refused
publishes no plan.

- An option is stated once. There is one exception, which is the replacement the parser itself
  makes. The timing command states a scalar option, such as alpha 1 or beta 0, and the arguments of
  a condition, placed after it, state it again once. Only an option of that condition may be
  replaced.
- The arguments of a condition state options of run-time conditions only. A size, a transpose, a
  type, an iteration count or an initialization belongs to the timing command, and the methodology
  check refuses arguments that restate one.
- Alpha and beta are recorded as the client converts them for the compute type of the library, which
  is single, double or half precision or a 32-bit integer. An alpha that converts to 1 is the alpha
  of the base request, and a beta that converts to 0 is its beta, so neither states a condition. A
  beta of 1 does state one. A value that is not finite after the conversion is reported.
- The imaginary parts of alpha and beta count only for a complex compute type. The client drops them
  for a real type, so a nonzero imaginary part stated there is reported. A complex alpha or beta is
  recorded with both parts.
- A bias stride above M is reported for a bias that follows D, because the client refuses it.
- Scaling is read for each operand. A condition on A and B needs both.
- A bias that follows A or B is reported wherever it is stated. The client then needs its gradient
  mode and a bias stride, which this check does not read.
- Each side's command is checked. The two sides must state one request and be one command except for
  the library each loads. For `hipblaslt-bench` they differ only in the value of
  `HIPBLASLT_TENSILE_LIBPATH`, the variable that names the library. For another runner they differ
  in one word. Base cases are held to the same rule.
- A base timing case must issue the base request of the library. That is the client's default
  request, with beta 0, alpha 1, C separate from D, no bias, no activation and the packed layout, at
  the batch of the case and with the batch layout that the header makes mandatory.
- A condition case must be the condition and nothing else. The fields that the condition changes
  must have changed as it requires, so `--beta 0` is not the `beta` condition. The batch must be the
  batch of the case, every other field must equal the base request, and the header must admit the
  request.

The dispatch replay reads the same derived request. The command and the replay therefore cannot
disagree about what was requested.

## Conditions in the plan

For each planned condition the plan adds timing cases on both sides, the zero-shot library and the
baseline, marked as the sample `condition`. They use the first fresh evaluation sizes of the library
that fit, up to the number the methodology sets, and they carry the UID capture of the timing step.
The record then shows which kernel serves such a request and how fast it is.

Each condition case uses a fresh evaluation size, so it has a fresh case of the same shape to
compare with. A condition on a batch, which is `padded_batch_strides` or `general_batched`, fits
only the sizes whose batch is above 1.

The timing command itself must state the batch of each case through its `{batch}` placeholder. A
command that leaves a batched case at the client's batch of 1 makes the plan `diagnostic`.

Every flag comes from the methodology. A methodology states conditions with the following items.

| Methodology item | Content |
|---|---|
| `conditions.<name>` | The arguments of the condition, optional parameters, a source and a status. All activations share the entry `activation`, and all bias types share `bias` |
| `{condition}` in the timing command | The place where the rendered arguments go |
| Placeholders in the arguments | `{lda}` to `{ldd}`, `{stride_a}` to `{stride_d}`, `{activation}`, `{bias_type}`, `{bias_source}`, `{workspace_bytes}` and `{alpha}`, each computed per case |
| `parameters` | `padding` in elements, `workspace_bytes` and `alpha`. An override of the shipped default that gives another name is refused. At the values of the client's default request, which are 0, 134217728 and 1, the shipped default leaves the condition to the base cases |
| `settings.condition_sizes` | The largest number of sizes per library and condition. The `cases` entry of the catalog is the count that was planned |
| `settings.request_capture`, optional | How a result reports the request the client issued. When it is set, every timing result must carry the request |

A condition is left without cases, and the plan is `diagnostic`, in each of these situations.

- The methodology has no entry for the condition.
- The timing command has no `{condition}` placeholder.
- The methodology sets no `condition_sizes`.
- The rendered command does not state the condition.

A base case that is not the base request makes the plan `diagnostic` too. Each reason is listed in
the `diagnostic_reasons` of the plan.

The default methodology states the conditions whose bench arguments are documented and leaves the
others to an override ([The default evaluation methodology](evaluation-methodology.md)).

Each condition case records what its command states beyond the base request and the request
assumptions that it breaks. [The round loop and the selection check](selection-check.md) lists those
assumptions. The catalog and the cases are part of what the plan check derives again. A plan without
its condition cases is therefore not the plan that was issued.

## Conditions in the record

A timing row needs a launched solution UID on both sides. On the zero-shot side it must be a kernel
of the entry's own frozen library. On the baseline side it must not be a frozen kernel. If the ratio
of the two times is not finite, the row is not a measurement. A captured request, where one is
given, must equal the planned request.

The kernel match replays each zero-shot case under the request that its command states. A case the
replay cannot decide makes the kernel match `unavailable`. It never counts as agreed.

The baseline kernel match needs a replay of the baseline library's dispatch. Kintsugi has none, so
that match is `unavailable` ([Evaluation after the freeze](evaluation.md)).

The acceptance criteria are evaluated over the fresh cases only. The cases under each condition are
summarized apart, as are the known failing sizes of the build, and they enter no criterion.

## Related pages

- [Evaluation after the freeze](evaluation.md) describes the plan, the result sets and the
  acceptance check as a whole.
- [The default evaluation methodology](evaluation-methodology.md) gives the default arguments of
  each condition and their sources.
- [The round loop and the selection check](selection-check.md) describes the request assumptions.
- [The dispatch replay](dispatch-replay.md) describes the replay that the kernel match uses.
- [Limitations](limitations.md) lists what the condition cases do not cover.
- [The evaluation runbook](runbook-evaluation.md) gives the commands that plan and record an
  evaluation.
