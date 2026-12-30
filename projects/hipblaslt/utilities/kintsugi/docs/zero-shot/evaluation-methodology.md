# The default evaluation methodology

An evaluation plan takes every bench command from a methodology document. Kintsugi ships a default
one, so a plan needs no methodology from the caller. This page says what the default sets, what
evidence each setting rests on, and why the default is built the way it is. Read it before you rely
on a plan made from the default, or before you override part of it.
[Evaluation settings](../evaluation-settings.md) lists every setting by name and shows how to
override or replace the document.

## The document

The default is the file [default_methodology.json](../../advisor/zeroshot/default_methodology.json),
read and checked by [methodology.py](../../advisor/zeroshot/methodology.py). It describes how the
product team times GEMMs with `hipblaslt-bench`, as far as that is documented. The product launch
command is not published, so the timing command is a reconstruction.

It is one document for every architecture. What depends on the architecture or on the problem is
derived when the plan is rendered. The document can be overridden entry by entry, or replaced by a
complete document.

Every entry names its source and a status. `documented` means that an in-tree document or a stored
product run states the value. `owner-instruction` means that the owner of the method set it.
`inferred` means that the product timing recipe does not state the value, and that the default
derives it from the evidence that is available. An entry changed by an override that gave no source
has the status `override`.

## The settings and their evidence

| Setting | Default | Evidence |
|---|---|---|
| Initialization | `trig_float` | Owner instruction. The performance problem sets under `clients/scripts/performance/problems/` and the geko tuning utility use it. The product run records do not store it |
| Rotating buffers, which flush the data cache | `--rotating 512` | Documented in `TESTING.md`, in the performance problem sets and in geko, and stored on every row of the product run records |
| Instruction-cache flush | Off, so no `--flush` | Inferred. No product record states it. Off is the bench's default and what the performance problem sets leave. On is the default of the bench's tuning mode |
| Warm-up | `--cold_iters` equal to `--iters` | Documented in the performance problem sets and in the product runs of the architecture that the dashboard reports. The document notes one product run on another architecture whose warm-up is a fifth of the timed count, and an override of `warmup_iterations` gives that count |
| Timed iterations | Per case, `ceil(100 ms / (max(T_compute, T_memory) + 6 us))` | The rule is documented by the product dashboard. Its two constants, 100 ms and 6 us, are inferred |
| Timer | The host timer, so no `--use_gpu_timer` | Inferred. It is the bench's default |
| Solution selection and scalars | `--algo_method heuristic --requested_solution 1`, alpha 1 and beta 0 | Every product row, and the bench's defaults |
| Run-time conditions | One fresh size for each condition, with the arguments listed below | The count is inferred. The arguments come from the bench's option table and from in-tree documents. None is guessed |
| Aggregation | The geometric mean, over the fresh cases, of the baseline time divided by the zero-shot time | The relative performance that the dashboard reports |

In the iteration rule, `T_compute` is the time of the case at the peak rate of the device and
`T_memory` its time at the memory bandwidth of the device.

The case study reports what the instruction-cache flush and the warm-up changed in a measured
evaluation ([The GPU evaluation of the gfx1201 libraries](case-study-gfx1201-evaluation.md)).

## Why the default is built this way

### Fixed iteration counts

The default uses a fixed count per case. It does not use the bench's `--adaptive` mode. The product
recipe fixes the count per problem, and no product lane uses the adaptive mode (`TESTING.md`). One
plan entry is therefore one measurement.

### Device limits

The iteration rule needs the peak rate and the memory bandwidth of the device. The default takes the
nominal limits that Kintsugi already holds for the architecture of the job, in
[advisor/models.py](../../advisor/models.py), and records them in the plan. The same document
therefore serves every architecture.

Only the compute term of the rule scales with the peak rate. The memory term, the fixed overhead and
the rounding can leave a count unchanged when the limits change.

A `device` entry in the rule overrides the nominal limits, and so does a fixed count. An
architecture without nominal limits needs one of the two. A `device` entry names its peak rates by
the type classes of the model. Another name is refused.

### Type names

The names that the bench uses for the types of a problem come from a table in the document,
`type_names`. A test checks the table against the bench's parser. A type without a name in the table
is refused and never guessed. A half-precision compute type and the 4-bit and 6-bit types have no
name there.

### Library directories

Each side's command names the library directory of that side. The setting is `library_dirs`, and the
defaults are `evaluation/libraries/zero-shot` and `evaluation/libraries/baseline` under the job
directory.

The two sides of a case differ in nothing else, and each result row must state the options of its
planned command. A row that states another library directory is therefore refused. The check reads
what the runner reports. It cannot observe which library a timing process loaded, and the
library-load proof below is the evidence for that. Stage the built libraries in those directories,
or override the paths before planning.

### Environment

The default timing command starts with `env -u` for three variables. They are
`HIPBLASLT_TUNING_FILE` and the two variables that select solutions,
`TENSILE_SOLUTION_SELECTION_METHOD` and `TENSILE_PREDICTION_LIB`.

With the tuning variable set, the bench flushes the instruction cache without `--flush`. A recorded
"flush off" would then not describe the run. A `hipblaslt-bench` command that does not clear the
variable is refused.

### No verification step

The default holds timing and the library-load proof only. It has no step that verifies a kernel's
output ([Limitations](limitations.md)).

### Library-load proof

The command of the proof is `sha256sum -c libraries.sha256`. It checks the frozen logic files and
passes without a built library, so it shows nothing about the device library that a timing process
loads.

