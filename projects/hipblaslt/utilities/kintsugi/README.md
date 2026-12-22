# hipBLASLt Kintsugi

Kintsugi proposes one parameter change at a time on the kernel hipBLASLt already
selects, and records what each change rests on: a static check, a model's forecast
or a measurement. A change belongs to one of two tiers:

| Tier | What it changes | How it is tested | What it produces |
| --- | --- | --- | --- |
| Runtime (no recompile) | A launch override of the installed kernel: `GlobalSplitU` or `WorkGroupMapping` | `run` predicts it with Origami and times it against the unchanged kernel | A measured win becomes a row of an optional tuning-cache overlay |
| Compile-time (rebuild kernel) | Stored kernel state: tile and workgroup geometry, memory path, scheduling | `structure` loads it as library creation would, `patch` writes the logic change, and you rebuild and time it | A logic YAML patch and the commands to rebuild and time it. Never an overlay row |

hipBLASLt keeps the same kernel and its original settings whenever an overlay does not match.

```text
logic YAML -> candidates -> predictions -> queue -> benchmark -> export       runtime tier
    |         TensileLite    Origami                  |           |
    |                                                 v           v
    |                                            report JSON   overlay CSV
    |                                                 |           |
    +-> structure ---------------------------> graph, visualize  hipBLASLt runtime
    |   TensileLite, Origami                          |
    |                                                 v
    +-> patch -> logic patch -> rebuild       graph JSON and HTML             compile-time tier
```

## Quick start

With Python 3.10 or later, try the bundled report from the repository root.
This first step needs no GPU, compiler or installed Python packages:

```sh
cd projects/hipblaslt/utilities
export PYTHONPATH="$PWD/../tensilelite${PYTHONPATH:+:$PYTHONPATH}"
python3 -m kintsugi visualize --report kintsugi/tests/fixtures/viz/example.json --output example.html
python3 -m kintsugi graph --report kintsugi/tests/fixtures/viz/example.json --output example.json
```

