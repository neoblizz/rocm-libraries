# How a zero-shot build reads a request

A zero-shot build is started by one request, which can be plain English, structured fields or both.
This page describes how the server reads that request, which libraries each kind of statement
selects, when the server asks a question instead of building, and what the job records about the
request. Read it when a request selects something you did not expect, or when you write a client
that sends requests.

## What a request decides

The reading is the same in `kintsugi_parse_request` and in `kintsugi_build_library`. It is
implemented in [mcp/constraints.py](../../mcp/constraints.py), with the vocabulary in
[advisor/problem_words.py](../../advisor/problem_words.py). The generated reference lists the
arguments of both tools ([API reference](../api-reference.md)).

A request selects which libraries are built. It selects by data type, by problem class, by form, by
MX case, by layout and by batch count. It can also state required settings.

A request does not decide how the build works. The build chooses its own sizes, its budget policy
and its scoring configuration. A request that states a size list, a kernel cap, a target efficiency,
a time budget, an efficiency reference, a backend, a CU count or a hardware override gets a
question.

The parser records the stated values before it applies any default, including a flag that is
explicitly false. A stated field that the build has no selector for prompts a question before any
job starts. A request that matches no label returns `needs_input`.

A description is at most 4000 characters of plain English. When structured fields disagree with the
description, a zero-shot request gets a question.

## Reading a description

A description is read in two passes.

### Selectors

The first pass reads selectors and removes them from the text. A selector is a `name=value` pair, a
`--name` flag, a `hipblaslt-bench` option or a `HIPBLASLT_` enumerator.

The name of a selector is one of these.

- A request field, or `swizzle`.
- A key of TensileLite's default problem type, or one of its spellings.
- A bench option.
- An enumerator of the hipBLASLt API.

Each bench option and each enumerator either names request fields or carries the reason why a build
has no use for it. In the second case the question gives that reason.

A value that the field cannot take, two values for one field, and a `name=value` pair with an
unknown name each get a question.

A pair that names a kernel parameter that can be pinned, such as `StreamK=3`, joins the required
kernel parameters ([Required settings](required-settings.md)).

### English

The second pass matches the rest of the text against a literal vocabulary. The vocabulary holds the
ProblemType keys, common phrases such as "grouped GEMM", "A/B scaling" and "AmaxD", and words that
name one value of a key, such as "GemmA2A" or "pointer array".

A value that the two passes read differently gets a question. So do two targets or two batch counts.

When you use prose, check the `stated` part of the answer and the parsed fields.

### Type words

A type is one whole word, in both passes and as a field. `f32_c` is the complex type, and
`f8_fnuz_r` and `fp8` are different types. An 8-bit float that is named without an encoding takes
the encoding that the target computes.

### Type labels

A description may also name a problem type by its label, as a job writes it, for example
`f8xb8->f16/f32`. The arrow may have blanks around it, and it may also be the single arrow character
U+2192.

A label of TensileLite's typed-GEMM table ([Problem types](problem-types.md)) has these effects.

- It states all four types, with the 8-bit encodings it names.
- It selects the libraries of that type, and it does not select another type through a form.
- The words it joins are not read as types of their own.

The following rules decide the unclear cases.

- A request gets a question when any other word touches an arrow, when the text holds two labels, or
  when the rest of the text gives one of the label's types another value.
- A bare `fp8` beside a label takes the label's encoding.
- A mention of TF32 math agrees with a label that computes in TF32. It does not name an output type.
- An arrow that has blanks on both sides and joins no label is read as part of the sentence.
- A pair may have blanks around its `x`, as in `f8 x b8->f16/f32`.
- A request gets a question when a sign joins another word to the input of a label. The signs are
  `x`, `*`, `-`, `+`, `&`, `/` and the multiplication sign U+00D7. Kintsugi never falls back to the
  input type alone.
- A request gets a question when a type word is listed before a label with a comma, `and` or `or`
  and has no role such as input or output.

