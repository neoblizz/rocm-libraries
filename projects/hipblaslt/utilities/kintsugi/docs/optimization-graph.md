# Optimization graph

This page describes the graph Kintsugi builds from its reports, the offline viewer that draws it
and the JSON form an agent or a script reads. It is for anyone who needs to see why an edit was
proposed, what stopped it, what a model forecast and what was measured.

`graph` and `visualize` turn one or more reports into that graph. With only a report they need
no GPU, compiler or scorer.

```sh
python3 -m kintsugi visualize --report kintsugi/tests/fixtures/viz/example.json --output example.html
python3 -m kintsugi graph --report kintsugi/tests/fixtures/viz/example.json --output example.json
```

`--logic` adds the kernel state stored in the report's logic file. By replaying the file's
structural parameters it also adds the compile-time tier, with forecasts as `structure` makes
them. `--structure` reads a saved plan of a `--logic` file in place of the replay, so the graph
of that file needs no generator. `--no-structure` leaves the tier out. Without the generator
and without a saved plan, the tier is left out and a note on standard error says so.

`--structure` needs the `--logic` file it plans, and it excludes `--no-structure`. A command
that breaks either rule ends with exit code `5`.

`run --html` writes the graph of a run and includes the tier by default.

## Nodes and edges

| Node | Meaning |
| --- | --- |
| `problem` | An exact row, with M, N, K and batch, its tile grid, its workgroups and its grid occupancy |
| `solution` | The kernel hipBLASLt selects for that row, with its stored configuration and, with a plan, its derived quantities |
| `parameter` | One parameter of that kernel. A runtime parameter has its stored value, the value its edits start from, its range and its support flag. For a kernel with an automatic split, that starting value is the one the planner resolved. A compile-time parameter has its stored value and the counts of legal and refused values |
| `derived`, `constraint` | A quantity an edit changes, such as workgroups, split workspace, macro tile or LDS bytes, or a guard the edit must pass |
| `edit` | One proposed change, legal or not, with its guard trace, forecast, measurement and recipe |
| `outcome` | Win, loss, unresolved, skipped, error, blocked, illegal, queued, not queued, preview, or legal and waiting for a rebuild |

Edges are typed. The types are `selects`, `configures`, `couples_to`, `constrains`, `proposes`,
`perturbs`, `satisfies`, `blocked_by` and `outcome`. A `blocked_by` edge carries the reason, and
an `outcome` edge carries the predicted and the measured change.

## Tiers and provenance

Every node, edge and edit has a `tier`, which is `runtime` or `compile_time`, and a
`provenance`.

| Provenance | Badge | Meaning |
| --- | --- | --- |
| `static_oracle` | ORACLE | Decided on the CPU by the logic file, the generator or a static guard. Exact and repeatable |
| `analytical` | PREDICTED | Forecast on the CPU by a named model. Not a measurement |
| `measured` | MEASURED | Observed on a GPU. The edit was timed against the unchanged kernel, or the runtime refused it |
| `unmeasured` | UNMEASURED | Neither measured nor usefully forecast, or stopped by a guard |

Each edit has one evidence class. By precedence the classes are `measured`, `blocked`,
`analytical` and `unmeasured`. Each edit also has an `evidence` object that keeps `static`,
`analytical` and `measured` apart.

## Guards

A guard is a check an edit must pass. Guards follow the order of a run. Planning checks the
range, the generator's legality verdict, the LDS capacity and the support flag. Queueing,
binding, timing and the decision follow.

One guard is computed, not observed. hipBLASLt drops a solution whose split workspace exceeds
128 MiB, so such an edit is marked blocked before it is measured.

## The graph viewer

`visualize` writes one offline HTML file that loads nothing from the network.

- Every parameter and edit has a tier badge. RUNTIME marks a launch override, which needs no
  recompile. COMPILE-TIME marks stored kernel state, which needs a rebuild of the library. The
  recipe of an edit says whether that rebuild compiles a new kernel.
- Evidence is a line style and a word. The oracle is solid, PREDICTED is dashed, MEASURED is
  bold and UNMEASURED is dotted. BLOCKED is muted and marked with a circled slash. A percentage
  is a change in kernel time, so negative is faster.
- Filter by tier, evidence, outcome and parameter. Search by size (`4096x1536x64`), kernel,
  parameter or edit ID.
- Click a parameter or an edit to see its value, legal domain, verdict, forecast and
  measurement. The panel gives the exact command for another value. For a runtime edit that is
  a `run` command. For a structural edit it is the `patch`, rebuild and timing commands.
  Runtime edits can be batched into one run.
- Drag to pan, scroll to move, and hold Ctrl while scrolling to zoom. Selecting a node
  highlights what it depends on and what it affects. Double-click, or Focus, lays out only that
  neighborhood.
- The Structure tab counts edits by tier and evidence, and each count filters the graph.

The graph viewer does not follow the [design language](design-language.md) of the
parameter-space viewer. Its style is in [`viewer/graph.css`](../viewer/graph.css).

## The graph as JSON

`graph --output FILE` and `visualize --graph-json FILE` write a `kintsugi.graph/2` document.
[`graph.py`](../graph.py) builds it.

| Section | Contents |
| --- | --- |
| `tiers`, `provenances`, `evidence_classes` | The vocabulary above, with each tier's cost and rule |
| `nodes`, `edges` | The typed graph. Nodes of one exact row share it in `rows` |
| `parameter_domains` | Per parameter, its tier. A runtime parameter adds its range and its neutral, alternative and automatic values. A compile-time parameter adds its group, its registered and stored values and the counts of legal and refused values |
| `constraints` | Every guard with its pass and fail counts and reasons, and every derived quantity with its formula or unit |
| `edits` | Per edit, its tier, provenance, selector, change, derived changes, guard trace, forecasts, measurement, `evidence` and `recipe` |
| `runnable_commands` | Commands to replan, preview or measure, and to replay the structure. `requires_gpu` marks those that need a device |
| `command_template` | The parts of those commands. `structural` holds the patch, apply, rebuild and timing commands |
| `summary_index` | Edits by status, parameter, problem and kernel. Counts by tier, provenance and evidence. Wins, regressions, blockers and untested edits, best forecast first |

An edit's `recipe` has one of two kinds. `runtime_override` holds the `--edit` arguments, the
preview and measure command IDs, the bench option and the overlay column. `logic_patch` holds
the `patch` arguments, `rebuild` as `kernel` or `library`, the fields that fall back to file
defaults in `unset`, and the exact lines to replace. A refused edit has no recipe.

Passing several reports keeps their graphs apart in one JSON array.

## Related pages

- [Runtime edits](runtime-edits.md) shows how to produce the reports the graph reads.
- [Structural edits](structural-edits.md) describes the plan behind the compile-time tier.
- [Parameter space](parameter-space.md) describes the other viewer, which shows every field of a
  kernel.
- [Design language](design-language.md) describes the visual language of the parameter-space
  viewer.
- [API reference](api-reference.md) explains the generated list of schemas.