Open `example.html` to explore the [optimization graph](#optimization-graph) of the
example, or read the same graph from `example.json`. The benchmarks package also
installs `hipblaslt-kintsugi` as an alternative to `python3 -m kintsugi`.

To make a fresh report on the CPU, stay in the same directory:

- `candidates`, `structure` and `patch` need the [TensileLite planner](../../tensilelite/tensilelite/Kintsugi/README.md), `rocisa` and the ROCm compiler.
- `predict` and the forecasts of `structure` need [origami-score](../../../../shared/origami/README.md#json-adapter) on `PATH` or set via `KINTSUGI_SCORER`. Run it inside the checkout containing the logic YAML.
- `run` includes both steps. `graph` and `visualize` need them only to add the compile-time tier with `--logic`. The other commands need neither.

```sh
root=../library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full
logic=$root/aquavanjaram/gfx942/Equality/aquavanjaram_Cijk_Ailk_Bljk_BBS_BH_Bias_UserArgs.yaml
python3 -m kintsugi run --logic "$logic" --dry-run --output preview.json --html preview.html
```

`preview.html` shows the graph of the planned runtime edits with their predictions and
example timings from `mock_timings.json`, next to every structural parameter of the same
kernels with the values TensileLite accepts or refuses. **A preview cannot produce an overlay.**

For a real measurement, choose an idle GPU matching the logic file. Point `--bench`
at a build of `hipblaslt-bench` with structured output and start with two edits:

```sh
python3 -m kintsugi run --logic "$logic" --bench ../build/release/clients/hipblaslt-bench \
  --devices 0 --limit 2 --receipts receipts --output measured.json \
  --html measured.html --overlay wins.csv
```

Example summary (illustrative):

```text
4 candidates, 2 queued; measured 2: 1 win, 0 losses, 1 unresolved (1 unstable), 0 skipped, 0 errors; 1 overlay row
```

`wins.csv` is created only if an edit wins. An error on another edit does not
discard that win. Kintsugi never replaces an existing overlay.

## Structural edits

`structure` takes each kernel that an exact row selects and, for every parameter in
[structural_parameters.json](../../tensilelite/tensilelite/Kintsugi/structural_parameters.json),
stores each value next to the current one in the solution and loads it with TensileLite's own
library loader, from the fields the logic file stores, as a rebuild would. The verdict is
therefore the generator's, not a model of it:

- **Legal or refused**, with the generator's reject reason, for example `Kernel Uses 82432 > 65536 bytes of LDS`.
- **What it derives again**: macro tile, depth, threads per workgroup, loop iterations and LDS bytes against the device limit.
- **Companions.** Some edits are legal only once TensileLite derives another stored value again, such as a vector width. The plan names that value and the reason the edit fails without it.
- **Kernel or library.** Whether the rebuild compiles a new kernel, or only stores a launch argument in the library.
- **Forecast.** One Origami forecast per exact row of the kernel, where the model reads a field the edit changes. Otherwise the edit stays unmeasured with the reason; a forecast of exactly no change is not shown as one.

| Group | Parameters |
| --- | --- |
| Tile and workgroup geometry | `MIWaveTile`, `MIWaveGroup` (`WorkGroup` follows it), `DepthU` |
| Memory path | `PrefetchGlobalRead`, `PrefetchLocalRead`, `DirectToLds`, `DirectToVgprA`, `DirectToVgprB`, `1LDSBuffer`, `LdsPadA`, `LdsPadB`, `GlobalReadVectorWidthA`, `GlobalReadVectorWidthB`, `LocalReadVectorWidth`, `WaveSeparateGlobalReadA`, `WaveSeparateGlobalReadB`, `SourceSwap` |
| Scheduling | `ScheduleIterAlg`, `StaggerU`, `StaggerUStride`, `StaggerUMapping` |
| Launch arguments stored in the logic | `WorkGroupMappingXCC`, `WorkGroupMappingXCCGroup`, `GlobalSplitUCoalesced`, `GlobalSplitUWorkGroupMappingRoundRobin` |

The last group changes no kernel binary, but neither the runtime nor `hipblaslt-bench` can
override these at launch, so they are tested by a rebuild as well.

To test a value, let `patch` check it and write the change, then rebuild and time the kernel:

```sh
python3 -m kintsugi structure --logic "$logic" --output structure.json
python3 -m kintsugi patch --logic "$logic" --solution 0 --set 'MIWaveTile=[2,8]' --diff ../../../edit.patch
(cd ../../.. && git apply edit.patch)   # the diff names paths from the repository root
(cd .. && invoke build -ca gfx942 -f 'gfx942/Equality/*')
```

`patch` asks the generator about exactly this edit, rewrites only the lines of the fields
that change, in either layout TensileLite writes, and then loads the patched file to confirm
that it derives the requested values and quantities. It refuses an edit the generator refuses
(exit code `3`, with the reason) and never writes an invalid file. Repeat `--set` to change
several parameters as one edit. The edited solution gets a new `SolutionUID`, because it is no
longer the kernel that any overlay row was measured on. Time the rebuilt kernel with
`hipblaslt-bench` on the problem sizes of its exact rows before keeping the patch.

A structural edit is never queued, measured or exported by `run`: its `--edit` and
`--target` options accept only runtime parameters, and an overlay row has no column for
stored kernel state.

## Parameter space

The parameter space is TensileLite's own configuration space, shown for one logic file or
one size group of a tuning config. It needs no report, planner, scorer or benchmark: only the
generator's loader, or the benchmark step's derivation without its build and run.

```sh
hipblaslt-kintsugi space catalog --arch gfx942 --json           # every field TensileLite knows
hipblaslt-kintsugi space light --logic logic.yaml --slot 0 --row 0 --json
hipblaslt-kintsugi space export --logic logic.yaml --output space.html
hipblaslt-kintsugi space moves --logic logic.yaml --slot 0                 # every move from a kernel
hipblaslt-kintsugi space slice --logic logic.yaml --slot 0 --fields DepthU,1LDSBuffer --values DepthU=32,64
hipblaslt-kintsugi space why --logic logic.yaml --slot 0 --set PrefetchGlobalRead=3
hipblaslt-kintsugi space parity --logic a.yaml --logic b.yaml --output parity.json  # isolated vs whole-file answers
hipblaslt-kintsugi space region --config tune.yaml --arch gfx942 --problem 0 --group 0
hipblaslt-kintsugi space light --config tune.yaml --arch gfx942 --permutation 13 --json
hipblaslt-kintsugi space export --config tune.yaml --arch gfx942 --permutation 0 --output space.html
```

- **Field.** One TensileLite state key in a namespace, such as `solution/DepthU`,
  `problem/DataType`, `derived/LdsNumBytes` or `launch/GlobalSplitU`. The catalog is generated
  from the generator: the registered parameters, the matrix-instruction keys, the problem type
  and internal support defaults, the keys the derivation assigns and the probed capabilities.
- **Witness.** One stored kernel that the loader accepted: the value the file requested for
  every field, where that request came from, and the value the generator derived. A witness is
  the only thing that asserts legality. The page draws it as one line through one value per
  field. No edge joins two values on its own.
- **Unchecked.** A kernel that stores `NoReject` or names a handwritten kernel is a declaration:
  it is lit, labelled `unchecked`, and has no moves. It is counted in no band and supports no
  pin: the counts on the page are of accepted witnesses.
- **Context.** The capability facts of the target are fields of the folded context lane. Open
  the lane to see them lit with the problem type and the internal support parameters.
- **Rows.** Selecting an exact row adds the launch sizes and never changes the kernel. Rows in
  an index order the row reader does not support are reported as `indeterminate`. A row key
  keeps every component the file stores, whatever its width.

`space export` writes one offline page (Canvas 2D and DOM, no network, a hash-only content
policy, the same bytes for the same input). Pick a kernel by slot, tile (`256x128`), row
(`4096x1024`) or name; the inspector lists every bound field with its requested and effective
value and its origin. Click a value to pin it: the kernels that bind every pin remain, and a
value none of them binds goes hollow. Hollow means unknown, not illegal. A selected kernel
that does not bind a new pin is deselected, so nothing of it stays lit. A column's footer
counts the values an accepted kernel binds; a value that was only requested is drawn and not
counted.

`--logic` repeats to put several files in one page, `--slot N` opens the page on a kernel,
`--space-json FILE` also writes the `kintsugi.space/1` documents, and `--no-rows` leaves the
exact-row index out: the page then says the rows of a kernel are unknown, not that it has
none. The exporter refuses a page above 20 MB and names the smaller scope to ask for; it never
drops content silently.

### Evidence

Saved files attach to the space as evidence: properties of witnesses, never new witnesses.
Attaching evidence changes no byte of the catalog, the witnesses or the queries, and a page
without any evidence is the same parameter space.

```sh
hipblaslt-kintsugi space evidence --logic logic.yaml --report report.json --structure plan.json \
    --receipt receipt.json --query moves.json --reads --score-origami --compare 0:1:0 \
    --output space.json
hipblaslt-kintsugi space export --logic logic.yaml --report report.json --output space.html
```

- **Moves and refusals.** A legal runtime edit of a report is a launch move of its stored
  kernel on its exact row, and a legal structural edit of a plan a kernel-wide move, each
  with its changes, closure and quantities as planned, its realization (`launch_override`
  only for a tunable launch value, `rebuild_library` or `rebuild_kernel`) and a recipe:
  `arguments`, `operations`, `commands` and `realization`. A move no realization applies
  has no recipe. A structural edit the generator refused as pinned but accepted with new
  companions is a refusal of the fixed request beside a `released` move. A refused edit is a
  refusal with the generator's reasons, unchanged, and never has a recipe. The legacy edit
  identifiers (`logic-row-v1`, `logic-solution-v1`) are kept as aliases and resolve both ways.
- **Oracle queries.** `--query FILE` attaches saved `moves`, `why` or `slice` query records of
  the oracle, byte for byte, to the document that holds their base witness. Each is checked
  against that witness, its catalog and context; a fixed move only answers an accepted
  request, and a released move only a refused one. A refusal's rules are then the call site
  the oracle recorded; a saved report or plan keeps only the text, so its rules are inventory
  templates that match it, shown as a hint.
- **Comparisons.** A forecast or a measurement is about an ordered pair of invocations on one
  exact row, with that row's full key, and one device; both launches are resolved values.
  `delta_pct = 100 * (trial - base) / base`. A forecast ends `ok` (the only status with a
  number, and `tie` when it is exactly zero), `blind` (the model cannot see this change),
  `unsupported` (with its reason), `error` or `not_asked`. Timings of the fixture verifier
  are previews: they make no runtime record. A finished bench measurement records what each
  launch did at run time. A structural move's comparison launches the move's result, not a
  stored witness.
- **Reads.** `--reads` records, per kernel, the fields the returned state copy of its
  derivation read. With the scorer, a `model-reads` record says which fields Origami reads.
- **Unbound.** A fact that matches no stored witness is listed as unbound and lights nothing.

A file passed as `--report` or `--query` may hold one record or an array of them. A fact
binds only when its whole identity agrees: logic file (with no companion files), architecture,
CU count, accepted slot, and an exact row that selects that slot with the same problem size.
`--compare` and `--origami` are refused without `--score-origami`.

The page shows the selected kernel's moves (legal, refused, normalized, indeterminate or a
released companion), with a selected row narrowing launch moves to that row. Choosing a
certified move bends the lit path to the values it reaches and shows its recipe with a copy
button that reports whether the clipboard took it; a refused, normalized or indeterminate
request says why it has none. Move rows answer Enter and Space.
The `Rules` overlay, off by default, lists the rule-inventory entries that name a focused
field or explain a focused refusal, and the influence edges the moves report.

`space moves`, `space slice` and `space why` ask the generator from one accepted kernel, loaded
alone. A move is an accepted request: it names the kernel it reaches and the patch that stores
it. When a request is refused with every other input held, the answer with the companion fields
re-derived (such as `DepthU` and the vector widths) is reported beside it with the companion values it changed; matrix-instruction
fields are never released. A refusal is a record with the generator's message and its rule,
never a move. A request whose checks were bypassed, or whose derivation raised an unexplained
exception, is `indeterminate`, as is a value of another type than its field registers that the
generator accepts without a type check. Every pin is kept exactly as typed: an answer never
certifies a request other than the one asked. A slice is bounded to three axes and 4096 cells;
a cell with a value outside its field's registered domain is `unprobed`, and a slice is
`closed` only when every axis covers its field's registered domain and every cell was decided.
`why` says whether a value is refused, normalized, accepted or outside the registered domain,
and how many stored kernels of the file bind it. Each move exports its patch as typed `set`
and `remove` operations and carries its result witness as the bindings in which it differs
from the base, so a reader can check the result identifier without the generator.

`space parity` replays sampled answers by reloading whole logic files, stratified by library
type, layout and move class. It reports per stratum and per library type how many reloads were
checked against the targets (`--per-stratum`, default 200; `--per-type`, default 2000), names
every shortfall and why, and lists every stratum with a disagreement. It returns `0` when the
measurement is complete and every reload agrees, `1` on a disagreement and `3` when the
measurement is incomplete. A reload that fails for want of a tool decides nothing. Passing the
report to `space moves`, `slice` or `why` with `--parity-report FILE` hides the answers of every
stratum it found a disagreement in.

### Tuning configs

A tuning config is read in the `benchmark-config` profile, the way a benchmark run reads it:
`BenchmarkProcess` for one problem (`--problem N`, an index into `BenchmarkProblems`) and one
size group (`--group N`), for the architecture `--arch` names. Nothing is built, benchmarked
or run on a device.

- **Region.** Without a permutation, the config is a region: each field shows the values the
  size group requests and how many of its permutations request each. A region is a set, not a
  path: it has no witness and the page draws no line through it. The entries of each `Groups`
  list stay joint: the page lists them with the permutations that take each, and no
  combination outside them is ever a permutation. When two groups set one parameter, the
  later group's value wins, as the generator merges them, and the earlier entry's value is
  marked overridden. A field that some permutations do not request counts them as absent. A
  size group with empty `ForkParameters` has no fork permutation; its custom kernels are
  counted apart.
- **Permutation.** `--permutation N` derives the permutation a benchmark run would derive at
  that position, through `_build_and_validate_solution`. An accepted one is a witness of the
  `benchmark-config` profile: one line, like a stored kernel. The 9-element matrix
  instruction, the automatic wavefront size and the MI geometry the step converts are kept
  apart from what the config requested.
- **Refused or indeterminate.** A check that fails, with the generator's message, is
  `refused`. An exception the benchmark step would have swallowed is `indeterminate`, never
  `refused`, and draws no line. Without a ROCm compiler that can probe the architecture, the
  region is still read and every chosen permutation is `indeterminate`.
- **Profiles stay apart.** A config's witness and a stored kernel with equal values belong to
  different profiles and contexts: they never share a support set, and pins never cross files.

`space export` takes `--config` with or without `--logic`; its `--permutation` repeats. The
config selectors (`--arch`, `--problem`, `--group`, `--permutation`) are refused without
`--config`. A config is read as `.yaml` or `.json`, as a benchmark run reads it.

`kintsugi.space.reader` reads and checks a document with the standard library alone. The
benchmarks installation ships the contract module it imports, so it needs no TensileLite.
It ships the evidence module too, so evidence and query records are always checked: a
reader never accepts a record it could not check.

The optimization graph below is unchanged.

## Optimization graph

`graph` and `visualize` turn a report into one graph that shows why each edit was
proposed, what stopped it, what a model predicts and what was measured. With only a
report they need no GPU, compiler or scorer. With `--logic` they also replay the
structural parameters of that logic file, or read a saved plan passed as `--structure`.

| Node | Meaning |
| --- | --- |
| `problem` | An exact row: M, N, K, batch, with its tile grid, workgroups and grid occupancy |
| `solution` | The kernel hipBLASLt selects for that row, with its stored configuration and, with a structure plan, its derived quantities and LDS use |
| `parameter` | One parameter of that kernel. Runtime: stored value, launch value per row, range and support flag. Compile-time: stored value and the count of legal and refused values next to it |
| `derived`, `constraint` | A quantity an edit changes (workgroups, split workspace, macro tile, LDS bytes) or a guard it must pass |
| `edit` | One proposed change, legal or not, with its guard trace, forecast, measurement and recipe |
| `outcome` | Win, loss, unresolved, skipped, error, blocked, illegal, queued, not queued, preview, or legal and waiting for a rebuild |

Edges are typed: `selects` (problem to kernel), `configures` (kernel to parameter),
`couples_to` and `constrains` (parameter to quantity or guard), `proposes` (parameter
to edit), `perturbs` (edit to quantity), `satisfies` and `blocked_by` (edit to guard,
with the reason) and `outcome` (edit to result, with predicted and measured change).

Every node, edge and edit carries a `tier` (`runtime` or `compile_time`) and a `provenance`:

| Provenance | Badge | Meaning |
| --- | --- | --- |
| `static_oracle` | ORACLE | Determined on the CPU by the logic file, TensileLite's solution generator or a static guard. Exact and repeatable |
| `analytical` | PREDICTED | Forecast on the CPU by a named model. Not a measurement |
| `measured` | MEASURED | Observed on a GPU: timed against the unchanged kernel, or refused by the runtime |
| `unmeasured` | UNMEASURED | Neither measured nor usefully forecast, or stopped by a guard |

Each edit also has one evidence class, in this order of precedence: `measured`, `blocked`,
`analytical`, `unmeasured`. Its `evidence` object keeps the three sources apart: `static`
(the guard that stopped it and why), `analytical` (model, kind and predicted change) and
`measured` (change, spread, decision and timings, or why there is none).

The guards follow the order of a run: planning (range, generator legality, LDS capacity,
runtime support flag), queueing, binding, timing and the decision. One guard is computed
rather than observed: hipBLASLt drops a solution whose split workspace exceeds
128 MiB, so the graph marks such an edit as blocked before it is measured.

### In a browser

`visualize` writes one offline HTML file. Its page loads nothing from the network.

- **Tier is a colour and a badge**: RUNTIME (no recompile) or COMPILE-TIME (rebuild kernel) on every parameter and edit.
- **Evidence is a line style and a word**: solid for the oracle, dashed with PREDICTED and the model's change, bold with MEASURED and the measured change, dotted for UNMEASURED, muted with ⊘ for BLOCKED. A percentage is a change in kernel time, so negative is faster.
- **Filters.** Tier (Both, Runtime, Compile-time), Evidence (All, Measured, Analytical, Unmeasured, Blocked), outcome and parameter. Search by size (`4096x1536x64`), kernel, parameter or edit ID.
- **Click a parameter or an edit to edit it.** The panel shows the current value, the legal domain, the oracle's verdict, and the analytical forecast beside the GPU measurement, which reads "not measured on GPU yet" until there is one. Pick a value or type another.
  - Runtime: the exact `run` command for that row and target, as a dry run on the CPU or a bench on a GPU, plus the edit spec as JSON. Add it to the batch to compose one run of several edits.
  - Compile-time: the `patch` command, the logic YAML diff it writes, the rebuild and timing commands, and a structural edit spec as JSON. A refused value shows the generator's reason instead.
- Columns run from problems to outcomes. Structural values sit beside their parameter. Drag to pan, scroll to move, hold Ctrl and scroll to zoom.
- Select a node to highlight what it depends on and what it affects. Double-click, or press Focus, to lay out only that neighborhood.
- The Structure tab counts the edits of each tier by evidence, and lists where edits stop, lose or win. Each count filters the graph to those edits.

The page draws only the nodes near the view, so a graph of thousands of structural values opens quickly.

### For scripts and agents

`graph` prints a structural summary, or writes `kintsugi.graph/2` JSON:

| Field | Contents |
| --- | --- |
| `tiers`, `provenances`, `evidence_classes` | The vocabulary above, with each tier's cost and rule |
| `nodes`, `edges` | The typed graph. Each item has `tier` and `provenance`. Nodes of one exact row share that row in `rows` |
| `parameter_domains` | Per parameter: tier and, for runtime, range, neutral, alternative and automatic value; for compile-time, group, registered values, stored values and the counts of legal and refused candidates |
| `constraints` | Every guard with tier, pass and fail counts and reasons, and every derived quantity with its formula or unit |
| `edits` | Per edit: tier, provenance, selector, parameter change, derived changes, ordered guard trace, forecasts, measurement, `evidence` and `recipe` |
| `runnable_commands` | Commands to replan, preview or measure the queue or one runtime edit, and to replay the structure; `requires_gpu` marks those that need a device |
| `command_template` | Parts of the runtime commands, and under `structural` the patch, apply, rebuild and timing commands |
| `summary_index` | Edits by status, parameter, problem and kernel; counts by tier, provenance and evidence; wins, regressions, blockers, regimes, bottlenecks, and untested edits of both tiers, best forecast first |

The `recipe` of an edit says how to apply it:

| Tier | `recipe` |
| --- | --- |
| Runtime | `kind: runtime_override` with the `--edit` arguments, the preview and measure command IDs, and the bench option and overlay column of the override |
| Compile-time | `kind: logic_patch` with the `patch` arguments, `rebuild` (`kernel` or `library`), the fields that fall back to the file's defaults in `unset`, and `patch`: the exact lines to replace, counted from the first line of the solution. A refused edit has no recipe |

To test one runtime edit, pass its exact row and parameter. The preview needs no GPU:

```sh
python3 -m kintsugi run --logic "$logic" --edit 12:GlobalSplitU --dry-run --output edit.json
python3 -m kintsugi run --logic "$logic" --edit 12:GlobalSplitU --target GlobalSplitU=4 \
  --bench ../build/release/clients/hipblaslt-bench --receipts receipts --output edit.json
```

A selection replaces the default queue, so it also measures an addition without
`--include-additions`. Naming an edit that was not planned, or is illegal, is an error.

## Agent layer (MCP)

`hipblaslt-kintsugi mcp` (or `python3 -m kintsugi.mcp`) serves Kintsugi to an agent over the
[Model Context Protocol](https://modelcontextprotocol.io) on stdin and stdout. A person can then
ask in their own words, for example "I want the most optimized kernel for this GEMM size" or
"build me a complete Origami library for bf16 with bias at 80% or more, without any GPU, in
twenty minutes". The server speaks the protocol with the standard library alone. It starts
with `python3 -P` so a file in the client's working directory cannot shadow a module. Register
it with a client, for example:

```json
{
  "mcpServers": {
    "kintsugi": {
      "command": "python3",
      "args": ["-P", "-m", "kintsugi.mcp", "--work-dir", "<work directory>"],
      "env": {"PYTHONPATH": "<checkout>/projects/hipblaslt/utilities:<checkout>/projects/hipblaslt/tensilelite"}
    }
  }
}
```

The logic tree (`--logic-root`) and the benchmark (`--bench`) are chosen by whoever starts the
server; a tool call cannot change them. The agent works in one of three modes, and asks the
person which one applies when the request does not say. A request that rules out a GPU ("cpu
only", "without a GPU", "I don't have a GPU") never runs one, and a request that both asks for
and rules out a GPU gets a question:

| Mode | Needs | What happens | Writes |
| --- | --- | --- | --- |
| `gpu` | A GPU, `hipblaslt-bench` | Ranks the pool analytically, times every installed kernel for each size, then asks the optimization graph of the shipped Equality file for the best runtime edits of an exact row and measures them with `run` | An Equality logic YAML of the measured winners, and an overlay CSV for a measured edit win |
| `analytical` | The CPU | Ranks the pool with an analytical backend and takes the fastest kernel per size | An Equality logic YAML |
| `library` | The CPU | Chooses how many and which kernels an Origami library needs, within the time budget | An Origami (`Prediction`) logic YAML |

**The pool.** The request's problem type (input, output and compute types, layout, bias,
gradient, activation, auxiliary output, scaling) is matched against the headers of every logic
file of the architecture. The kernels of the exact matches in one device directory form the
pool; handwritten and unchecked kernels stay out. Without an exact match the agent is told the
nearest files and what differs, and nothing is guessed.

**Backends.** `roofline` is a first-order model in the advisor itself: tile and wave
quantization, loop iterations bounded by the nominal matrix peak and an assumed L2 bandwidth,
and the HBM bound, for gfx942, gfx950, gfx90a, gfx1100 and gfx1201 (others need the `hardware`
argument). It is unvalidated and ranks; it does not measure. `origami-analytical` and
`formocast` are Origami's models through `origami-score`, which models gfx942, gfx950 and
gfx1201: the roofline shortlists 16 kernels per size and the scorer ranks them, reading each
kernel's own latency from a probe row. Neither scores Stream-K kernels. `auto` is
`origami-analytical` when `origami-score` is installed and models the architecture, else
`roofline`; naming an Origami backend it cannot use is an error. `gpu` times with
`hipblaslt-bench` and only in mode `gpu`. Kernels a runtime predicate of the logic would refuse
for a size (minimum free sizes, split-K minimum K, batch, buffer offset limits, the split-K
workspace cap) are not candidates for that size.

**How many kernels.** Efficiency is the best pool kernel's predicted time over a kernel's
(`basis: pool`, the default) or the size's roofline over the kernel's time (`basis: roofline`).
A greedy cover adds the kernel that brings the most sizes to the target until every size the
pool can reach is there (a greedy covering set, not a proven minimum). Refinement then adds
kernels while one raises the mean efficiency over all sizes by more than 0.2%, up to
`max_kernels`. The result separates `first_covering_kernels` from `refinement_kernels` and
lists the coverage after each kernel, the sizes below the target, the sizes no pool kernel
serves and what stopped the cover. Without sizes, the coverage set is a logarithmic grid of M,
N and K from 64 to 16384 and the sizes the shipped logic of the type was tuned for.

**Checks.** Every written file holds copies of shipped kernels with new `SolutionUID` values,
and is staged, loaded with TensileLite's library loader as library creation would load it, and
checked against the runtime predicates of the sizes it serves. A kernel the loader refuses is
replaced and the file is checked again. Only an `accepted` (or, without the generator,
`unchecked`) file is published, and an existing file is never overwritten. `outcome` is
`accepted`, `partial` (written, but short of the target or cut short), `unchecked` or `failed`;
a failed job is a tool error.
Loading is not assembling, running or timing: rebuild the library and time it. The result's
install hint names where the file goes in the logic tree and the build filter to rebuild.

**Time budget.** A library build models until 60% of `time_budget_s` (default 600 seconds),
chooses until 80% and spends the rest writing and checking the file; the default coverage grid
is sized to fit the budget. A build cut short still writes
its selection and says so in `budget` and `coverage.stopped_by`.

| Tool | Does |
| --- | --- |
| `kintsugi_capabilities` | Lists the logic tree, TensileLite's loader, `origami-score`, `hipblaslt-bench`, GPU device nodes, and the modes and backends available here |
| `kintsugi_parse_request` | Reads the request in English and returns the structured request, what it assumed and the questions to ask |
| `kintsugi_find_logic` | Lists the logic files that serve a problem type, exact matches first |
| `kintsugi_rank_kernels` | Ranks the pool for sizes with an analytical backend; writes nothing |
| `kintsugi_optimize_gemm` | Runs mode `gpu` or `analytical` as a job |
| `kintsugi_build_library` | Runs mode `library` as a job |
| `kintsugi_job` | Returns a job's state, progress and result |

A tool waits up to `wait_seconds` (default 50) for its job and otherwise returns the job to
poll. Arguments are checked against each tool's schema before anything runs. Results and files
go under the work directory, one directory per job, unless `output_dir` names a new or empty
directory relative to the work directory. When the client closes stdin, the server lets
requests in flight finish briefly and then cancels running jobs. Every result names its `backend` and its `evidence`: `analytical` for a
forecast, `measured` for a timing. The prompts `optimize-gemm` and `build-library` start the
two conversations.

## How a measurement works

1. **Probe.** hipBLASLt writes the selected kernel's cache row, including the full problem key, build stamp and installed index.
2. **Check.** Skip the edit if the solution UID differs from the plan or hipBLASLt rejects the override.
3. **Time.** Alternate baseline and edited launches of that index using the benchmark's adaptive GPU timing.
4. **Decide.** For stable timings, require a median gain above the noise floor and a log speedup above the combined log spread.
5. **Export.** Replay the decision, copy the key and kernel identity from hipBLASLt's row and add the winning override.

## Commands

Use `python3 -m kintsugi COMMAND --help` for details.

| Command | Input | Output |
| --- | --- | --- |
| `candidates` | `--logic FILE` | Candidate plan of runtime edits, including rejected edits and unresolved rows |
| `structure` | `--logic FILE` | Structure plan: every structural parameter of each selected kernel, with the generator's verdict and a forecast for the values next to it; `--no-forecast` skips the scorer |
| `patch` | `--logic FILE --solution N --set NAME=VALUE` | The checked edit as a unified diff on stdout or in `--diff FILE`, and the patched logic in `--output FILE` or `--in-place` |
| `predict` | `--candidates FILE` | Predictions for the same incumbent before and after each edit |
| `prioritize` | `--candidates FILE --predictions FILE` | Report with ordered queue |
| `benchmark` | `--report FILE` from `prioritize` | Report with one measurement per queued edit |
| `export` | `--report FILE` from `benchmark` or `run` | Report with exported rows; `--overlay NEW.csv` writes them |
| `graph` | `--report FILE` | Optimization graph JSON; optional `--logic FILE`, `--structure FILE` and `--title TEXT` |
| `visualize` | `--report FILE` | `--output FILE` writes the graph as self-contained HTML; optional `--logic FILE`, `--structure FILE` and `--graph-json FILE` |
| `run` | `--logic FILE` | Report through export, optional `--overlay NEW.csv`, `--html FILE` and `--graph-json FILE` |
| `space catalog` | `--arch NAME` | Catalog JSON: every field TensileLite knows for that architecture, with domains, lanes and rules |
| `space light` | `--logic FILE --slot N`, or `--config FILE --arch NAME --permutation N` | What one stored kernel or one config permutation binds: requested and effective values and origins; `--row R` adds the launch sizes of a stored kernel |
| `space region` | `--config FILE --arch NAME` | What an unexpanded size group requests: per field, each value with the number of permutations that request it, and the joint group entries |
| `space export` | `--logic FILE`, `--config FILE --arch NAME`, or both | `--output FILE` writes the parameter space as self-contained HTML; optional `--slot N`, `--permutation N`, `--no-rows`, `--space-json FILE` and the evidence options |
| `space moves` | `--logic FILE --slot N` | Moves JSON: every request of the default probe set from that kernel, its state and its move; `--field P` asks one field and `--complete` every registered value |
| `space slice` | `--logic FILE --slot N --fields P[,Q[,R]]` | Slice JSON: the state of every cell; `--values P=V1,V2` picks an axis's values, `--set P=V` pins another field |
| `space why` | `--logic FILE --slot N --set P=V` | Why JSON: the state of one request, its reasons, rules, released answer and supporting kernels |
| `space parity` | `--logic FILE` (repeatable) | Parity JSON: sampled isolated answers checked by whole-file reloads, per stratum and library type, with the gate's completeness and shortfalls |
| `space evidence` | `--logic FILE` | The `kintsugi.space/1` document with evidence attached: `--report`, `--structure`, `--receipt`, `--query`, `--reads`, `--score-origami` |
| `mcp` | None | Serves the [agent layer](#agent-layer-mcp) on stdin and stdout; optional `--work-dir DIR`, `--logic-root DIR`, `--bench PATH` and `--wait SECONDS` |

Repeat `--report` for `export`, `graph` or `visualize`. Multiple runs retain separate
reports and graphs in a JSON array. The queue takes legal runtime removals first, then changes.
For `graph` and `visualize`, `--logic FILE` adds the kernel state stored in a report's own
logic file (every exact row, stored parameter values and support flags) and the compile-time
tier of that file. The graph of `run --html` includes that tier as well.

| Option | Effect |
| --- | --- |
| `--output FILE`, `--json` | Save a stage's document or print JSON instead of a summary. For `visualize`, the output is the HTML file; for `patch`, the patched logic YAML. |
| `--structure FILE`, `--no-structure` | For `graph` and `visualize`: use a saved structure plan of a `--logic` file instead of replaying it. For those and `run`: leave the compile-time tier out. |
| `--no-forecast` | For `structure`: replay only, without asking the scorer. |
| `--arch NAME` | For `space catalog`: the architecture whose fields and domains to print, such as `gfx942`. With `--config`: the architecture the config is read for. |
| `--config FILE`, `--problem N`, `--group N` | For `space light`, `space region` and `space export`: the tuning config, the index into its `BenchmarkProblems` (default 0) and the size group of that problem (default 0). |
| `--permutation N` | For `space light`: the permutation to light. For `space export`: a permutation to derive as a witness; repeat it for several. |
| `--slot N`, `--row R` | For `space light`: the solution slot in the logic file and, optionally, an exact row that selects it. For `space export`, `--slot N` is the kernel the page opens with. |
| `--no-rows`, `--space-json FILE` | For `space export`: leave the exact-row index out of the page, and also write the `kintsugi.space/1` documents as JSON. |
| `--field P`, `--complete`, `--fields P,Q`, `--values P=V1,V2`, `--set P=V` | For `space moves`, `slice` and `why`: a field is named as in the logic file (`DepthU`) or with its namespace (`solution/DepthU`); values are JSON (`true`, `32`, `[2, 8]`). `--set` repeats. A field named twice, as an axis or in `--values`, is an error. |
| `--parity-report FILE` | For `space moves`, `slice` and `why`: a `space parity` report; the answers of every stratum it found a disagreement in are indeterminate. |
| `--per-stratum N`, `--per-type N`, `--kernels N`, `--budget SECONDS`, `--seed N` | For `space parity`: the reloads asked per stratum and per library type, the most kernels starred per library type, the time limit per library type and the sampling seed. |
| `--report FILE`, `--structure FILE`, `--receipt FILE` | For `space evidence` and `space export`: attach a saved report, structure plan or runtime receipt as evidence (repeatable). A receipt joins the edit an attached report names, and its record must replay against that edit. |
| `--query FILE` | For `space evidence` and `space export`: attach saved oracle query records (`moves`, `why`, `slice`) to the document holding their base witness (repeatable). |
| `--reads` | For `space evidence` and `space export`: attach the fields each kernel's returned state copy read during its derivation. |
| `--score-origami`, `--origami DIR`, `--compare BASE:TRIAL[:ROW]` | For `space evidence` and `space export`: forecast ordered comparisons of the first file's kernels with the native Origami scorer found in `DIR` or beside `origami-score`; without it every forecast is `not_asked`. `--compare` and `--origami` need `--score-origami`. |
| `--solution N`, `--set NAME=VALUE` | For `patch`: the solution index in the logic file and a structural parameter with its new value, read as YAML. Repeat `--set` to change several parameters as one edit. |
| `--diff FILE`, `--in-place`, `--keep-uid` | For `patch`: write the unified diff to a file, rewrite the logic file itself, and keep the solution's UID instead of assigning a new one. |
| `--compute-units N` | Supply the CU count for automatic splits and structural forecasts if the file has no `CUCount`. A conflicting scorer profile cannot supply a forecast. |
| `--target NAME=VALUE` | Replace one parameter's default target without filtering out other parameters. Repeat for different names. |
| `--scorer PATH`, `--backend NAME` | Choose the Origami executable and prediction backend (default: all). |
| `--include-additions`, `--limit N` | Queue additions last; measure only the first N eligible edits. |
| `--edit ROW:NAME` | Queue only the named edit of an exact row, for `prioritize` and `run`. Repeat for more edits. |
| `--dry-run`, `--fixture FILE` | Preview bundled or custom timing pairs without invoking a benchmark. |
| `--bench PATH`, `--bench-args STR` | Select the bench executable and append the same extra options to the probe and timed calls. |
| `--devices LIST`, `--max-workers N` | Choose GPU indices (for example `0,2` or `all`) and cap parallel work. |
| `--workspace BYTES`, `--timeout SECONDS` | Set the workspace budget (default: 256 MiB) and time limit per process (default: 60 seconds). |
| `--repeats N`, `--noise-floor-pct PCT` | Set the number of timing pairs (default: 5) and the minimum median gain (default: 1%). |
| `--max-spread-pct PCT` | Limit the spread of either timing series (default: 5%). |
| `--launch-retries N` | Allow up to N relaunches per benchmark process killed by a signal before writing a result (default: 2). |
| `--receipts DIR` | Save each edit's result and reuse it when repeating the command. |
| `--retry-interrupted`, `--retry-errors` | Restart interrupted edits or edits with saved errors, respectively. |
| `--work-dir DIR`, `--logic-root DIR`, `--wait SECONDS` | For `mcp`: where job results and written logic go (default: `kintsugi-mcp`), the logic tree to search (default: this checkout's, or `KINTSUGI_LOGIC_ROOT`) and how long a tool waits for its job (default: 50). `--bench` sets `hipblaslt-bench` for GPU mode (or `KINTSUGI_BENCH`). |

### Scheduling and resuming

One worker per visible GPU takes the next edit. Busy GPUs are skipped unless
selected explicitly. Results stay in queue order. To resume, repeat the command
with the same receipts directory. Retried edits restart at the probe without
mixing samples across attempts.

### Measuring well

Use a quiet GPU and run only one Kintsugi job per GPU. In the summary, `relaunches`
counts processes restarted after a signal, not timeouts or reported errors.
`unstable` counts the subset of unresolved edits that failed a stability check.

Unstable timings stay unresolved and never produce an overlay row. Every timed
launch must report `converged` or `stable`, and neither series may exceed the
spread limit (100 times the sample standard deviation of log times). A known
bitwise failure prevents export; `null` means bitwise equality was not checked.

## Files and exit codes

| JSON schema | Contents |
| --- | --- |
| `kintsugi.candidates/1` | Architecture, CU count, problem type, source, edits, unresolved rows and equivalence groups |
| `kintsugi.predictions/1` | Plan digest, scorer provenance and predictions keyed by edit ID and backend |
| `kintsugi.fixture/1` | `cases` keyed by edit ID, optional `default`; each has `pairs_us` of `baseline` and `edited`, optional `bitwise_ok` |
| `kintsugi.measurement/1` | Verifier, decision, detail, timings and spread limit; real runs also record launch statuses, probe, commands, device and relaunch count |
| `kintsugi.report/1` | Candidates with predictions, queue, measurements, environment, exported rows and exit code |
| `kintsugi.structure/1` | Architecture, CU count, problem type, source, exact rows, parameter table and, per selected kernel, each structural parameter with its replayed candidate values; forecasts under `predictions` |
| `kintsugi.structural-edit/1` | The verdict of `patch` for one edit: legality and reasons, re-derived companions, changed fields and quantities, and the diff with its checksum |
| `kintsugi.graph/2` | Tiers, provenances and evidence classes; typed nodes and edges; parameter domains, constraints, edits with evidence and recipes, runnable commands and a summary index |
| `kintsugi.advisor/1` | A result of the agent layer: the request's context and pool, backend and evidence, the choice per size or the coverage, the written logic file and its validation, and the assumptions made |

Kintsugi checks the logic and plan digests, the report checksum and the queue.
These checks detect corruption, not forgery; use only trusted files.

Exit codes describe the stage, not individual edits. A completed benchmark or
preview returns `0`; check the summary or report for skipped and failed edits.
`export` and a real `run` return `0` with at least one overlay row, otherwise `3`.
`patch` returns `0` for a legal edit and `3` for one the generator refuses.
`space parity` returns `0` for a complete measurement without a disagreement, `1` for a
disagreement and `3` for an incomplete measurement.
Other codes: `2` invalid input, `4` benchmark unavailable (no executable or usable
device), `5` schema or consistency error.

## Enable a measured overlay

Set these variables before starting the application, using the same build and device:

```sh
export HIPBLASLT_TUNING_MODE=cache
export HIPBLASLT_TUNING_CACHE_PATH="$PWD/wins.csv"
export HIPBLASLT_TUNING_OVERLAY=1
```

The overlay is off by default. Each CSV entry carries the original problem key,
installed identity and workspace, one override, the measurement digest, latency
statistics and a checksum. See the
[runtime guide](../../docs/how-to/how-to-use-hipblaslt-offline-tuning.rst#using-a-kintsugi-overlay)
for workspace requirements and fallback checks.

## Limits

- Planning requires a source checkout and uses only exact-size logic rows.
- Predictions are unvalidated estimates. They never determine eligibility or select a kernel.
- A structural edit is checked by the generator and forecast by a model, never measured by Kintsugi. Legal means TensileLite derives the kernel, not that the kernel assembles, computes correctly or runs faster: rebuild, run the hipBLASLt tests and time it.
- Structural candidates are the values next to the stored one, one parameter at a time. `patch` accepts any registered value and several parameters at once.
- Only the first win per full problem key in report and queue order is kept. Overrides are never combined.
- An overlay is bound to the exact hipBLASLt build and device class used for measurement.
- Only the C++ extension's single-GEMM `algoGetHeuristic` path applies edits. Explicit tuning takes priority. The C API, grouped GEMM and `hipblaslt-bench` never apply overlays.

Run the CPU tests with `python3 -m pytest -q kintsugi/tests`.