The setting `load_evidence` describes how to show which library a timing process loaded, and the
plan repeats that description with the directory of each side. The evidence is one launch per side
with `HIPBLASLT_LOG_LEVEL=4`, whose log names the directory, together with the digests of that
directory. The launched UID of every zero-shot row is further evidence.

### Command checks

A command is plain words with plain `{name}` placeholders.

For `hipblaslt-bench`, each option carries only the setting it means. For example, `--iters` carries
the iterations and `--flush` the instruction-cache flush. The initialization and the type names must
be ones that the bench's parser accepts, and counts must fit its signed 32-bit integers.

Every rendered command is checked again before the plan is published. With a `--help` capture, every
option that a command emits must be listed in the capture and may take a value only where the
capture says so.

Another executable is a replacement runner. Its commands are checked for structure and against its
own capture.

### What no setting captures

Two properties of a run are not held by any setting, and the plan cannot observe them. One is the
run order, for example both sides back to back on one device with alternating order. The other is
whether the clocks are pinned.

## Run-time conditions in the default

A methodology states run-time conditions in its `conditions` section. The arguments of a condition
are placed at `{condition}` in the timing command ([Run-time conditions](run-time-conditions.md)).

Each condition is timed on at most `condition_sizes` fresh sizes, and on fewer when fewer fit. The
default is 1. It is inferred, because no document says on how many sizes a condition should be
timed.

The default rests on the product run records. They hold alpha 1 and the packed layout and name no
workspace. The default therefore takes each argument from the bench's option table. It takes a value
only from a bench input that is meant for timing or, for a parameter, from those records, and it
takes the bench's default where the records hold none. The guides show examples of options. Those
are not values to time.

| Condition entry | Default arguments | Source |
|---|---|---|
| `beta`, `c_differs_from_d` | Beta 1, with and without `c_equal_d` | The option table. The value 1 is the nonzero beta of geko's bench input and of the bench commands in the tuning how-to. It is inferred, because no product row holds a nonzero beta |
| `c_equals_d` | `c_equal_d` | The option table, where it is a switch |
| `bias` | `bias_vector` and `bias_type` | The option table. The type comes from the header of the frozen library, and the bias follows D, which is the bench's default |
| `activation` | `activation_type` | The option table, with the bench's name of each activation that the library admits |
| `general_batched` | `batch_mode 1` | The option table and the general-batched how-to |
| `alpha_vector`, `alpha_device_scalar` | `scaleAlpha_vector` and `device_scalar_alpha` | The option table, where they are switches, and the changelog |
| `scale_ab_scalar`, `scale_ab_vector`, `scale_cd` | `scaleA` and `scaleB` at 1 or 2, `scaleC` and `scaleD` at 1 | The option table, where 0 is none, 1 is scalar and 2 is vector. A performance problem set times 2 |
| `padded_leading_dimensions`, `padded_batch_strides` | The four `ld` options or the four `stride_` options, with a `padding` of 0 | The option table. The stored GEMM run records of the product dashboard hold every leading dimension at the stored row count and, on batched rows, every stride at the matrix size. The larger problem set of the nightly uses the natural minimum stride too (`TESTING.md`) |
| `workspace` | `workspace` with `workspace_bytes` 134217728 | The option table. The product run records, their metadata and the dashboard's pages name no workspace, so the value is the bench's own default of 128 MiB. It is inferred. The bench commands of the FP emulation guide give 32 GiB, which is above the runtime's cap |
| `alpha_host_scalar` | `alpha` with an `alpha` of 1 | The option table. The product run records hold alpha 1 on every row. The general-batched guide gives 1.5 as an example. It is not a value to time |

A bias that follows A or B is not stated by the default. The bench then needs its gradient mode and
a bias stride, and no document gives that recipe. A plan for a library with such a bias names the
condition and is `diagnostic`.

### Restating alpha and beta

The timing command keeps its own alpha 1 and beta 0. When a scalar option is stated twice, the bench
takes the later value, and `{condition}` comes last in the command. A condition may therefore
restate an option of its own there.

### The three parameters

The last three rows of the table hold parameters, which are the padding, the workspace size and the
host alpha. They are set at the owner's instruction to the value of the product dashboard, or to the
bench's default where the dashboard has none.

Each of these values is the value of the bench's default request, and the base cases of a library
already time that request. A plan made from the default therefore excludes those conditions with
that reason, and it is not `diagnostic` because of them. Two cases differ.

- Without a batched base case, the row of the batch strides says that no case issues a strided
  batch.
- A base case that does not issue the base request of the library leaves the conditions planned and
  names them in the reasons of the plan.

An override of `conditions.<name>.parameters` gives a value to time. A replacement methodology
states its own values.

## Seeing the effective methodology

`kintsugi_evaluation_methodology` shows the methodology that a plan would use, without planning. So
does the following command.

```
python3 -m kintsugi.advisor.zeroshot.evaluation methodology
```

Both show the effective document, its sha256, its source, the overridden values and the steps and
settings that are known. They refuse what the plan would refuse. A server takes a replacement with
`--evaluation-methodology` and overrides with `--evaluation-overrides`, and a call can override
further.

## Related pages

- [Evaluation settings](../evaluation-settings.md) lists the settings by name and shows how to
  override or replace the methodology.
- [Evaluation after the freeze](evaluation.md) describes how a plan is made from the methodology and
  how its commands are checked.
- [Run-time conditions](run-time-conditions.md) describes how a condition is planned and what makes
  a plan diagnostic.
- [The evaluation runbook](runbook-evaluation.md) plans with the default methodology as written.
- [The GPU evaluation of the gfx1201 libraries](case-study-gfx1201-evaluation.md) reports the
  evaluations this method comes from.
