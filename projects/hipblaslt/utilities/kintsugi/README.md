# hipBLASLt Kintsugi

Kintsugi improves the kernel hipBLASLt already selects, one parameter change at a time, and
records what each change rests on: TensileLite's own verdict, a model's forecast or a GPU
measurement. A change the runtime can apply at launch is measured against the unchanged kernel,
and a win becomes one row of an optional tuning-cache overlay. A change to the kernel itself is
checked by the generator and written as a logic patch for you to rebuild and time. Every result
can be read as JSON or explored in an offline page.

## The parts

| Part | Path | What it gives you |
| --- | --- | --- |
| [Runtime tier](#measure-a-runtime-edit) | `cli.py`, `bench_runner.py`, `cache_export.py` | `candidates`, `predict`, `prioritize`, `benchmark`, `export` and `run`: plan launch overrides of `GlobalSplitU` and `WorkGroupMapping`, time them and export measured wins |
| [Compile-time tier](#make-a-structural-edit) | `structure.py`, `logic_patch.py` | `structure` and `patch`: the generator's verdict on 25 structural parameters, and a checked logic YAML patch |
| [Parameter space](#explore-the-parameter-space) | `space/`, `space_html.py`, `viewer/space.*` | `space`: every field TensileLite knows, every stored kernel as a witness, oracle queries, and an offline viewer ([design language](DESIGN.md)) |
| [Evidence](#attach-evidence) | `space/collect.py`, `space/imports.py`, `space/origami.py` | `space evidence`: reports, plans, receipts and forecasts attached to the witnesses they concern |
| [Benchmark-config profile](#read-a-tuning-config) | `space/config.py` of the TensileLite planner | `space region`, `space light --config`: a tuning config read as a benchmark run reads it, without building anything |
| [Optimization graph](#read-the-optimization-graph) | `graph.py`, `graph_html.py`, `viewer/graph.*` | `graph` and `visualize`: why each edit was proposed, what stopped it, what was forecast and what was measured |
| [Advisor](#serve-an-agent) | `advisor/` | Finds the logic files and kernels for a problem type, ranks them and writes checked logic YAML |
| [MCP server](#serve-an-agent) | `mcp/` | `mcp`: the advisor as tools for an agent over the Model Context Protocol |
| [TensileLite planner](../../tensilelite/tensilelite/Kintsugi/README.md) | `tensilelite/tensilelite/Kintsugi/` | The generator side: candidate plans, structural replay and the `kintsugi.space/1` contract |

## Quick start

From the repository root, with Python 3.10 or later, render the bundled example report. This
needs no GPU, compiler or installed Python package:

```sh
cd projects/hipblaslt/utilities
export PYTHONPATH="$PWD/../tensilelite${PYTHONPATH:+:$PYTHONPATH}"
python3 -m kintsugi visualize --report kintsugi/tests/fixtures/viz/example.json --output example.html
python3 -m kintsugi graph --report kintsugi/tests/fixtures/viz/example.json --output example.json
```

Open `example.html`, or read the same graph from `example.json`. An installed benchmarks package
provides the same command as `hipblaslt-kintsugi`.

To plan a real logic file on the CPU, you also need PyYAML, the in-tree `rocisa` module on
`PYTHONPATH` (built by `invoke build`, under `build/release/tensilelite/rocisa`), a ROCm compiler
and [`origami-score`](../../../../shared/origami/README.md#json-adapter) on `PATH` or named by
`KINTSUGI_SCORER`. Then, in the same directory:

```sh
root=../library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full
logic=$root/aquavanjaram/gfx942/Equality/aquavanjaram_Cijk_Ailk_Bljk_BBS_BH_Bias_UserArgs.yaml
python3 -m kintsugi run --logic "$logic" --dry-run --output preview.json --html preview.html
python3 -m kintsugi space export --logic "$logic" --output space.html
```

```text
4 candidates, 3 queued; 3 fixture previews: 3 wins, 0 losses, 0 unresolved, 0 skipped, 0 errors; 0 overlay rows
```

`preview.html` is the optimization graph of the planned edits, with forecasts and example timings
from `fixtures/mock_timings.json`, beside every structural value TensileLite accepts or refuses.
`space.html` is the parameter space of the same file. **A preview never produces an overlay.**

| Needs | Commands |
| --- | --- |
| Python alone | `prioritize`, `export`, `benchmark --dry-run`; `graph` and `visualize` without `--logic` |
| TensileLite, `rocisa` and a ROCm compiler | `candidates`, `run`, `structure`, `patch`, `space`; `graph` and `visualize` with `--logic` |
| `origami-score` | `predict`, `run`; the forecasts of `structure` (skip them with `--no-forecast`) |
| An idle GPU and `hipblaslt-bench` | `benchmark` and `run` without `--dry-run` or `--fixture`; MCP mode `gpu` |

## Measure a runtime edit

A runtime edit is a launch override of the installed kernel on one exact row: `GlobalSplitU` or
`WorkGroupMapping`, as listed in
[`tunable_parameters.json`](../../tensilelite/tensilelite/Kintsugi/tunable_parameters.json).
Nothing is recompiled, and hipBLASLt keeps the original kernel and settings wherever an overlay
does not match.

```text
logic YAML -> candidates -> predict -> prioritize -> benchmark -> export -> overlay CSV
              TensileLite   Origami    queue         GPU          wins only
```

Each stage reads the previous stage's file:

```sh
python3 -m kintsugi candidates --logic "$logic" --output candidates.json
python3 -m kintsugi predict --candidates candidates.json --output predictions.json
python3 -m kintsugi prioritize --candidates candidates.json --predictions predictions.json --output queue.json
python3 -m kintsugi benchmark --report queue.json --dry-run --output measured.json
python3 -m kintsugi export --report measured.json --overlay wins.csv   # a preview exports nothing: exit 3
```

`run` performs every stage in one command. For a real measurement, pick an idle GPU that matches
the logic file and a `hipblaslt-bench` build (needs a GPU):

```sh
python3 -m kintsugi run --logic "$logic" --bench ../build/release/clients/hipblaslt-bench \
  --devices 0 --limit 2 --receipts receipts --output measured.json \
  --html measured.html --overlay wins.csv
```

```text
4 candidates, 2 queued; measured 2: 1 win, 0 losses, 1 unresolved (1 unstable), 0 skipped, 0 errors; 1 overlay row
```

That summary is illustrative. `wins.csv` is written only if an edit wins; an error on another
edit does not discard the win, and Kintsugi never replaces an existing overlay. Every other
output (reports, HTML, graph JSON, diffs and patched logic) replaces a file at the same path.

To test one edit, name its exact row and parameter. `--target` picks the value:

```sh
python3 -m kintsugi run --logic "$logic" --edit 0:GlobalSplitU --target GlobalSplitU=4 \
  --dry-run --output edit.json
```

Drop `--dry-run` and add `--bench` and `--receipts` to measure it. A selection replaces the
default queue, so it measures an addition without `--include-additions`; naming an edit that was
not planned is an error. Without a selection, the queue takes legal removals first, then changes.

### How a measurement works

1. **Probe.** hipBLASLt writes the selected kernel's cache row: the full problem key, build stamp
   and installed index.
2. **Check.** The edit is skipped if the solution UID differs from the plan or hipBLASLt rejects
   the override.
3. **Time.** Baseline and edited launches of that index alternate under the benchmark's adaptive
   GPU timing.
4. **Decide.** A win needs every launch to report `converged` or `stable`, neither series'
   spread (sample standard deviation of log times) above `--max-spread-pct`, a median gain above
   `--noise-floor-pct`, and a log speedup above the combined spread. A known bitwise failure
   prevents export.
5. **Export.** The decision is replayed, the key and kernel identity are copied from hipBLASLt's
   row and the winning override is added.

Unless `--bench-args` changes it, every launch states the plain request the runtime replays
an overlay row for: host scalars alpha 1 and beta 0, and C in the memory of D (the runtime
replays a row only where it holds the two scalars as floats). This timing is a tuning
measurement with its own recipe, not the [evaluation methodology](#evaluation-methodology)
of a zero-shot library. The two share the bench's names of the real types and the default
workspace, the methodology's `workspace_bytes` (128 MiB, the bench's own default). With that
budget the probe can select another incumbent than under a larger one, or fail to bind one
that needs more, and an edit that needs more is recorded as an error or skipped: the
workspace is allocated in whole tiles, so a split whose size fits the runtime's 128 MiB cap
can still need more than a 128 MiB budget. Raise `--workspace` to measure such an edit. MCP
mode `gpu` gives its sweep and its edits the default workspace, or the request's
`workspace_bytes`. Its sweep states the same plain request by choice (the runtime asks it
only of an overlay), with what the problem type adds, such as an alpha vector.

One worker per GPU takes the next edit. Without `--devices`, busy GPUs are skipped; an explicit
list or `all` uses them anyway. Results stay in queue order. To resume, repeat the command with
the same `--receipts` directory; a retried edit restarts at the probe without mixing samples
across attempts. Receipts made without `--workspace` before the default became 128 MiB are
resumed with `--workspace 268435456`, the default they were measured under, and with the plan
and the other inputs they were made with. Run one Kintsugi job per GPU on a quiet machine. In the summary, `relaunches`
counts processes restarted after a signal, and `unstable` counts unresolved edits that failed the
stability check.

### Enable the overlay

Set these before the application starts, with the same build and device class:

```sh
export HIPBLASLT_TUNING_MODE=cache
export HIPBLASLT_TUNING_CACHE_PATH="$PWD/wins.csv"
export HIPBLASLT_TUNING_OVERLAY=1
```

Each row carries the original problem key, installed identity and workspace, one override, the
measurement digest, latency statistics and a checksum. The
[runtime guide](../../docs/how-to/how-to-use-hipblaslt-offline-tuning.rst#using-a-kintsugi-overlay)
covers the workspace and the checks that make the runtime fall back.

## Make a structural edit

A structural edit changes stored kernel state, so it needs a rebuild. `structure` takes each
kernel an exact row selects and, for every parameter in
[`structural_parameters.json`](../../tensilelite/tensilelite/Kintsugi/structural_parameters.json),
loads the values next to the stored one with TensileLite's own library loader, as a rebuild
would. The verdict is the generator's, not a model of it.

| Group | Parameters |
| --- | --- |
| Geometry | `MIWaveTile`, `MIWaveGroup` (`WorkGroup` follows it), `DepthU` |
| Memory path | `PrefetchGlobalRead`, `PrefetchLocalRead`, `DirectToLds`, `DirectToVgprA`, `DirectToVgprB`, `1LDSBuffer`, `LdsPadA`, `LdsPadB`, `GlobalReadVectorWidthA`, `GlobalReadVectorWidthB`, `LocalReadVectorWidth`, `WaveSeparateGlobalReadA`, `WaveSeparateGlobalReadB`, `SourceSwap` |
| Scheduling | `ScheduleIterAlg`, `StaggerU`, `StaggerUStride`, `StaggerUMapping` |
| Dispatch (stored launch arguments) | `WorkGroupMappingXCC`, `WorkGroupMappingXCCGroup`, `GlobalSplitUCoalesced`, `GlobalSplitUWorkGroupMappingRoundRobin` |

The dispatch group changes no kernel binary, but neither the runtime nor `hipblaslt-bench` can
override it at launch, so it is tested by a rebuild too. For each value the plan records:

- **Legal or refused**, with the generator's reason, such as `Kernel Uses 82432 > 65536 bytes of LDS`.
- **What it derives again**: macro tile, depth, threads per workgroup, loop iterations, and LDS
  bytes against the device limit.
- **Companions**: values TensileLite must derive again for the edit to be legal, such as a vector
  width, and why the edit fails without them.
- **Kernel or library**: whether the rebuild compiles a new kernel or only stores a launch
  argument.
- **Forecast**: one Origami forecast per exact row where the model reads a changed field;
  otherwise the edit stays unmeasured, with the reason.

Check, write and rebuild one edit (the rebuild needs a ROCm build environment):

```sh
python3 -m kintsugi structure --logic "$logic" --output structure.json
python3 -m kintsugi patch --logic "$logic" --solution 0 --set 'MIWaveTile=[2,8]' --diff ../../../edit.patch
(cd ../../.. && git apply edit.patch)   # the diff names paths from the repository root
(cd .. && invoke build -ca gfx942 -f 'gfx942/Equality/*')
```

`patch` asks the generator about exactly this edit, rewrites only the lines of the fields that
change, then reloads the patched file to confirm the derived values. It refuses an edit the
generator refuses (exit code `3`, with the reason) and never writes an invalid file. Repeat
`--set` to change several parameters as one edit. The edited solution gets a new `SolutionUID`,
because no overlay row was measured on it. Time the rebuilt kernel with `hipblaslt-bench` on its
exact rows before keeping the patch. `run` never queues, measures or exports a structural edit.

## Explore the parameter space

The parameter space is TensileLite's configuration space for one logic file, or for one size
group of a tuning config. It needs no report, scorer or GPU: only the generator's loader.

```sh
python3 -m kintsugi space catalog --arch gfx942 --output catalog.json
python3 -m kintsugi space light --logic "$logic" --slot 0 --row 0 --json
python3 -m kintsugi space export --logic "$logic" --slot 0 --output space.html --space-json space.json
```

- **Field**: one TensileLite state key in a namespace, such as `solution/DepthU`,
  `problem/DataType`, `derived/LdsNumBytes` or `launch/GlobalSplitU`. The catalog is generated from
  the generator: registered parameters, matrix-instruction keys, problem type, internal support
  defaults, the keys the derivation assigns, and probed capabilities.
- **Witness**: one stored kernel the loader accepted, with the value requested for every field,
  where the request came from and the value derived. Only a witness asserts legality. The page
  draws it as one line through one value per field; no edge joins two values on its own.
- **Unchecked**: a kernel that stores `NoReject` or names a handwritten kernel. It is lit and
  labelled `unchecked`, has no moves, and is counted in no band and supports no pin.
- **Context**: the target's capability facts, problem type and internal support parameters, in
  the folded context lane.
- **Rows**: selecting an exact row adds the launch sizes and never changes the kernel. A row in an
  index order the reader does not support is `indeterminate`.

### The viewer

`space export` writes one offline page: Canvas 2D and DOM, no network, a hash-only content
policy, the same bytes for the same input. Its look (plain black ground, gold seams, red refusal
marks) is described in [DESIGN.md](DESIGN.md).

- Pick a kernel by slot, tile (`256x128`), row (`4096x1024`) or name. The inspector lists every
  bound field with its requested and effective value and its origin.
- Click a value to pin it. The kernels that bind every pin remain; a value none of them binds
  goes hollow, which means unknown, not illegal. A selected kernel that does not bind a new pin is
  deselected.
- A column's footer counts the values an accepted kernel binds. A value only requested is drawn
  but not counted.
- The selected kernel's moves are listed: legal, refused, normalized, indeterminate or a released
  companion. Choosing a legal move bends the lit path to the values it reaches and shows its
  recipe with a copy button. The `Rules` overlay, off by default, lists the rules that name a
  focused field or explain a focused refusal.

`--logic` repeats to put several files on one page, `--slot N` opens the page on a kernel and
`--no-rows` leaves the exact-row index out (the page then says a kernel's rows are unknown, not
that it has none). A page above 20 MB is refused with the smaller scope to ask for; nothing is
dropped silently.

### Ask the oracle

`space moves`, `space slice` and `space why` load one accepted kernel alone and ask the generator:

```sh
python3 -m kintsugi space moves --logic "$logic" --slot 0 --output moves.json
python3 -m kintsugi space why --logic "$logic" --slot 0 --set PrefetchGlobalRead=3
python3 -m kintsugi space slice --logic "$logic" --slot 0 --fields DepthU,1LDSBuffer --values DepthU=32,64
```

- A **move** is an accepted request. It names the kernel it reaches, carries the bindings that
  differ from the base, and exports its patch as typed `set` and `remove` operations, so a reader
  can check the result without the generator.
- A **refusal** carries the generator's message and its rule, and is never a move. When a request
  is refused with every other input held, the answer with companion fields derived again (such as
  `DepthU` and the vector widths) is reported beside it as **released**. Matrix-instruction fields
  are never released.
- A registered value written with another type (`BufferLoad=1` for `true`) is asked as typed.
  If the generator refuses it, the request is refused with a type message and no rule.
- A request whose checks were bypassed, whose derivation raised an unexplained exception, or
  whose retyped value the generator accepted or normalized is **indeterminate**.
- Every pin is kept exactly as typed: an answer never stands for a request other than the one
  asked.
- A slice has one to three axes and at most 4096 cells. A cell outside its field's registered
  domain is `unprobed`; a slice is `closed` only when every axis covers its domain and every cell
  was decided.
- `why` says whether a value is refused, normalized, accepted, indeterminate or outside the
  registered domain (`unprobed`, never asked), and how many stored kernels of the file bind it.

`space parity` checks these isolated answers by reloading whole logic files, sampled per stratum
(library type, layout and move class). It reports every shortfall and every stratum with a
disagreement, and exits `0` when complete and in agreement, `1` on a disagreement and `3` when
incomplete. A reload that fails for want of a tool decides nothing. Pass its report to `moves`,
`slice` or `why` with `--parity-report` to hide the answers of every disagreeing stratum.

### Attach evidence

Saved files attach to the space as properties of witnesses, never as new witnesses. Evidence
changes no byte of the catalog, the witnesses or the query answers.

With `preview.json` from the quick start and `structure.json` and `moves.json` from above:

```sh
python3 -m kintsugi space export --logic "$logic" --report preview.json --structure structure.json \
  --query moves.json --output space.html
```

- **Moves and refusals.** A legal runtime edit of a report is a launch move of its kernel on its
  exact row; a legal structural edit of a plan is a kernel-wide move. Each carries a realization
  (`launch_override`, `rebuild_library` or `rebuild_kernel`) and, when one can be given, a
  recipe of `arguments`, `operations`, `commands` and `realization`. A launch move without
  `launch_override` (no runtime support) has no recipe. A refused edit keeps the generator's
  reasons and has no recipe.
- **Oracle queries.** `--query` attaches saved `moves`, `why` or `slice` records, byte for byte,
  to the document holding their base witness, after checking them against it.
- **Comparisons.** A forecast or measurement is about an ordered pair of launches on one exact
  row and one device, with `delta_pct = 100 * (trial - base) / base`. A forecast ends `ok` (with
  a number; `tie` when it is zero), `blind` (the model cannot see the change), `unsupported`,
  `error` or `not_asked`. Fixture timings are previews and make no runtime record.
- **Reads.** `--reads` records which fields each kernel's derivation read. With
  `--score-origami`, a `model-reads` record says which fields Origami reads.
- **Unbound.** A fact that matches no stored witness is listed as unbound and lights nothing.

A fact binds only when its identity agrees: the logic file (with no companion file the fact
does not name), the architecture, an accepted slot, the CU count when both the fact and the
witnesses know it, and, for a row-specific fact, an exact row that selects that slot with the
same problem size. A structural move is kernel-wide and binds without a row. A `--report` or
`--query` file may hold one record or an array. `--compare` and `--origami` are refused without
`--score-origami`. The legacy edit identifiers `logic-row-v1` and `logic-solution-v1` resolve as
aliases.

### Read a tuning config

A tuning config is read in the `benchmark-config` profile, the way a benchmark run reads it:
`BenchmarkProcess` for one problem (`--problem`, an index into `BenchmarkProblems`) and one size
group (`--group`), for the architecture `--arch` names. Nothing is built or run.

```sh
config=../tensilelite/tensilelite/Kintsugi/tests/fixtures/config_gfx942.yaml
python3 -m kintsugi space region --config "$config" --arch gfx942 --json
python3 -m kintsugi space light --config "$config" --arch gfx942 --permutation 0 --json
python3 -m kintsugi space export --config "$config" --arch gfx942 --permutation 0 --output config.html
```

- **Region.** Without a permutation, a size group is a region: per field, the values it requests
  and how many permutations request each. A region has no witness and the page draws no line
  through it. The entries of each `Groups` list stay joint; when two groups set one parameter,
  the later wins, as the generator merges them, and the earlier is marked overridden.
- **Permutation.** `--permutation N` derives the permutation a benchmark run would derive at that
  position, through `_build_and_validate_solution`. An accepted one is a witness, drawn like a
  stored kernel. `--permutation` repeats for `space export`.
- **Refused or indeterminate.** A failed check is `refused`, with the generator's message. An
  exception the benchmark step would have swallowed is `indeterminate` and draws no line. Without
  a ROCm compiler that can probe the architecture, every permutation is `indeterminate`.
- **Profiles stay apart.** A config witness (`benchmark-config`) and a stored kernel (`logic-load`)
  never share a support set, and pins never cross files.

A config is `.yaml` or `.json`. `--arch`, `--problem`, `--group` and `--permutation` are refused
without `--config`.

`kintsugi.space.reader` reads and checks a `kintsugi.space/1` document with the standard
library alone. The benchmarks package installs the contract and evidence modules it imports, so a
reader never accepts a record it could not check.

## Read the optimization graph

`graph` and `visualize` turn one or more reports into a graph of why each edit was proposed, what
stopped it, what a model forecast and what was measured. With only a report they need no GPU,
compiler or scorer. `--logic` adds the kernel state stored in the report's logic file and, by
replaying its structural parameters, the compile-time tier; `--structure` reads a saved plan
instead, and `--no-structure` leaves the tier out. `run --html` includes it by default.

| Node | Meaning |
| --- | --- |
| `problem` | An exact row: M, N, K and batch, with its tile grid, workgroups and grid occupancy |
| `solution` | The kernel hipBLASLt selects for that row, with its stored configuration and, with a plan, its derived quantities |
| `parameter` | One parameter of that kernel. Runtime: stored and launch values, range and support flag. Compile-time: stored value and the counts of legal and refused values |
| `derived`, `constraint` | A quantity an edit changes (workgroups, split workspace, macro tile, LDS bytes) or a guard it must pass |
| `edit` | One proposed change, legal or not, with its guard trace, forecast, measurement and recipe |
| `outcome` | Win, loss, unresolved, skipped, error, blocked, illegal, queued, not queued, preview, or legal and waiting for a rebuild |

Edges are typed: `selects`, `configures`, `couples_to`, `constrains`, `proposes`, `perturbs`,
`satisfies`, `blocked_by` (with the reason) and `outcome` (with the predicted and measured
change). Every node, edge and edit has a `tier` (`runtime` or `compile_time`) and a
`provenance`:

| Provenance | Badge | Meaning |
| --- | --- | --- |
| `static_oracle` | ORACLE | Decided on the CPU by the logic file, the generator or a static guard; exact and repeatable |
| `analytical` | PREDICTED | Forecast on the CPU by a named model; not a measurement |
| `measured` | MEASURED | Observed on a GPU: timed against the unchanged kernel, or refused by the runtime |
| `unmeasured` | UNMEASURED | Neither measured nor usefully forecast, or stopped by a guard |

Each edit has one evidence class, by precedence `measured`, `blocked`, `analytical`,
`unmeasured`, and an `evidence` object that keeps `static`, `analytical` and `measured` apart.
Guards follow the order of a run: planning (range, generator legality, LDS capacity, support
flag), queueing, binding, timing and the decision. One guard is computed rather than observed:
hipBLASLt drops a solution whose split workspace exceeds 128 MiB, so such an edit is marked
blocked before it is measured.

### The graph viewer

`visualize` writes one offline HTML file that loads nothing from the network.

- **Tier** is a badge on every parameter and edit: RUNTIME (no recompile) or COMPILE-TIME
  (rebuild kernel).
- **Evidence** is a line style and a word: solid for the oracle, dashed for PREDICTED, bold for
  MEASURED, dotted for UNMEASURED, muted with ⊘ for BLOCKED. A percentage is a change in kernel
  time, so negative is faster.
- **Filters**: tier, evidence, outcome and parameter. Search by size (`4096x1536x64`), kernel,
  parameter or edit ID.
- **Click a parameter or edit** to see its value, legal domain, verdict, forecast and measurement,
  and to get the exact command for another value: a `run` command for a runtime edit, or the
  `patch`, rebuild and timing commands for a structural one. Runtime edits can be batched into
  one run.
- **Navigate**: drag to pan, scroll to move, Ctrl and scroll to zoom. Selecting a node highlights
  what it depends on and affects; double-click or Focus lays out only that neighborhood. The
  Structure tab counts edits by tier and evidence, and each count filters the graph.

This viewer predates the [design language](DESIGN.md) and does not yet follow it.

### The graph as JSON

`graph --output FILE` and `visualize --graph-json FILE` write `kintsugi.graph/2`:

| Field | Contents |
| --- | --- |
| `tiers`, `provenances`, `evidence_classes` | The vocabulary above, with each tier's cost and rule |
| `nodes`, `edges` | The typed graph; nodes of one exact row share it in `rows` |
| `parameter_domains` | Per parameter: tier and, for runtime, range, neutral, alternative and automatic values; for compile-time, group, registered and stored values and the legal and refused counts |
| `constraints` | Every guard with its pass and fail counts and reasons, and every derived quantity with its formula or unit |
| `edits` | Per edit: tier, provenance, selector, change, derived changes, guard trace, forecasts, measurement, `evidence` and `recipe` |
| `runnable_commands` | Commands to replan, preview or measure, and to replay the structure; `requires_gpu` marks those that need a device |
| `command_template` | The parts of those commands; `structural` holds the patch, apply, rebuild and timing commands |
| `summary_index` | Edits by status, parameter, problem and kernel; counts by tier, provenance and evidence; wins, regressions, blockers and untested edits, best forecast first |

An edit's `recipe` is `kind: runtime_override` (the `--edit` arguments, the preview and measure
command IDs, and the bench option and overlay column) or `kind: logic_patch` (the `patch`
arguments, `rebuild` as `kernel` or `library`, the fields that fall back to file defaults in
`unset`, and the exact lines to replace). A refused edit has no recipe.

## Serve an agent

`mcp` serves the advisor over the [Model Context Protocol](https://modelcontextprotocol.io) on
stdin and stdout, with the standard library alone. A person can ask in their own words, such as
"find the fastest kernel for an fp16 GEMM with M = N = K = 4096 on gfx942" or "build me an
Origami library for bf16 with bias at 80% or more, without any GPU, in twenty minutes". Register
it with a client:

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

`-P` (Python 3.11 or later; drop it on 3.10) keeps a file in the client's working directory
from shadowing a module. In an environment where Kintsugi and TensileLite are
[installed](#install), `"command": "hipblaslt-kintsugi"` with
`"args": ["mcp", "--work-dir", "<work directory>"]` serves the same tools and needs neither
`-P` nor `PYTHONPATH`. The logic tree (`--logic-root`) and the benchmark (`--bench`) belong
to whoever starts the server; a tool call cannot change them.

| Mode | Needs | What happens | Writes |
| --- | --- | --- | --- |
| `gpu` | A GPU and `hipblaslt-bench` | Ranks the candidate kernels, times the installed kernels per size, then measures the graph's best runtime edits of an exact row with `run` | An Equality logic YAML of the measured winners; an overlay CSV for a measured edit win |
| `analytical` | The CPU | Ranks the candidate kernels with an analytical backend and takes the fastest kernel per size | An Equality logic YAML |
| `library` | The CPU | Chooses how many and which kernels an Origami library needs, within the time budget | An Origami (`Prediction`) logic YAML |

When a request does not say which mode applies, the agent asks. A request that rules out a GPU
never runs one; a request that both asks for and rules out a GPU gets a question.

- **The candidate kernels.** The request's problem type (data and compute types, layout, bias, gradient,
  activation, auxiliary output, scaling) is matched against the header of every logic file of
  the architecture. The kernels of the exact matches in one device directory are the candidate kernels;
  handwritten and unchecked kernels stay out. Without an exact match, the agent is told the
  nearest files and what differs.
- **Backends.** `roofline` is the advisor's own first-order model (tile and wave quantization,
  loop iterations against matrix peak and an assumed L2 bandwidth, and the HBM bound) for gfx942,
  gfx950, gfx90a, gfx1100 and gfx1201; it ranks and is unvalidated. `origami-analytical` and
  `formocast` run Origami through `origami-score`, which builds a profile for any architecture
  Origami names from a device record and has reference records for some (`models.origami_hardware`
  lists them with their CU counts and whether Formocast has constants for them; `formocast` is
  offered only where it has); the roofline shortlists 16 kernels per size for them to score, and neither
  scores Stream-K kernels. `auto`, the default, is `origami-analytical` when `origami-score` is
  installed and models the device (architecture and CU count), else `roofline`. A named Origami
  backend that cannot run for the device is an error that says why, never a fallback. `gpu`
  times with `hipblaslt-bench`, in mode `gpu` only; its ranking uses `auto`. Modes
  `analytical` and `library` choose kernels by these forecasts. A kernel that a runtime
  predicate of its logic would refuse for a size is not a candidate for that size.
- **How many kernels.** Efficiency is the best candidate kernel's time over a kernel's time
  (`efficiency_reference: best_kernel`, the default; with an Origami backend the reference is
  the best of the shortlist) or the size's roofline over the kernel's time
  (`efficiency_reference: roofline`). A greedy cover adds
  the kernel that brings the most sizes to the target (default 0.8), aiming to bring every size
  the candidate kernels reach there; refinement then adds kernels while one raises the mean efficiency by
  more than 0.2 percentage points. `max_kernels` or the time budget can stop either step short,
  and the result reports how many sizes reached the target. Without sizes, the coverage set is
  a log grid of M, N and K from 64 to 16384, a grid of small and irregular M, N and K (1, 2,
  53, 1013 and 5003), both smaller for budgets under 120 seconds, plus the sizes the shipped
  logic of the type was tuned for. A small or irregular size that no candidate kernel admits
  by its predicates is left out: the first 20 are listed
  (`small_or_irregular_outside_candidates`), the count is in
  `small_or_irregular_outside_candidates_count`. Another family of the logic tree must serve it.
- **Checks.** A file holds copies of shipped kernels, with new `SolutionUID` values when
  TensileLite's UID helper imports and without `SolutionUID` otherwise. Before it is written, it
  is loaded with TensileLite's library loader, which must keep every solution valid with no type
  mismatch. An Equality file (modes `gpu` and `analytical`) is also checked row by row against
  the size predicates of each row's kernel. An Origami file has no exact rows; instead every
  coverage size is checked against the size predicates of every derived solution, and a size the
  selection counted on a kernel whose derived predicates reject it is chosen again. The sizes no
  derived solution admits are reported under `coverage.after_derivation`. A refused kernel is
  replaced and the file checked again. The file is written only if a selection
  remains and the loader accepts it, or the generator is not installed (`unchecked`); an
  existing file is never overwritten. `outcome` is `built` (the logic file is written and the
  loader accepts it), `partial` (short of the target or cut short), `written_not_loaded` or
  `failed`. A built logic file is not a compiled library: rebuild hipBLASLt with it and time
  it, as the result's install hint describes.
- **Time budget.** A library build models until 60% of `time_budget_s` (default 600 seconds),
  chooses until 80% and spends the rest writing and checking. A build cut short still checks
  and writes what it selected, if anything, and says what stopped it.
- **All data types on a normal server.** A request for "all data types" (or `all_types: true`,
  with no input type named) tries the input types in the architecture's logic.
  FP32, FP64, TF32, FP16, BF16, INT8, FP8, BF8, the two mixed 8-bit pairs, FP6, BF6 and FP4 are
  each tried as a one-type request would be. `kintsugi_parse_request` lists the types it will
  build and why the others are not supported; when none is supported, it asks why instead of
  recommending a build. Each library goes in its own subdirectory. A stated budget covers the
  whole job: each type gets an even share of what is left when it starts. Without one, each type
  gets the default. With backend `auto`, a type whose candidate kernels Origami scored completely without
  serving a size (for example kernels without a matrix instruction) is built with the roofline
  in what is left of its share, and its row keeps both attempts; a type the budget cut short is
  not retried. Each row names its candidate logic files, `efficiency_reference` and `reference`:
  with `efficiency_reference: best_kernel` a row with one candidate kernel is at 100% of
  best_kernel at each size it has a score for, so read `mean_roofline_efficiency` too. The result (`kind: library-set`) has
  one row per type and each type's full library result. Naming a type as well, or another
  mode, gets a question.

| Tool | Does |
| --- | --- |
| `kintsugi_capabilities` | Reports the logic tree, TensileLite's loader, `origami-score`, `hipblaslt-bench`, GPU device nodes, and the modes and backends available |
| `kintsugi_parse_request` | Turns the request into a structured one, with what it assumed and the questions to ask |
| `kintsugi_find_logic` | Lists the logic files that serve a problem type, exact matches first |
| `kintsugi_rank_kernels` | Ranks the candidate kernels for sizes with an analytical backend; writes no logic file |
| `kintsugi_optimize_gemm` | Runs mode `gpu` or `analytical` as a job |
| `kintsugi_build_library` | Runs mode `library` as a job |
| `kintsugi_problem_type_support` | Lists every GEMM problem type TensileLite defines for an architecture with its status and, given a zero-shot `job_id`, runs that job's problem-type coverage check, MX cases included; `variants` adds the problem-type variants (scaled, converted, swizzled, AmaxD, grouped, aux, gradient and more) |
| `kintsugi_mx_support` | Lists the MX block-scaling and 4-/6-bit cases of an architecture with a verdict for every stage, for all data types or the named ones, or gives the full verdict of one case |
| `kintsugi_freeze_check` | Recomputes every hash of a zero-shot job's freeze |
| `kintsugi_job_identity` | Gives the digest of a job's canonical view, by which two jobs are the same build or not, and for two jobs of the session says where they differ |
| `kintsugi_strace_review` | Reviews an `strace` log of the server against a frozen job of the session and writes the external audit that the acceptance check needs |
| `kintsugi_evaluation_sizes` | Draws the sizes the GPU evaluation of a frozen job times, from its freeze hash; they are fixed once drawn |
| `kintsugi_evaluation_methodology` | Shows the evaluation methodology a plan would use (the shipped default with the server's and the given changes) and where each entry comes from; plans nothing |
| `kintsugi_evaluation_plan` | Publishes the GPU evaluation plan of a frozen job, once, from the default methodology, overrides of it or a replacement, and returns its `plan_sha256` |
| `kintsugi_record_evaluation` | Stores GPU results as a result set, checks every result set against the plan and replays the dispatch on the CPU |
| `kintsugi_acceptance_check` | Says whether a frozen job passes its acceptance check after the GPU evaluation, deriving every check again (advisory) |
| `kintsugi_job` | Returns a job's state, progress and result |

Each tool's inputs, and what it returns or refuses on a server that reads no existing logic, are in the
[zero-shot design document](KINTSUGI_ZERO_SHOT.md#82-tools).

A job-starting tool and `kintsugi_job` return a job record: its ID, state, progress and, once the
job has finished, its `result`. A job-starting tool waits up to `wait_seconds` (default: the
server's `--wait`, 50) for that; `kintsugi_job` waits 0 seconds unless asked, and such a poll is
answered even while every call thread is busy (callers waiting for one discovery, say) or a batch
holds a long call. Arguments are
checked against each tool's schema before anything runs. Files go under the work directory, one
directory per job, unless `output_dir` names a new or empty directory inside it. A ranking and a
completed advisor result are `kintsugi.advisor/1` documents that name their `backend` and their
`evidence` (`analytical` or `measured`).
The prompts `optimize-gemm` and `build-library` start the two conversations. When the client
closes stdin, requests in flight get a short grace period, then running jobs are cancelled.

### Scripts for a zero-shot build

Two scripts run a zero-shot build from a source checkout; the benchmarks package does not
install them, and each lists its options with `--help`.

- `scripts/mcp-server.sh` starts `python3 -m kintsugi.mcp --no-existing-logic` in the environment
  of `scripts/test-env.sh` (this checkout on `PYTHONPATH`, no GPU shown to the runtimes,
  `rocisa` from `KINTSUGI_ROCISA`) and hands it the server options that follow, such as
  `--work-dir`. On request it runs the server under the `strace` command whose trace `attest`
  reviews, and covers GPU device nodes for the server and its workers. The server reads
  `KINTSUGI_SCORER` and `KINTSUGI_DENY_PATHS` as it always does.
- `scripts/mcp_client.py` starts a server command, asks `kintsugi_capabilities` what it can do
  and sends one request, without the white space around it and with no structured override,
  to `kintsugi_parse_request` and `kintsugi_build_library`. It builds only when library mode is
  available and the parsed request is ready and is a library request; every other check of
  the answers is the caller's. It polls `kintsugi_job` until the job ends, then calls the tools
  it was given for that job, such as `kintsugi_freeze_check`. It keeps every message of the
  session and each answer as a file, in a directory that holds no earlier session, stops at a
  question, and exits 0 only when the job succeeded and every later tool answered. When the
  job ends it prints the support table of the job record (`result.support_matrix.text`): per
  data type (`input->output/compute`) and transpose (NN NT TN TT, and NC CN TC CT CC of a
  complex type), whether a library was built, with how many kernels and whether its selection
  check passed, or it failed, was not requested, or is not supported, and per transpose how
  many of the MX cases have a library. Then it says where the server wrote the logic files,
  and last the line that says how the job ended.

[KINTSUGI_ZERO_SHOT_RUNBOOK.md](KINTSUGI_ZERO_SHOT_RUNBOOK.md) (steps 4 and 5) shows both in a run.

### Zero-shot libraries

A zero-shot build makes a library on the CPU, without GPU tuning: TensileLite generates candidate
kernels and a performance model chooses among them (Origami latency for matrix-instruction kernels,
the advisor's roofline for vector kernels). No kernel runs on a GPU, and no logic file or built
library that already exists is read. A server started with `--no-existing-logic` builds this way
and no other.

The problem types are enumerated, not chosen: every entry of TensileLite's typed-GEMM table is
probed on the architecture with every transpose of A and B (the records' `layout`: `NN`, `NT`,
`TN`, `TT`, and `C` for a conjugate transpose). Each pair of data types and layout gets a status:
`served` (supported: the CPU probes pass), `gap` (not buildable), `inconclusive` (undetermined),
`excluded` (not supported) or `error` (check error). A library is built for every supported one.
With `variants`, a build also makes the forms it is asked for: what a request can carry on top of
the data types, such as scaled or converted inputs. The build checks what it built against that
table, gives a verdict (`checks_passed`, `checks_failed` or `failed`, which the job state follows)
and freezes its files. The tools after the build (`kintsugi_freeze_check`,
`kintsugi_evaluation_sizes`, `kintsugi_evaluation_plan`, `kintsugi_record_evaluation` and
`kintsugi_acceptance_check`) verify the freeze, then plan, record and check a GPU evaluation that
runs outside the server. Each refuses when its precondition fails, and none tests a kernel's
output: a configuration TensileLite accepts is taken as valid. Three more tools answer what
the command lines of `advisor/zeroshot/attest.py`, `identity.py` and `mx.py` answer, with the
same functions: `kintsugi_strace_review` (the external audit of a job of the session, which
`kintsugi_acceptance_check` requires), `kintsugi_job_identity` (whether two jobs are the same
build) and `kintsugi_mx_support` (the MX cases stage by stage). Required settings
(`required_settings` of `kintsugi_build_library`, or the server's `--required-settings JSON`) fix
solution parameters on every kernel (`kernel_parameters`) or attach shipped epilogue features
after the kernels are chosen (`epilogue`).
The builds of one server share a CPU budget (`--cpu-budget`): a library holds one of its slots,
and a helper process lent to a library holds a slot no library holds itself, only while it
computes (23 helper processes a library at most, as many as memory has room for, each lent until
its library ends; a library with an exact helper count N is charged N + 1 slots or, if the budget
has fewer, all it has). A tool a worker runs and waits for, such as the assembler or a build check,
holds no slot of its own. Every library record and the job
carry stage timings (`kintsugi.stages/1`, described under [stage records](KINTSUGI_ZERO_SHOT.md#311-write-validate-publish-freeze)).

Three documents hold the details:

| Document | Owns |
| --- | --- |
| [KINTSUGI_ZERO_SHOT.md](KINTSUGI_ZERO_SHOT.md) | Design and reference: how a library is synthesized and what its numbers mean, the coverage verdicts and the coverage check, what the code, the MCP and the operator each enforce, the [required settings](KINTSUGI_ZERO_SHOT.md#61-required-settings), each tool's inputs, and the limitations |
| [KINTSUGI_ZERO_SHOT_RUNBOOK.md](KINTSUGI_ZERO_SHOT_RUNBOOK.md) | The commands, in order: prerequisites, the traced build that reads no existing logic, the trace review, the evaluation plan, recording the results and the acceptance check |
| [KINTSUGI_ZERO_SHOT_HISTORY.md](KINTSUGI_ZERO_SHOT_HISTORY.md) | The earlier runs and what their evaluations measured, review findings and their resolutions, test results, commits and records |

This README owns what those documents link back to: the server's [options](#options), the
[environment variables](#environment), the tool list above, the [schemas](#files) and the
settings of the evaluation methodology, which follow.

#### Evaluation methodology

The plan needs no methodology from the caller. Kintsugi ships one,
`advisor/zeroshot/default_methodology.json`: how the product team times GEMMs with
`hipblaslt-bench`, as far as that is documented. It is one document for every architecture;
what depends on the architecture or the problem is derived when the plan is rendered. Every
entry names its source and a status: `documented`, `owner-instruction`, `inferred` (no
document states it) or `override` (set by an override that gave no source).

| Setting | Default | Status | Bench option, and what it is |
| --- | --- | --- | --- |
| `initialization` | `trig_float` | owner-instruction | `initialization`; the perf problem sets and geko use it, the bench's own default is `hpl` |
| `rotating_buffer` | `512` | documented | `rotating`: the data-cache flush, cycling through copies of the buffers (`TESTING.md`) |
| `icache_flush` | `false` | inferred | `flush`, the instruction-cache invalidate; no product record states it, and the bench's tuning mode and geko turn it on |
| `gpu_timer` | `false` | inferred | `use_gpu_timer`; off is the bench's default host timer |
| `iterations` | `{"target_ms": 100, "overhead_us": 6}` | inferred | `iters`, per case: `ceil(target / (max(compute time, memory time) + overhead))` from the device's nominal limits. The rule is the product dashboard's; its two constants are not published. A positive integer fixes the count |
| `warmup_iterations` | `{"iterations_divided_by": 1}` | documented | `cold_iters`, untimed launches before the timed batch: as many as timed. One product run on another architecture holds a fifth |
| `type_names` | a table | documented | The bench's names of TensileLite's types, for `a_type` to `compute_type`. A type without a name is refused, never guessed |
| `library_dirs` | `evaluation/libraries/zero-shot` and `evaluation/libraries/baseline` | inferred | The library directory each side's command names, relative to the job directory. The two sides of a case differ in nothing else |
| `load_evidence` | a description | inferred | What each side's run records of the library it loads: one launch with `HIPBLASLT_LOG_LEVEL=4`, whose log names the directory, and the digests of that directory |
| `uid_capture` | a description | documented | Where the launched SolutionUID comes from: the lines `print_kernel_info` adds |
| `condition_sizes` | `1` | inferred | On at most how many of a library's fresh evaluation sizes each run-time condition is timed; fewer when fewer fit, and the plan's condition catalog holds each count. No document says; one is the least that shows which kernel serves a condition and how fast |
| `aggregation` | `geomean` | documented | Per case the baseline's time over the zero-shot time; across the fresh cases the geometric mean |

The timing command also holds alpha 1, beta 0 and the heuristic's first solution (the product
rows and the bench's defaults), and selects the library with `HIPBLASLT_TENSILE_LIBPATH`: each
side's command names the directory `library_dirs` gives that side, and a result row reports the
command as planned. Stage each side's built library at its directory, or override the two paths
before planning. The command first clears `HIPBLASLT_TUNING_FILE` (with it the bench flushes
the instruction cache whatever `icache_flush` says) and the two solution-selector variables the
earlier evaluation cleared. The device limits behind `iterations` are the nominal ones of
`advisor/models.py` for the job's architecture, recorded in the plan; an architecture without
them needs a count or a `device` in the rule, whose peak rates are named by the model's type
classes.

Run-time conditions (beta, bias, activation, padded layouts and so on) are a third section of
the document, `conditions`: the arguments of each condition, placed at `{condition}` of the
timing command, with the optional settings `condition_sizes` and `request_capture`. The
default states the conditions whose bench arguments the bench's option table or a bench input
for timing gives: a nonzero beta with C and D together or apart, C and D together, a bias
that follows D of each listed type, each activation, an alpha vector or device scalar, a
general batch and operand scaling. Switches and enumerated values come from the option
table; the nonzero beta is 1, as geko's bench input and the tuning how-to write it.

The command keeps its own alpha 1 and beta 0. The bench gives a scalar option stated again
its later value, so a condition placed last may restate an option of its own, once. Nothing
else is stated twice, and a condition states no option of the case or of a setting (sizes,
transposes, types, iterations, initialization): the plan would then record another
experiment than the bench runs. Every value is read by the type of its option. The two
sides of a case must be one command but for the library each loads, and alpha and beta are
recorded as the bench converts them for the library's compute type (an imaginary part counts
for a complex problem alone).

Three inputs of the conditions are parameters. The default gives each the value of the
product dashboard's GEMM runs, and the bench's own default where the dashboard has none:

| Parameter of `conditions` | Default | Status | Source |
| --- | --- | --- | --- |
| `alpha_host_scalar.parameters.alpha` | `1` | documented | The dashboard's stored GEMM run records hold alpha 1 on every row examined |
| `padded_leading_dimensions.parameters.padding`, `padded_batch_strides.parameters.padding` | `0` | documented | The records hold every leading dimension at the stored row count and, on batched rows, every stride at the matrix size |
| `workspace.parameters.workspace_bytes` | `134217728` | inferred | The records examined, their metadata and the dashboard's pages name no workspace: this is the bench's default, 128 MiB |

These are the values of the bench's default request, which a library's base cases time. A
plan made from the default therefore lists each of these conditions a library admits as
`excluded` with that reason (a library without a split kernel has no workspace condition),
and they do not make it `diagnostic`. When no base case of a library is a batch, no case
issues a strided batch, and the row of the batch strides says that instead. When a base
case of a library does not issue the library's base request, nothing times those values
there: the conditions stay planned and are named in `diagnostic_reasons`.

An override gives a value to time, per server or per call, for example
`{"conditions": {"alpha_host_scalar": {"parameters": {"alpha": 2}}}}`: an alpha that is not 1
once the bench has converted it, a padding of at least 1 element, a positive integer
workspace below 134217728 bytes. An override that names a parameter the condition does not
take is refused. A parameter is the value its cases request: arguments that request
another value (they state one themselves, or build one around the placeholder) make the
plan name the condition in `diagnostic_reasons`. The alpha is the one input the arguments
may state themselves: without `{alpha}` in them, the default's alpha says nothing, and an
alpha that an override gives must be the one they state. The guides show examples of
options (alpha 1.5 and beta 0.5 in the general-batched guide, a 32 GiB workspace in the
FP emulation guide), not a timing recipe.

This holds for the shipped default, with or without overrides, timed by `hipblaslt-bench`. A
replacement methodology is the caller's own recipe: it states a value to time for each
condition, and a padding of 0 or an alpha of 1 there is named in `diagnostic_reasons`.

The default states no bias that follows A or B: the bench then needs its gradient mode and a
bias stride, a recipe the plan's check does not model. A plan for such a library names the
condition in `diagnostic_reasons` and stays `diagnostic`.

The library-load proof has two parts. Its command checks the frozen logic files against
`libraries.sha256`; it passes without a built library. Which library a timing process loaded
is shown by what `load_evidence` describes, which the plan repeats with each side's directory.

Commands are checked before a plan is published:

- A command is plain words, and a placeholder is a plain `{name}`: no quoting, shell syntax,
  format specification or conversion.
- For `hipblaslt-bench` each option carries only the setting it means (`iters` the iterations,
  `flush` the instruction-cache flush, and so on); the initialization and the type names are
  ones its parser accepts, and counts fit its signed 32-bit integers. Any other executable is
  a replacement runner, checked for structure and against its own help capture.
- Every rendered command is checked again, counts included.
- With a help capture of the bench that will run (`bench_help`), every option a command emits
  must be listed there, and take a value only where the capture says so. Without one the
  acceptance check's `bench_flags` check stays unavailable.

To see what a plan would use, call `kintsugi_evaluation_methodology` or
`python3 -m kintsugi.advisor.zeroshot.evaluation methodology`. To change it:

```jsonc
// One setting, for one plan: the tool argument methodology_overrides.
{"settings": {"icache_flush": {"value": true}}}

// The other recorded warm-up, with its source.
{"settings": {"warmup_iterations": {"value": {"iterations_divided_by": 5},
                                    "source": "team benchmarking note", "status": "documented"}}}
```

```bash
# The same document, for every plan of a server.
hipblaslt-kintsugi mcp --no-existing-logic --evaluation-overrides overrides.json
```

- **Overrides** are a partial document, merged into the default entry by entry: objects merge,
  `null` removes an entry, any other value replaces. A changed value takes the `source` and
  `status` given with it, else status `override`. The server's overrides apply first, then the
  call's. An unknown step, setting or field is refused, and so is a value the merged document
  does not accept; nothing is published then.
- **A replacement** is a complete document: the tool argument `methodology`, or
  `--evaluation-methodology FILE` for a server. A call's replacement also sets the server's
  layers aside, and the plan says so (`not_applied`). The `methodology` and `plan` commands of
  the evaluation CLI take an overrides file or a replacement too (see its help).
- **Files.** A methodology or overrides file holds one JSON object; `null`, a list or a repeated
  key is refused. A server that reads no existing logic reads its two files once its deny rules exist, inside
  the file-read audit of the session: a file under a denied root, directly or through a link, stops the server.
- **The record.** `plan.json` holds the effective document, its sha256, its source (`built-in
  default`, `built-in default with overrides`, `replacement (call)`, ...), the layers it was
  resolved from, every overridden value with who changed it (`overridden`: path, from, to)
  and what was derived from the architecture. `results.json` repeats the document, the source
  and the overridden values, and the acceptance check's `plan` check names the source. A plan
  whose record was edited, or that was issued under another version of the default, is refused.
- **Adding a setting** takes an entry in `methodology.SETTINGS` and one in the default; the
  merge and the record name no setting. A step must also be one the plan renders
  (`evaluation.PLANNED`); a registered step without that is refused, not dropped. What the
  options of another bench executable mean goes into `methodology.RUNNERS`.

## Reference

`python3 -m kintsugi COMMAND --help` lists every option.

### Commands

| Command | Required | Produces |
| --- | --- | --- |
| `candidates` | `--logic FILE` | `kintsugi.candidates/1`: runtime edits, rejected edits and unresolved rows |
| `predict` | `--candidates FILE` | `kintsugi.predictions/1` for the incumbent before and after each edit |
| `prioritize` | `--candidates FILE --predictions FILE` | `kintsugi.report/1` with the ordered queue |
| `benchmark` | `--report FILE` from `prioritize` | The report with one measurement per queued edit |
| `export` | `--report FILE` (repeatable) | The report with exported rows; `--overlay NEW.csv` writes them |
| `run` | `--logic FILE` | Every stage above in one report; optional `--overlay`, `--html`, `--graph-json` |
| `structure` | `--logic FILE` | `kintsugi.structure/1`: each selected kernel's structural parameters with verdicts and forecasts |
| `patch` | `--logic FILE --solution N --set NAME=VALUE` | The checked edit as a diff (stdout or `--diff`), the patched YAML (`--output` or `--in-place`); `--json` prints `kintsugi.structural-edit/1` |
| `graph` | `--report FILE` (repeatable) | A summary, or `kintsugi.graph/2` with `--output` or `--json` |
| `visualize` | `--report FILE --output FILE` | The graph as one HTML file |
| `space catalog` | `--arch NAME` | Every field TensileLite knows for the architecture, with domains, lanes and rules |
| `space light` | `--logic FILE --slot N`, or `--config FILE --arch NAME --permutation N` | What one kernel or permutation binds; `--row R` adds a stored kernel's launch sizes |
| `space region` | `--config FILE --arch NAME` (no `--permutation`) | What an unexpanded size group requests, with counts |
| `space export` | `--output FILE`, and `--logic FILE` or `--config FILE --arch NAME` or both | The parameter space as one HTML file; `--json` prints the `kintsugi.space-export/1` summary |
| `space moves` | `--logic FILE --slot N` | Every request of the default probe set from that kernel and its move |
| `space slice` | `--logic FILE --slot N --fields P[,Q[,R]]` | The state of every cell |
| `space why` | `--logic FILE --slot N --set P=V` | One request's state, reasons, rules, released answer and supporting kernels |
| `space parity` | `--logic FILE` (repeatable) | `kintsugi.space-parity/1`: sampled answers checked by whole-file reloads |
| `space evidence` | `--logic FILE` (repeatable) | The `kintsugi.space/1` document with evidence attached |
| `mcp` | None | The [MCP server](#serve-an-agent) on stdin and stdout |

Every command but `visualize` and `mcp` takes `--json` to print its JSON document instead of a
summary, and `--output FILE` saves it. For `visualize` and `space export`, `--output` names the
HTML page instead; for `patch`, the patched logic YAML. `space parity` writes
`kintsugi.space-parity/1`; the other `space` commands write `kintsugi.space/1` documents.
Repeating `--report` keeps each report and graph apart in one JSON array.

### Options

| Option | Commands | Effect |
| --- | --- | --- |
| `--compute-units N` | `candidates`, `run`, `structure` | CU count for automatic splits and forecasts when the file has no `CUCount` |
| `--target NAME=VALUE` | `candidates`, `run` | Request one value for a parameter; repeat for different names |
| `--scorer PATH`, `--backend NAME` | `predict`, `run`, `structure`, `graph`, `visualize` | The `origami-score` executable (default: `KINTSUGI_SCORER`, else `PATH`) and backend (default: all) |
| `--no-forecast` | `structure` | Replay only, without the scorer |
| `--include-additions` | `prioritize`, `run` | Queue additions last |
| `--edit ROW:NAME` | `prioritize`, `run` | Queue only this exact row's edit of one parameter; repeatable |
| `--limit N` | `prioritize`, `benchmark`, `run` | Take the first N queued edits |
| `--dry-run` | `benchmark`, `run` | Preview with `fixtures/mock_timings.json`; never writes an overlay |
| `--fixture FILE` | `benchmark`, `run` | Replay recorded `kintsugi.fixture/1` timings; a preview is never exported |
| `--bench PATH`, `--bench-args STR` | `benchmark`, `run` | The `hipblaslt-bench` to run (default: on `PATH`) and extra problem options for every launch |
| `--devices LIST`, `--max-workers N` | `benchmark`, `run` | GPU indices (`0,2` or `all`; default: every idle GPU) and the worker cap |
| `--repeats N` | `benchmark`, `run` | Timing pairs per edit (default 5, minimum 2) |
| `--noise-floor-pct PCT`, `--max-spread-pct PCT` | `benchmark`, `run` | Minimum median change (default 1) and maximum spread of either series (default 5) |
| `--workspace BYTES`, `--timeout SECONDS` | `benchmark`, `run` | Workspace (default 134217728, 128 MiB: the `workspace_bytes` parameter of the [evaluation methodology](#evaluation-methodology), which is the bench's own default) and limit per bench process (default 60) |
| `--launch-retries N` | `benchmark`, `run` | Relaunches per process killed by a signal (default 2) |
| `--receipts DIR`, `--retry-interrupted`, `--retry-errors` | `benchmark`, `run` | Save and reuse each edit's result; restart interrupted or failed edits from the probe |
| `--overlay NEW.csv` | `export`, `run` | Write measured wins to a new cache CSV |
| `--logic FILE` | `graph`, `visualize` | Add a report's logic file and, by replay, its compile-time tier |
| `--structure FILE` | `graph`, `visualize` | Read a saved plan of a `--logic` file instead of replaying it; needs `--logic` (exit `5` without it) and excludes `--no-structure` |
| `--no-structure` | `graph`, `visualize`, `run` | Leave the compile-time tier out |
| `--html FILE` | `run` | Also write the optimization graph as HTML |
| `--graph-json FILE` | `run`, `visualize` | Also write the graph as `kintsugi.graph/2` |
| `--title TEXT` | `graph`, `visualize` | The graph's title |
| `--solution N`, `--set NAME=VALUE` | `patch` | The solution index and a parameter's new value, read as YAML; repeat `--set` for one combined edit |
| `--diff FILE`, `--output FILE`, `--in-place`, `--keep-uid` | `patch` | Write the diff, a new patched file or the file itself; keep the old `SolutionUID` |
| `--slot N`, `--row R` | `space light`, `moves`, `slice`, `why`, `export`; `--row` only `light` | The solution slot and an exact row ordinal that selects it; for `export`, the kernel the page opens with |
| `--config FILE`, `--arch NAME`, `--problem N`, `--group N` | `space light`, `region`, `export` | The tuning config, its architecture, `BenchmarkProblems` index (default 0) and size group (default 0) |
| `--permutation N` | `space light`, `export` | The config permutation: exactly one for `light`, repeatable for `export`; `region` takes none |
| `--no-rows`, `--space-json FILE` | `space export` | Leave the exact-row index out; also write the `kintsugi.space/1` documents |
| `--field P`, `--complete` | `space moves` | Ask one field; ask every other registered value of enumerated fields instead of the default probe set (without `--field`, never a bypass field or a diagnostic field's non-neutral value) |
| `--fields P,Q`, `--values P=V1,V2`, `--set P=V` | `space slice`; `--set` also `why` | One to three axis fields, an axis's values, and a pinned value (repeatable). Fields as in the logic file (`DepthU`) or namespaced (`solution/DepthU`); values as JSON (`true`, `32`, `[2, 8]`) |
| `--parity-report FILE` | `space moves`, `slice`, `why` | Hide the answers of every stratum the parity report found disagreeing |
| `--per-stratum N`, `--per-type N`, `--kernels N`, `--budget SECONDS`, `--seed N` | `space parity` | Reloads per stratum (default 200) and per library type (default 2000), kernels per library type, time limit per library type, seed (default 0) |
| `--report`, `--structure`, `--receipt`, `--query FILE` | `space evidence`, `export` | Attach a saved report, structure plan, runtime receipt or oracle query; repeatable |
| `--reads` | `space evidence`, `export` | Attach the fields each kernel's derivation read |
| `--score-origami`, `--origami DIR`, `--compare BASE:TRIAL[:ROW]` | `space evidence`, `export` | Forecast ordered comparisons of the first file's slots with the native Origami module (default: beside `origami-score`) |
| `--work-dir DIR`, `--logic-root DIR`, `--bench PATH`, `--wait SECONDS` | `mcp` | Job and output directory (default `kintsugi-mcp`), logic tree, GPU-mode bench and tool wait (default 50) |
| `--required-settings JSON` | `mcp` | What every library of every zero-shot build of the session must have (needs `--no-existing-logic`), such as `{"kernel_parameters": {"StreamK": 3}, "epilogue": "shipped"}` |
| `--no-existing-logic` | `mcp` | Never read a logic tree or a built library that already exists: library builds are zero-shot, with kernels written by TensileLite's generator and chosen by Origami's model, under a file-read audit that refuses and records such reads (default: `KINTSUGI_NO_EXISTING_LOGIC`) |
| `--require-masks`, `--no-require-masks` | `mcp` | Refuse to start unless `HIP_`, `ROCR_` and `CUDA_VISIBLE_DEVICES` are all `-1` (default: on with `--no-existing-logic`) |
| `--cpu-budget N` | `mcp` | The most CPUs the zero-shot builds of the server use together, one per process that computes: a library being synthesized or a helper of one while it has work (default: `KINTSUGI_CPU_BUDGET`, else every CPU the process may use, within its Slurm allocation and its memory) |
| `--coverage-cache DIR` | `mcp` | Keep the zero-shot problem-type matrix on disk, keyed by architecture, toolchain, generator, sources and scorer (default: `KINTSUGI_COVERAGE_CACHE`, else none) |
| `--evaluation-root DIR` | `mcp` | A directory, besides the work directory, the evaluation tools may read results and datasets from; repeatable (default: `KINTSUGI_EVALUATION_ROOT`) |
| `--evaluation-methodology FILE`, `--evaluation-overrides FILE` | `mcp` | The server's own evaluation methodology instead of the shipped default, and entries to change in it (JSON; defaults: `KINTSUGI_EVALUATION_METHODOLOGY`, `KINTSUGI_EVALUATION_OVERRIDES`); a tool call can override further |

On `space export`, the evidence options (`--report` through `--compare`) need `--logic`:
evidence binds only to the kernels of logic files.

### Files

| Schema | Contents |
| --- | --- |
| `kintsugi.candidates/1` | Architecture, CU count, problem type, source, edits, unresolved rows and equivalence groups |
| `kintsugi.predictions/1` | Plan digest, scorer provenance and predictions keyed by edit ID and backend |
| `kintsugi.fixture/1` | `cases` keyed by edit ID and an optional `default`; each has `pairs_us` of `baseline` and `edited` and an optional `bitwise_ok` |
| `kintsugi.measurement/1` | Verifier, decision, detail, timings and spread limit; real runs add launch statuses, probe, commands, device and relaunches |
| `kintsugi.receipt/1` | One edit's checksummed measurement in a `--receipts` directory, or its interrupted attempt |
| `kintsugi.report/1` | Candidates with predictions, queue, measurements, environment, exported rows and exit code; also the error document of a failed `--json` command |
| `kintsugi.structure/1` | Exact rows, the parameter table and, per selected kernel, each structural parameter's replayed values; forecasts under `predictions` |
| `kintsugi.structural-edit/1` | The verdict of `patch`: legality and reasons, companions, changed fields and quantities, and the diff with its checksum |
| `kintsugi.graph/2` | The [optimization graph](#the-graph-as-json) |
| `kintsugi.space/1` | Catalog, witnesses, evidence and query answers ([contract](../../tensilelite/tensilelite/Kintsugi/README.md)) |
| `kintsugi.space-parity/1` | Per stratum and library type: reloads checked, disagreements, shortfalls and whether the check passed |
| `kintsugi.space-export/1` | The summary `space export` prints: page size, the 20 MB cap and the files on the page |
| `kintsugi.advisor/1` | An MCP ranking or completed advisor result: context, candidate kernels, backend, evidence, choice or coverage, written file and its validation, and assumptions |
| `kintsugi.structure-edits/1` | One edit per legal candidate of a `kintsugi.structure/1` plan and exact row; the scorer adapter sends it as `optgraph.edits/1` |
| `kintsugi.space-page/1` | The catalogs and spaces embedded in a `space export` page |

Kintsugi checks the logic and plan digests, the report checksum and the queue. These checks
detect corruption, not forgery: use only trusted files.

Zero-shot inputs, records and results ([KINTSUGI_ZERO_SHOT.md](KINTSUGI_ZERO_SHOT.md)):

| Schema | Contents |
| --- | --- |
| `kintsugi.type-coverage/3` | Coverage summary by type and layout, the forms counted per class, plus the job's coverage check when requested |
| `kintsugi.coverage-cache/3` | Cached matrix or variant rows with their key and digest (`--coverage-cache`) |
| `kintsugi.mx-coverage/2` | The MX part of a coverage report (`mx`): case counts, failing cases and exclusions by reason; also the cached verdicts of one type's MX cases |
| `kintsugi.zero-shot/1` | One library's search and size counts, with kernels, selection check and logic path when available |
| `kintsugi.zero-shot-job/4` | `zero-shot-job.json`: the job record and verdict before the final freeze check; the coverage check still reads `kintsugi.zero-shot-job/1`, `kintsugi.zero-shot-job/2` and `kintsugi.zero-shot-job/3`; every reader takes the names of an earlier record (`names.py`) |
| `kintsugi.zero-shot-provenance/1` | What built a job: sources, TensileLite, scorer, toolchain, search constants and required settings |
| `kintsugi.shipped-patterns/1` | `shipped_patterns.json`: a survey of the epilogue patterns shipped logic carries per architecture and data types |
| `kintsugi.file-read-audit/1` | Paths checked by Python's audit hook in a session that reads no existing logic, including attempts it denied (`library-free-audit.json`); formerly `kintsugi.library-free-audit/1`, which every reader still takes (`names.py`) |
| `kintsugi.zero-shot-freeze/1` | `freeze.json`: digests of the published libraries, the job record and each library's record and audit |
| `kintsugi.shares/1` | `outcome.json` of one share of a job built by several hosts (the plan's digest, the libraries of the share with the names of their record files, every file of its directory with its sha256, the host fingerprint) and the `shards` section of the merged job's record |
| `kintsugi.challenge-manifest/4` | The evaluation sizes of a frozen job, fixed once drawn; their seed hashes `kintsugi.challenge/2`, the architecture and the freeze's list digest. A set published as `kintsugi.challenge-manifest/3`, which has an earlier name for the known failing sizes, still verifies and is read under today's names |
| `kintsugi.eval-methodology/2` | The steps and settings of an evaluation, each with a source and a status: the shipped default, an overridden copy of it or a replacement |
| `kintsugi.eval-plan/4` | The commands and cases of an evaluation, built from a `kintsugi.eval-methodology/2` document that it records with its source and overridden values, with optional acceptance criteria |
| `kintsugi.acceptance-criteria/1` | The speedups an evaluation must reach (`min_speedup`, `min_geomean_speedup`, `max_slower_fraction`), registered with the plan before anything is measured |
| `kintsugi.eval-conditions/2` | The `conditions` part of an evaluation plan: the source files read with their digests, the bench client's packed layout, each condition's definition and, per published library, its planned and excluded conditions with the reason and counts |
| `kintsugi.request-assumptions/1` | The `request_assumptions` part of a job record and of an evaluation plan: what the size model takes a request to be (storage, beta, C equal to D, alpha, workspace), each with the request fields and runtime predicates it stands for |
| `kintsugi.eval-receipt/1` | `evaluation/receipt.json`: the freeze digest and the sha256 of the plan that was issued, written before the plan |
| `kintsugi.eval-result-set/1` | `evaluation/result-sets/NNNN.json`: the result rows of one `record` call under a plan, with its number, the sha256 of the result set before it and the rows that were not read |
| `kintsugi.eval-results/4` | `evaluation/results.json`: per result set its sha256, status, row and gap counts; for the latest one, whose number and sha256 it names, the status, the reasons, the kernel match (`kernel_match`, `baseline_kernel_match`), the measured speedups against the acceptance criteria (`speedup`) and the methodology the plan was made with |
| `kintsugi.external-audit/2` | The review of an `strace` of the server, bound to the job's freeze |
| `kintsugi.acceptance-check/1` | The advisory acceptance check: each check as `pass`, `fail` or `unavailable` |

Records written before a name changed are read under today's names (`advisor/zeroshot/names.py`); a job that holds `evaluation/ingests/` keeps that directory:

| Earlier | Now |
| --- | --- |
| `kintsugi.promotion-bar/1` | `kintsugi.acceptance-criteria/1` |
| `kintsugi.eval-plan/3` | `kintsugi.eval-plan/4` |
| `kintsugi.eval-ingest/2` | `kintsugi.eval-result-set/1` |
| `kintsugi.eval-results/3` | `kintsugi.eval-results/4` |

### Exit codes

Exit codes describe the stage, not individual edits.

| Code | Meaning |
| --- | --- |
| `0` | Success. A finished benchmark or preview returns `0` even if edits were skipped or failed; read the report |
| `1` | `space parity` found a disagreement |
| `2` | Invalid input |
| `3` | `export` or a real `run` produced no overlay row; `patch` was refused by the generator; `space parity` is incomplete |
| `4` | Benchmark unavailable: no executable or usable device |
| `5` | Schema or consistency error |

### Environment

| Variable | Effect |
| --- | --- |
| `KINTSUGI_SCORER` | The `origami-score` executable (default: `origami-score` on `PATH`) |
| `KINTSUGI_DEVICE_PROPERTIES` | A JSON file of device records for the zero-shot scorer (exactly one for the target architecture), in place of the scorer's reference record |
| `KINTSUGI_OPERAND_BUDGET_BYTES` | Device memory, in bytes, that the operands of a zero-shot size may use. Required while the scorer reports no device memory |
| `KINTSUGI_LOGIC_ROOT` | The MCP server's logic tree when `--logic-root` is not given (default: this checkout's) |
| `KINTSUGI_BENCH` | The MCP server's `hipblaslt-bench` when `--bench` is not given (default: on `PATH`) |
| `KINTSUGI_NO_EXISTING_LOGIC` | Any value but empty or `0` starts the MCP server so that it reads no existing logic (`--no-existing-logic`) |
| `KINTSUGI_CPU_BUDGET` | The most CPUs zero-shot builds use together (`--cpu-budget`; also caps the CPU slots of the zero-shot driver CLI) |
| `KINTSUGI_WORKER_MEMORY_MB` | Memory budgeted per zero-shot worker process when the CPU budget is capped by memory (default 512) |
| `KINTSUGI_COVERAGE_CACHE` | Directory of the on-disk zero-shot coverage matrix (`--coverage-cache`) |
| `KINTSUGI_MX_WORKERS` | Processes that probe the MX cases of an architecture (default: a third of the CPUs) |
| `KINTSUGI_EVALUATION_ROOT` | Directories (`:`-separated) the MCP evaluation tools may read results and datasets from (`--evaluation-root`) |
| `KINTSUGI_EVALUATION_METHODOLOGY` | A JSON file with the MCP server's own evaluation methodology, instead of the shipped default (`--evaluation-methodology`) |
| `KINTSUGI_EVALUATION_OVERRIDES` | A JSON file with the entries the MCP server changes in its evaluation methodology (`--evaluation-overrides`) |
| `KINTSUGI_DENY_PATHS` | More directories (`:`-separated) a build that reads no existing logic must never read, such as earlier output trees |
| `KINTSUGI_WORK_DIR` | The MCP server's work directory when `--work-dir` is not given (default: `kintsugi-mcp`) |
| `KINTSUGI_CACHE_DIR` | Where the advisor caches its logic-file index (default: `XDG_CACHE_HOME`, else `~/.cache`) |
| `KINTSUGI_CHROMIUM` | A Chromium executable that enables the optional browser tests |
| `KINTSUGI_ROCISA` | For `scripts/test-env.sh`: a directory that holds a built `rocisa` package, when it is not installed |
| `KINTSUGI_TEST_TIMEOUT` | Time limit in seconds per suite, shared by its groups. Defaults to 1,800 for focused pytest runs or the timing group alone, 7,200 for other ordinary runs and 21,600 for coverage. |
| `KINTSUGI_TEST_WORKERS` | Number of workers. The default uses up to eight with pytest-xdist. Set to `1` for a serial run. |
| `KINTSUGI_TEST_NO_SKIP` | `1` fails a skip for a known [test prerequisite](#tests). On a fully equipped machine, `all` fails any skip. |
| `KINTSUGI_COVERAGE_JSON` | Path for the optional JSON report from a coverage run. |
| `KINTSUGI_TEST_REQUIRE` | Markers, comma-separated, of which a test run must select at least one test each |
| `KINTSUGI_TEST_STUB` | Set by `tests/parallel_harness.py` for the stub processes it spawns (helper count, injected failures); nothing else reads it |
| `HIPBLASLT_TUNING_MODE`, `HIPBLASLT_TUNING_CACHE_PATH`, `HIPBLASLT_TUNING_OVERLAY` | Read by hipBLASLt to [apply an overlay](#enable-the-overlay) |

### Limits

- Planning needs a source checkout and uses only exact-size logic rows.
- Forecasts are unvalidated estimates. For runtime overrides they never decide eligibility or
  select an edit; the advisor's `analytical` and `library` modes choose kernels by forecast.
- A structural edit is checked by the generator and forecast by a model, never measured by
  Kintsugi. Legal means TensileLite derives the kernel, not that it assembles, computes
  correctly or runs faster: rebuild, run the hipBLASLt tests and time it.
- `structure` tries the values next to the stored one, one parameter at a time. `patch` accepts
  any registered value and several parameters at once.
- Only the first win per full problem key, in report and queue order, is kept. Overrides are
  never combined.
- An overlay is bound to the exact hipBLASLt build and device class it was measured on.
- Only the C++ extension's single-GEMM `algoGetHeuristic` path applies an overlay. Explicit
  tuning takes priority. The C API, grouped GEMM and `hipblaslt-bench` never apply one.

### Install

`pyproject.toml` describes this directory as the Python distribution `hipblaslt-kintsugi`
(import name `kintsugi`). An editable install takes the place of the quick start's
`PYTHONPATH` and adds the `hipblaslt-kintsugi` command:

```sh
python3 -m pip install -e projects/hipblaslt/utilities/kintsugi   # or kintsugi[zeroshot], kintsugi[test]
python3 -m pip install -e projects/hipblaslt/tensilelite
```

TensileLite and `rocisa` are on no package index, so the distribution does not declare them:
install TensileLite from the same checkout, as above, and `rocisa` with `invoke rocisa`
([TensileLite's guide](../../tensilelite/README.md)), or keep both on `PYTHONPATH`.
The CMake install does not read `pyproject.toml`; the benchmarks package is unchanged.

| For | Python, at least | Python packages | Source tree |
| --- | --- | --- | --- |
| The commands of the [quick start](#quick-start); MCP modes `analytical` and `library` | 3.10 | PyYAML to read a logic file; TensileLite's requirements to run the generator | The MCP server reads the checkout's logic tree unless `--logic-root` names another |
| A zero-shot library build (`--no-existing-logic`) and the evaluation tools | 3.10 | The `zeroshot` extra: NumPy, and SciPy 1.9 or later | A Git checkout of this package, as a source tree or an editable install. The job records its commit; from a copy without Git (the benchmarks package, a wheel) the verdict stays `checks_failed` |
| MCP mode `gpu` | 3.11 | As the first row | Edits are measured in a second interpreter started with `-P` |
| `python3 -P -m kintsugi.mcp` | 3.11 | | `hipblaslt-kintsugi mcp` needs no `-P` |
| The tests | 3.10; 3.11 for those that start that second interpreter | The `test` extra; `browser` adds Playwright for the page tests | Those tests run only with the generator and `origami-score`, so a run with every prerequisite needs 3.11 |

### Tests

Run the CPU tests from `projects/hipblaslt/utilities`, with `../tensilelite` on `PYTHONPATH` or
both packages [installed](#install): `python3 -m pytest -q kintsugi/tests`. pytest's root is
this directory, so the node ID of a test, as pytest's deselect option takes it, starts with
`tests/`. Start `python3 -m` from `utilities`, not from here: this directory holds a
`queue.py`, which would be imported in place of the standard module.
`kintsugi/scripts/run-tests.sh` runs them and the
[TensileLite half](../../tensilelite/tensilelite/Kintsugi/README.md) in the environment of
`kintsugi/scripts/test-env.sh` (both trees on `PYTHONPATH`, no GPU shown to the runtimes) and
prints, per suite, the result, each failure and why tests were skipped.

With no options, the script runs timing and resource checks serially, then slow tests and
then fast tests. Each test runs once. You can run one group or measure coverage across
both suites. The full check requires more than 95% of lines and more than 95% of branch
exits. Timing and resource checks keep their limits and run outside the profiler. See
[CPU workloads and coverage](../../tensilelite/tensilelite/Kintsugi/README.md#cpu-workloads-and-coverage)
for dependencies, selections and examples.

The generator tests need TensileLite's Python requirements, a built `rocisa` and the ROCm
compiler; the zero-shot tests also NumPy and SciPy. A test that needs more than Python skips
without it and carries a marker, in both suites:

| Marker | The test needs |
| --- | --- |
| `generator` | The TensileLite generator: a built `rocisa` |
| `origami` | `origami-score` |
| `browser` | Chromium and Playwright, named by `KINTSUGI_CHROMIUM` |
| `shipped_logic` | The shipped logic tree of a checkout |
| `gpu` | A GPU. No test needs one yet |

`python3 -m pytest -q kintsugi/tests -m "not generator and not origami and not browser"` runs
what needs only Python and a checkout. With `KINTSUGI_TEST_NO_SKIP=1` a selected test that
skips for one of these fails instead, and `KINTSUGI_TEST_REQUIRE=generator,shipped_logic` stops
a run whose selection holds no test of a named marker. A run that deselects what it lacks then
cannot pass by skipping or by losing a group of tests.

The [Component CI lane](../../../../.github/workflows/component-ci-kintsugi.yml) runs the
Python-only selection and equips the generator jobs with `origami-score` and a headless
browser. Ordinary runs split the work across fast and slow jobs. The fast job checks
timing and memory limits first. A manual Component CI run checks coverage for both suites.

Tests declare `slow`, `timing` and `resource` directly. They can also declare their prerequisites.
[`prerequisites.py`](../../tensilelite/tensilelite/Kintsugi/tests/prerequisites.py) gives a
test the marker of every skip it can reach: on its `skip` and `skipif` marks, at the top of its
module, or in the source of the test, its fixtures and the functions of the test directory they
call by name. Two tables in the `conftest.py` files cover what that cannot see: `UNGATED`
names the tests that use a prerequisite without skipping for it, and `SPARED` the cases of a
parametrized test that need less than the others. A module that skips as a whole
(`test_real_logic.py` without `rocisa`) is collected as one test, `import`, with the module's
markers. A `rocisa` that is installed but fails to import is an error, not a skip.

With the generator and `origami-score` present, the tests that start the second interpreter of
MCP mode `gpu` run, and they fail before Python 3.11, which is the first to accept `-P`.

`tests/parallel_harness.py` runs a zero-shot job in real spawned processes with a stub generator
(`StubOracle`, an `Oracle` whose derivations follow fixed rules, optionally deriving in helper
processes) and compares two runs on everything but times, solution UIDs and the hashes over them.
`tests/test_parallel_results.py` uses it across worker and helper counts, with failures injected.

## See also

- [TensileLite planner](../../tensilelite/tensilelite/Kintsugi/README.md): candidate plans,
  structural replay, the `kintsugi.space/1` contract and how to add a parameter.
- [KINTSUGI_ZERO_SHOT.md](KINTSUGI_ZERO_SHOT.md): zero-shot Origami libraries, with their
  [runbook](KINTSUGI_ZERO_SHOT_RUNBOOK.md) and [history](KINTSUGI_ZERO_SHOT_HISTORY.md).
- [DESIGN.md](DESIGN.md): the design language of the Kintsugi viewers.
- [Origami JSON adapter](../../../../shared/origami/README.md#json-adapter): building
  `origami-score`.
- [Offline tuning guide](../../docs/how-to/how-to-use-hipblaslt-offline-tuning.rst#using-a-kintsugi-overlay):
  how hipBLASLt applies an overlay.