The words of a label are accepted as values of the type fields. `f32c` and `f64c` are read as
`f32_c` and `f64_c`, both there and in a description. Beside a label, `b8`, `f8n` and `b8n` are read
as `bf8`, `f8_fnuz` and `bf8_fnuz`, so a word that contradicts the label is asked about. In a text
without a label they are values of a type field only.

## What each statement selects

### Types

The server filters the supported labels of the target by input storage type, output type and compute
type. `all_types` leaves the inputs open. An explicit input beside `all_types` gets a question. An
output type or a compute type that is omitted stays open.

For example, `all_types=true, d_type=bf16, compute_type=fp32` selects every supported label with
BF16 output and an FP32 accumulator. The driver receives those labels explicitly, writes
`scope.all_types=false` and checks the subset. `kintsugi_problem_type_support` uses the same scope
when it is given the job. Only an unrestricted build of all types uses the coverage check of the
whole architecture.

### Problem class

Every stated ProblemType field is compared with the problem type of each library that the driver
would build. That problem type is TensileLite's defaults for the label and the layout, plus the
fields of a buildable form.

- For a field that is a switch, a true or false value must equal the switch.
- For a field that is not a switch, true means any value other than the default and false means the
  default.
- A written value must be equal. `UseScaleAlphaVec=5` does not accept 1, and "GemmA2A" does not
  accept `A2AGemm`.

A type is selected in three cases. All its libraries hold the fields, or one form on it holds all of
them in every layout the form is built for, or a supported MX case of it holds them.

A form inherits the fields of its type and can change the storage types. A probe that succeeded or
an optional epilogue cannot guarantee a field. A refusal quotes what the probes say about the forms
that set the field.

### Variants

`variants` takes `"all"`, class names or form names. It adds libraries to the selected types and
does not filter them. The driver validates the names, and each named class or form needs a kernel
for a selected type. Problem-class fields add the forms that hold them. The driver builds a form
beside the base libraries of its type, and the result says so. If the driver builds no forms, the
request gets a question. [Request forms](request-forms.md) describes the forms.

### MX cases

A request that states a field that an MX case sets restricts the MX cases of the job to those that
hold it ([MX cases](mx-cases.md)). Such fields are `mx`, the swizzle fields and the `mx_*` fields,
and a type word such as `mxfp8`. Each case is read as the base fields of its layout plus the fields
the case adds.

- `mx` and `swizzle` are met by either operand. `mx` means "has an MX block on A or B".
- An `mx_*` field states `mx=true`. Beside `mx=false` it gets a question.
- A scale type or a free block of an operand is held only when that operand has a block. On an
  operand without a scale, TensileLite's default is not a scale.
- `mx=true` builds the supported scaled cases beside the base libraries of their type, as a form is
  built.
- `mx=false` builds no scaled case. It keeps the unscaled swizzled cases of a type with a 4-bit or
  6-bit input.
- A case that holds the stated MX fields and is not buildable, undetermined or a check error stays
  in the coverage check.

A type is selected by its base libraries, by a form or by a supported case that holds every stated
field. When nothing is selected and a case that would hold the fields is not supported, the question
names that case, its stage and its reason.

No base library and no MX case of the job contradicts the request, whether or not the request states
an MX field. Two situations get the question that the section on layouts describes. They are checked
after the batch count has removed the types outside its range.

- A supported case that the job would build lacks a stated field that all base libraries of its type
  hold. A layout is such a field.
- A base library of a type that was selected through an MX case lacks the stated fields that an MX
  case does not set.

A variant named in `variants` is added as the section on variants describes. A request that states
no MX field restricts nothing. Every supported MX case of the selected types is then built and
required.

### Layouts

A transpose or a conjugation is a field of each library like any other. It is stated as `transpose`,
`trans_a`, `trans_b`, `TransposeA=false` or `transA`. The driver builds every supported layout of a
type, so a type is selected only when all its libraries hold the stated value. Otherwise the request
gets a question that lists the layouts the job would include.

### Batch

`HIPBLASLT_MATRIX_LAYOUT_BATCH_COUNT` is an `int32_t` and defaults to 1, so the parser accepts
counts from 1 through 2,147,483,647. A count selects the labels whose sampled batch range includes
it. The sampler still chooses the individual sizes. A sampler without a batch axis draws single
GEMMs. Only the default count is then accepted, and `batch=32` gets a question.

### Required settings and job control

The server merges the `required_settings` of a call with its own `--required-settings`. Only a
server that reads no existing logic accepts these settings.

A call can also set how long it waits, the output directory and a progress token. The wait is
between 0 and 600 seconds. Its default is 50 seconds when a job is started and 0 when a job is
polled.

## What the job records

`scope.json` records the selected labels and the constraints before synthesis starts. The job record
includes that scope and the effective request before the freeze. The effective request records the
same constraints, the normalized type codes, the fixed limits, the seed and the merged required
settings.

The result of a build has the effective request and no copy of the raw request. No default for an
efficiency reference, a target or a time budget therefore appears in it.

When forms are selected, the effective request holds them as the driver normalizes them. That is the
value that a driver which builds forms writes to the scope. `kintsugi_problem_type_support` with the
job checks those forms again.

## How an MX restriction is recorded and applied

A request that restricts the MX cases records two lists in the scope, under `mx_cases`. The lists
hold identifiers of the MX cases of the scope. They never hold a plain case, because a plain case is
the base library of its type.

- `required` holds the supported cases that the job builds.
- `excluded` holds the cases that lack the stated MX fields, whether they are supported or not.

Every supported case is in exactly one of the two lists. A case that holds the fields and is not
supported is in neither list and stays in the coverage check. So does a case that the matrix
excludes. Selection computes the lists, and the effective request holds the same lists.

The driver takes the lists as an argument of their own. The effective request alone restricts
nothing. Before it writes `scope.json`, the driver checks the lists against the cases it is about to
plan, and it then builds the required cases.

The coverage check takes the lists as an argument too and checks them against its own MX matrix. A
replay of the check reads them from the job record.

- A case in `required` must have its library.
- A library of a case in `excluded` is refused.
- A case in `excluded` needs no library, and the check does not fail because of such a case.
- The counts, the gap lists and the completeness of its `mx` section stay those of the architecture.

A record is malformed, and is not checked, if its `mx_cases` has another shape, null included. It is
also malformed if the scope and the effective request do not state the same lists, which includes
the case that one of them is absent.

A job with a restriction is never architecture-complete. The scope of its check is `subset` when it
excludes a case. The scope has no `mx_cases` when the request states no MX field, or when its types
have no MX case to build or to leave out.

## Where the request path gets its facts

The request path decides nothing about support itself. It reads what the build describes and asks a
question when a description is missing. The forms and the MX cases come from the coverage module and
the MX module, and the fields of each library from the oracle.

The batch range of a label is the batch interval of the label's sampling box in the shapes module.
Where the shapes module gives no domain per label, its common box, `shapes.BOX`, is read. A box
without a batch interval has no batch axis, and only the default count is then accepted.

The driver receives the selection that this page describes, together with the effective request,
which it records in the job before the freeze. It receives no labels for an unrestricted request for
all types. `kintsugi_problem_type_support` with a job passes the job's required settings to the
coverage check.

## Related pages

- [Zero-shot MCP tools](mcp-tools.md) describes the tools that take a request.
- [Problem types](problem-types.md) describes the labels and layouts a request selects from.
- [Request forms](request-forms.md) describes the forms that `variants` and problem-class fields
  add.
- [MX cases](mx-cases.md) describes the cases that MX fields restrict.
- [The problem-type coverage check](coverage-check.md) describes the check that a restricted job is
  held to.
- [Required settings](required-settings.md) describes the settings a request can require.
- [Design decisions and enforcement](design-decisions.md) gives the reason for the MX restriction
  rule.
